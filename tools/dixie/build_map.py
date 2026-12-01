"""Dixie's DKL1 world-map sprite (used by build_gfx.py, which places the data).

DKL1 map Kong (docs/plan.md, Phase 6 notes):
  tiles: asset $0D (bank 7 table $4001 + 5*$0D = $4042: mode 0 = zero-RLE, src, bank|dest lo, dest hi),
         loaded by asset list $52 after DK's asset $22; the Kong owns tiles $50-$7D (DK's set is 46 tiles)
  frame: $C591 low nibble from 01:42FB / 01:4416 (counter $C5A1, ping-pong table 01:402B):
         0-3 climb (back view, world 4 rope), 4-7 stand, 8-11 walk; bit 7 = facing left, bit 6 = hidden
  draw:  01:45E6 (OAM at $C000, y = [$C593] + dy, x = [$C592] + dx, flipped x = [$C592] - dx - 6, flags $20)
Dixie (src/dkl1/dixie/map.asm draws her from DixieMapFrames):
  walk  = DKL2 map frames 0-7 (bank $1F $642A, tree-coded), 4 game frames each, forward loop (DKL2 timing)
  stand = hand-drawn from DKL2 idle (tools/dixie/map_art.txt), climb = two hand-drawn frames, alternating
  colour indices stay DKL2's; DKL1's OBP0 $2F shows her light grey as white (as in levels)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

MAP_ASSET = 0x0D
ASSET_TABLE = 0x4001            # bank 7
DEST = 0x8500                   # tile $50
FIRST_TILE = 0x50
MAX_TILES = 46                  # $50-$7D
DIDDY_TABLE = 0x50AF            # bank 1, 12 frames
ART = HERE / "map_art.txt"
NAMES = [f"walk{i}" for i in range(8)] + ["stand", "climbA", "climbB"]


# ---------------------------------------------------------------- codecs
def tree_decode(rom, bank, src):
    """DKL2 00:3A23 (same scheme as DKL1 0CD8): count byte (tiles), then a bit stream walked through
    the node tables at bank 0 $3D00/$3E00/$3F00."""
    o = bank * 0x4000 + src - 0x4000
    n = rom[o] * 16
    o += 1
    out = bytearray()
    c = rom[o]; o += 1; b = 8
    while len(out) < n:
        l = 0xFE
        while True:
            a = rom[0x3F00 + l]
            bit = c >> 7; c = (c << 1) & 0xFF
            if bit:
                h = 0x3E
            else:
                h = 0x3D; a = ((a << 4) | (a >> 4)) & 0xFF
            nxt = rom[h * 256 + l]
            b -= 1
            if b == 0:
                c = rom[o]; o += 1; b = 8
            if not a & 0x80:
                out.append(nxt)
                break
            l = nxt
    return bytes(out)


def rle_decode(rom, bank, src):
    """DKL1 0C7A mode 0: escape byte, tile count, then bytes; escape + n = n zero bytes."""
    o = bank * 0x4000 + src - 0x4000
    esc, n = rom[o], rom[o + 1] * 16
    o += 2
    out = bytearray()
    while len(out) < n:
        e = rom[o]; o += 1
        if e == esc:
            out += bytes(rom[o]); o += 1
        else:
            out.append(e)
    return bytes(out)


def rle_encode(data):
    assert len(data) % 16 == 0 and len(data) // 16 < 256
    used = set(data)
    esc = next(v for v in range(1, 256) if v not in used)
    out = bytearray([esc, len(data) // 16])
    i = 0
    while i < len(data):
        if data[i] == 0:
            j = i
            while j < len(data) and data[j] == 0 and j - i < 255:
                j += 1
            out += bytes([esc, j - i])
            i = j
        else:
            out.append(data[i]); i += 1
    return bytes(out)


# ---------------------------------------------------------------- pixels
def load_art(path=ART):
    out = {}; cur = None
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if re.match(r"^[A-Za-z]", line):
            cur = line.split()[0]; out[cur] = []
            continue
        row = [".#=-".index(ch) for ch in line.strip()]
        assert len(row) == 16, (cur, line)
        out[cur].append(row)
    for k, v in out.items():
        assert len(v) == 16, (k, len(v))
    return out


def tiles_to_px(tiles, first):
    """16x16 frame from 4 tiles (left 8x16 = first, first+1; right = first+2, first+3)."""
    px = [[0] * 16 for _ in range(16)]
    for half in range(2):
        for y in range(16):
            o = (first + 2 * half + y // 8) * 16 + (y % 8) * 2
            lo, hi = tiles[o], tiles[o + 1]
            for x in range(8):
                px[y][half * 8 + x] = ((hi >> (7 - x)) & 1) << 1 | ((lo >> (7 - x)) & 1)
    return px


def px_to_tiles(px):
    out = bytearray()
    for half in range(2):
        for y in range(16):
            lo = hi = 0
            for x in range(8):
                c = px[y][half * 8 + x]
                lo |= (c & 1) << (7 - x); hi |= (c >> 1) << (7 - x)
            out += bytes([lo, hi])
    return bytes(out)


def dixie_frames(rom2):
    """{name: 16x16 colour indices (DKL2 palette)}."""
    walk = tree_decode(rom2, 0x1F, 0x642A)
    fr = {f"walk{k}": tiles_to_px(walk, 4 * k) for k in range(8)}
    fr.update(load_art())
    return fr


def diddy_frames(rom1):
    """Diddy's 12 DKL1 map frames: list of [(tile, dy, dx)] (see 01:45E6)."""
    s8 = lambda v: v - 256 if v > 127 else v
    out = []
    for i in range(12):
        p = DIDDY_TABLE + i
        p += rom1[p]
        b = rom1[p]; p += 1
        objs = []
        while True:
            objs.append((b & 0x7F, s8(rom1[p]), s8(rom1[p + 1]))); p += 2
            a = (b + 0x82) & 0xFF
            if not a & 0x80:
                break
            b = a
        out.append(objs)
    return out


def bbox(px):
    ys = [y for y in range(len(px)) if any(px[y])]
    xs = [x for x in range(len(px[0])) if any(px[y][x] for y in range(len(px)))]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def diddy_box(rom1, objs):
    """Opaque box of a Diddy frame relative to ($C592, $C593): x from dx, y from dy - 16."""
    tiles = rle_decode(rom1, 0x0A, 0x7C67)
    xs = []; ys = []
    for t, dy, dx in objs:
        for yy in range(16):
            o = (t - FIRST_TILE + yy // 8) * 16 + (yy % 8) * 2
            lo, hi = tiles[o], tiles[o + 1]
            for xx in range(8):
                if ((hi >> (7 - xx)) | (lo >> (7 - xx))) & 1:
                    xs.append(dx + xx); ys.append(dy - 16 + yy)
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


# ---------------------------------------------------------------- build
def build(rom1, rom2):
    """-> dict(tiles=bytes, rle=bytes, frames=[(name, tile, dy, dx)])

    Placement: walk/stand share one origin (DKL2 draws all its map frames from one origin), feet on
    Diddy's walking foot line, centred on his walk frame; climb frames: her black body centred on Diddy's climb
    frame (the rope), bottoms on his."""
    fr = dixie_frames(rom2)
    did = diddy_frames(rom1)
    tiles = b"".join(px_to_tiles(fr[n]) for n in NAMES)
    assert len(tiles) // 16 <= MAX_TILES
    # walk + stand: one origin from walk frame 0 vs Diddy walk frame 8
    dx0, dy0, dx1, dy1 = diddy_box(rom1, did[8])
    x0, y0, x1, y1 = bbox(fr["walk0"])
    ox = round((dx0 + dx1) / 2 - (x0 + x1) / 2)
    oy = dy1 - y1
    # climb: Diddy climb frame 0
    cx0, cy0, cx1, cy1 = diddy_box(rom1, did[0])
    frames = []
    for i, n in enumerate(NAMES):
        if n.startswith("climb"):
            b = bbox(fr[n])
            # the rope runs through her body, not the middle of the box (the ponytail sticks out on one side)
            blk = [x for row in fr[n] for x, c in enumerate(row) if c == 1]
            fx = round((cx0 + cx1) / 2 - (sum(blk) / len(blk) + 0.5))
            fy = cy1 - b[3]
        else:
            fx, fy = ox, oy
        # 16x16 frame top-left at (fx, fy) -> two 8x16 objects, OAM y offset = top + 16
        frames.append((n, FIRST_TILE + 4 * i, fy + 16, fx))
    return dict(tiles=tiles, rle=rle_encode(tiles), frames=frames)


def asm(data, bank, src):
    """Sections for gen/gfx.asm: tile data, the asset-table entry and the frame table (Dixie code)."""
    assert bank <= 0x0F or bank == 0x12
    entry = ASSET_TABLE + 5 * MAP_ASSET
    b = 0 if bank == 0x12 else bank
    out = [f'SECTION "dixie map tiles", ROMX[${src:04x}], BANK[${bank:02x}]',
           "    db " + ", ".join(f"${v:02x}" for v in data["rle"][:16])]
    for i in range(16, len(data["rle"]), 16):
        out.append("    db " + ", ".join(f"${v:02x}" for v in data["rle"][i:i + 16]))
    out += [f'SECTION "dixie map asset", ROMX[${entry:04x}], BANK[$07]',
            f"    db $00, ${src & 0xFF:02x}, ${src >> 8:02x}, ${(DEST & 0xF0) | b:02x}, ${DEST >> 8:02x}"
            f"  ; asset ${MAP_ASSET:02x}: zero-RLE, {len(data['tiles']) // 16} tiles -> ${DEST:04x}",
            'SECTION FRAGMENT "Dixie code", ROMX, BANK[CODE_BANK]',
            "DixieMapFrames:  ; tile, dy, dx (two 8x16 objects: tile at dx, tile+2 at dx+8)"]
    for i, (n, t, dy, dx) in enumerate(data["frames"]):
        out.append(f"    db ${t:02x}, {dy}, {dx}  ; {i:2d} {n}")
    out += [f"DEF MAP_STAND EQU {NAMES.index('stand')}", f"DEF MAP_CLIMB EQU {NAMES.index('climbA')}"]
    return out


if __name__ == "__main__":
    r1 = (ROOT / "rom" / "dkl1.gb").read_bytes(); r2 = (ROOT / "rom" / "dkl2.gb").read_bytes()
    d = build(r1, r2)
    print(len(d["tiles"]) // 16, "tiles,", len(d["rle"]), "bytes RLE")
    for f in d["frames"]:
        print(f)
