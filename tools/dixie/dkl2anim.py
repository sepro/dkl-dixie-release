"""Read DKL2 player animations straight from the ROM.

Anim table: bank 6, $4001 + 3*anim -> (bank, ptr_hi, ptr_lo).
At ptr: count, then count 3-byte frame entries, then the OAM layouts.
Frame entry: b0 = objects (8x16) = tiles/2, b1 = gfx_bank<<3 | src bits 13-15, b2 = src bits 5-12.
Layout of frame f: 2 bytes per object, (dy, dx) cumulative deltas, after all entries, offset 2*sum(b0 of frames < f).
(Decoded from 00:0D3E and 00:21C5.)
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]


def load(path=ROOT / "rom" / "dkl2.gb"):
    return open(path, "rb").read()


def rd(rom, bank, a):
    return rom[a] if a < 0x4000 else rom[bank * 0x4000 + a - 0x4000]


def anim(rom, n):
    t = 0x4001 + 3 * n
    bank, hi, lo = rd(rom, 6, t), rd(rom, 6, t + 1), rd(rom, 6, t + 2)
    ptr = hi << 8 | lo
    count = rd(rom, bank, ptr)
    frames = []
    ents = [tuple(rd(rom, bank, ptr + 1 + 3 * i + k) for k in range(3)) for i in range(count)]
    lay = ptr + 1 + 3 * count
    acc = 0
    for b0, b1, b2 in ents:
        gbank = b1 >> 3
        src = ((b1 & 7) << 13) | (b2 << 5)
        ntiles = 2 * b0
        tiles = bytes(rd(rom, gbank, src + i) for i in range(ntiles * 16))
        pairs = [(rd(rom, bank, lay + 2 * (acc + j)), rd(rom, bank, lay + 2 * (acc + j) + 1)) for j in range(b0)]
        acc += b0
        frames.append(dict(gbank=gbank, src=src, objs=b0, tiles=tiles, layout=pairs, entry=(b0, b1, b2)))
    return dict(bank=bank, ptr=ptr, count=count, frames=frames, layout_end=lay + 2 * acc)


def s8(v):
    return v - 256 if v >= 128 else v


def absolute(layout):
    """DKL2 layout pairs are (dy, dx) deltas from the previous object (the first from the origin)."""
    y = x = 0
    out = []
    for dy, dx in layout:
        y += s8(dy); x += s8(dx)
        out.append((y, x))
    return out


def render(frame, pal=(255, 0, 85, 170), scale=1):
    """Draw one frame (tiles + layout) as a PIL image. layout pair = (dy, dx) signed, tiles sequential."""
    from PIL import Image
    pts = absolute(frame["layout"])
    if not pts:
        return Image.new("RGB", (8, 16), (200, 200, 255))
    minx = min(x for y, x in pts); miny = min(y for y, x in pts)
    maxx = max(x for y, x in pts) + 8; maxy = max(y for y, x in pts) + 16
    im = Image.new("RGB", (maxx - minx, maxy - miny), (200, 200, 255))
    px = im.load()
    t = frame["tiles"]
    for j, (dy, dx) in enumerate(pts):
        for ty in range(16):
            base = (2 * j + ty // 8) * 16 + (ty % 8) * 2
            if base + 1 >= len(t):
                continue
            lo, hi = t[base], t[base + 1]
            for tx in range(8):
                c = ((hi >> (7 - tx)) & 1) << 1 | ((lo >> (7 - tx)) & 1)
                if c:
                    v = pal[c]
                    px[dx - minx + tx, dy - miny + ty] = (v, v, v)
    return im


if __name__ == "__main__":
    rom = load()
    for n in range(int(sys.argv[1], 16), int(sys.argv[2], 16)):
        a = anim(rom, n)
        print("%02x bank %02x ptr %04x count %d" % (n, a["bank"], a["ptr"], a["count"]),
              [(f["objs"], "%02x:%04x" % (f["gbank"], f["src"])) for f in a["frames"][:4]])
