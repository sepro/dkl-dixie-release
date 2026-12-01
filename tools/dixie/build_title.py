#!/usr/bin/env python3
"""Title screen from artwork/title2.png -> src/dkl1/dixie/gen/title.asm (+ gen/title_*.bin).

DKL1 title (00:1A51): asset list $4B = assets $07 + $08 (bank 7 table $4001, 5 bytes each:
tile count, src lo, src hi, dest lo | bank (0 = $12), dest hi; tree-coded, decoder 00:0CD8, fixed
node tables at bank 0 $3D00-$3FFF), then the tilemap from 01:5FDB via 00:009F (bank 1 forced).
The LCD interrupt switches tile addressing between rows 3 and 4: rows 0-3 (logo) use $8800-$97FF,
rows 4-17 use $8000-$8FFF. BGP $1B: colour index = 3 - shade.
Original: logo 81 tiles at $9000 (asset $07, 12:57D6, 986 bytes), scene 214 tiles at $8000
(asset $08, 08:4F33, 2440 bytes), maps 01:5FDB (110 bytes). No ROM space is free, so:
- all tiles go into $8000-$8FFF: scene tiles first (ids 0..), logo tiles after (slots >= 128, so the
  logo band's $8800 addressing reaches them with id = slot); max 256 tiles in total;
- that one 256-tile stream is cut in two at the tile that makes each part fit one of the two old
  asset slots (assets $08 and $07 repointed: count, dest);
- the tilemap (one 20x18 stream, same command format) goes in the space left in one of those slots;
  00:1A56 calls TitleMapLoad (src/dkl1/dixie/title.asm), which decodes it from that bank.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GEN = ROOT / "src" / "dkl1" / "dixie" / "gen"
ART = ROOT / "artwork" / "title2.png"
ASSET_TABLE = 0x4001                       # bank 7
SLOTS = [(0x08, 0x4F33, 2440, 0x08),       # bank, src, bytes, asset
         (0x12, 0x57D6, 986, 0x07)]
LOGO_ROWS = 4


# ---------------------------------------------------------------- codecs
def tree_codes(rom):
    """Byte value -> bit string, walking the fixed tree (bank 0 $3D00/$3E00/$3F00) from node $FE."""
    out = {}

    def walk(l, prefix):
        for bit in (0, 1):
            a = rom[0x3F00 + l]
            if bit:
                h = 0x3E
            else:
                h = 0x3D; a = ((a << 4) | (a >> 4)) & 0xFF
            nxt = rom[h * 256 + l]
            if a & 0x80:
                walk(nxt, prefix + str(bit))
            else:
                out.setdefault(nxt, prefix + str(bit))
    walk(0xFE, "")
    assert len(out) == 256
    return out


def tree_encode(codes, data):
    bits = "".join(codes[v] for v in data)
    bits += "0" * (-len(bits) % 8)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))


def tree_decode(rom, data, ntiles):
    """DKL1 0CD8 (for checking): bit stream walked through the node tables."""
    out = bytearray(); o = 0; c = data[o]; o += 1; b = 8
    while len(out) < ntiles * 16:
        l = 0xFE
        while True:
            a = rom[0x3F00 + l]; bit = c >> 7; c = (c << 1) & 0xFF
            if bit:
                h = 0x3E
            else:
                h = 0x3D; a = ((a << 4) | (a >> 4)) & 0xFF
            nxt = rom[h * 256 + l]; b -= 1
            if b == 0:
                c = data[o] if o < len(data) else 0; o += 1; b = 8
            if not a & 0x80:
                out.append(nxt); break
            l = nxt
    return bytes(out)


def map_encode(w, h, ids):
    """00:00A4 format: w, h, then per cell: v < $FD literal; $FD v = v x3; $FE n v = v xn; $FF n v = v, v+1.. (n)."""
    out = bytearray([w, h]); i = 0
    while i < len(ids):
        v = ids[i]
        j = i
        while j < len(ids) and ids[j] == v and j - i < 255:
            j += 1
        k = i
        while k + 1 < len(ids) and ids[k + 1] == (ids[k] + 1) & 0xFF and k + 1 - i < 254:
            k += 1
        rep, inc = j - i, k - i + 1
        if rep >= 3 and rep >= inc:
            out += bytes([0xFE, rep, v]); i = j
        elif inc >= 4:
            out += bytes([0xFF, inc, v]); i += inc
        elif v >= 0xFD:
            out += bytes([0xFE, 1, v]); i += 1
        else:
            out.append(v); i += 1
    return bytes(out)


def map_decode(data):
    w, h = data[0], data[1]; o = 2; out = []
    while len(out) < w * h:
        x = data[o]; o += 1
        if x < 0xFD:
            out.append(x)
        elif x == 0xFD:
            out += [data[o]] * 3; o += 1
        else:
            n, v = data[o], data[o + 1]; o += 2
            out += [(v + (x - 0xFE) * k) & 0xFF for k in range(n)]
    assert len(out) == w * h
    return out


# ---------------------------------------------------------------- picture
def read_png(path, size=(160, 144)):
    """PNG (at most 4 greys) -> rows of colour indices (BGP $1B: colour = 3 - shade, lightest grey = shade 0)."""
    from PIL import Image
    im = Image.open(path).convert("L")
    assert im.size == size, im.size
    levels = sorted({v for _, v in im.getcolors()}, reverse=True)        # lightest first = shade 0
    assert len(levels) <= 4, f"{path}: {len(levels)} greys, need at most 4"
    shade = {v: i for i, v in enumerate(levels)}
    return [[3 - shade[im.getpixel((x, y))] for x in range(size[0])] for y in range(size[1])]


def load(path=ART, pic=None):
    """pic: rows of colour indices (default: read from path)."""
    if pic is None:
        pic = read_png(path)

    def tile(tx, ty):
        b = bytearray()
        for y in range(8):
            lo = hi = 0
            for x in range(8):
                c = pic[ty * 8 + y][tx * 8 + x]
                lo |= (c & 1) << (7 - x); hi |= (c >> 1) << (7 - x)
            b += bytes([lo, hi])
        return bytes(b)

    def band(r0, r1, first=()):
        cells = [tile(x, y) for y in range(r0, r1) for x in range(20)]
        order = list(first)
        for c in cells:
            if c not in order:
                order.append(c)
        return order, [order.index(c) for c in cells]

    scene, smap = band(LOGO_ROWS, 18, [bytes(16)])            # id 0 = background colour 0
    logo, lmap = band(0, LOGO_ROWS)
    if bytes(16) not in [tile(x, y) for y in range(LOGO_ROWS, 18) for x in range(20)]:
        scene.remove(bytes(16)); smap = [i - 1 for i in smap]
    base = len(scene)
    assert base >= 128 and base + len(logo) <= 256, \
        f"{len(scene)} scene + {len(logo)} logo tiles: need scene >= 128 and total <= 256"
    tiles = b"".join(scene + logo)
    ids = [base + i for i in lmap] + smap
    return tiles, ids, len(scene), len(logo)


def build(rom, path=ART, pic=None):
    tiles, ids, nscene, nlogo = load(path, pic)
    n = len(tiles) // 16
    codes = tree_codes(rom)
    tmap = map_encode(20, 18, ids)
    assert map_decode(tmap) == ids
    best = None
    for cut in range(1, n):
        a = tree_encode(codes, tiles[:cut * 16]); b = tree_encode(codes, tiles[cut * 16:])
        if cut > 255 or n - cut > 255:
            continue
        for mi in (0, 1):                                    # which slot also holds the map
            need = [len(a), len(b)]; need[mi] += len(tmap)
            spare = min(SLOTS[0][2] - need[0], SLOTS[1][2] - need[1])
            if spare >= 0 and (best is None or spare > best[0]):
                best = (spare, cut, mi, a, b)
    if best is None:
        sys.exit(f"title does not fit: {n} tiles, map {len(tmap)} bytes, slots {SLOTS[0][2]} + {SLOTS[1][2]}")
    spare, cut, mi, a, b = best
    assert tree_decode(rom, a, cut) == tiles[:cut * 16] and tree_decode(rom, b, n - cut) == tiles[cut * 16:]
    parts = [(SLOTS[0], a, 0, cut), (SLOTS[1], b, cut, n - cut)]
    return dict(parts=parts, map=tmap, map_slot=mi, nscene=nscene, nlogo=nlogo, spare=spare)


def asm(d):
    out = ["; generated by tools/dixie/build_title.py from artwork/title2.png -- do not edit",
           f"; {d['nscene']} scene tiles (ids 0-{d['nscene'] - 1}) + {d['nlogo']} logo tiles "
           f"(ids {d['nscene']:02X}-{d['nscene'] + d['nlogo'] - 1:02X}, logo band addresses $8800-$8FFF)"]
    for i, ((bank, src, size, asset), data, first, count) in enumerate(d["parts"]):
        name = f"title_{i}"
        (GEN / f"{name}.bin").write_bytes(data)
        dest = 0x8000 + 16 * first
        out += [f'SECTION "dixie {name}", ROMX[${src:04x}], BANK[${bank:02x}]',
                f'    INCBIN "gen/{name}.bin"  ; tiles {first}-{first + count - 1}, {len(data)} of {size} bytes']
        if i == d["map_slot"]:
            (GEN / "title_map.bin").write_bytes(d["map"])
            out += ["TitleMap:", f'    INCBIN "gen/title_map.bin"  ; 20x18, {len(d["map"])} bytes',
                    f"DEF TITLE_MAP_BANK EQU ${bank:02x}"]
        out += [f'SECTION "dixie title asset {asset:02x}", ROMX[${ASSET_TABLE + 5 * asset:04x}], BANK[$07]',
                f"    db {count}, ${src & 0xFF:02x}, ${src >> 8:02x}, ${(dest & 0xF0) | (0 if bank == 0x12 else bank):02x}, "
                f"${dest >> 8:02x}  ; asset ${asset:02x}: {count} tiles -> ${dest:04x}"]
    return out


def main():
    rom = (ROOT / "rom" / "dkl1.gb").read_bytes()
    d = build(rom)
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "title.asm").write_text("\n".join(asm(d)) + "\n")
    p = d["parts"]
    print(f"title: {d['nscene']} scene + {d['nlogo']} logo tiles; cut at {p[1][2]}: "
          f"{len(p[0][1])}/{p[0][0][2]} + {len(p[1][1])}/{p[1][0][2]} bytes, map {len(d['map'])} bytes "
          f"in bank ${p[d['map_slot']][0][0]:02x}, {d['spare']} bytes spare")


if __name__ == "__main__":
    main()
