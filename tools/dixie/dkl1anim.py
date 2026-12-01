"""Read DKL1 Kong animation lists (bank 5, `05:7E33`).

Table per Kong (DK $6792, Diddy $61CC): word per player state -> frame list; 4-byte entries
[b0 b1 b2 b3]: metasprite ptr = ((b1&$3F)|$40)<<8 | b0 (bank 5); gfx bank = ((b2<<2)|(b1>>6))&$1F;
v = (b3<<8|b2)>>2: src = ((v>>8)|$40)<<8 | (v&$E0), tiles = v&$1E.
Metasprite: byte0 = 4*n, then n (dy, dx) absolute pairs, tiles 0,2,4,...
"""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
TABLES = {"dk": 0x6792, "diddy": 0x61CC}


def load(path=ROOT / "rom" / "dkl1.gb"):
    return open(path, "rb").read()


def rd(rom, bank, a):
    return rom[a] if a < 0x4000 else rom[bank * 0x4000 + a - 0x4000]


def w(rom, bank, a):
    return rd(rom, bank, a) | rd(rom, bank, a + 1) << 8


def decode_entry(b0, b1, b2, b3):
    meta = ((b1 & 0x3F) | 0x40) << 8 | b0
    gbank = ((b2 << 2) | (b1 >> 6)) & 0x1F
    v = (b3 << 8 | b2) >> 2
    src = ((v >> 8) | 0x40) << 8 | (v & 0xE0)
    return dict(meta=meta, gbank=gbank, src=src, tiles=v & 0x1E)


def encode_entry(meta, gbank, src, tiles):
    assert 0x4000 <= meta < 0x8000 and gbank < 0x20 and src & 0x1F == 0 and tiles % 2 == 0 and tiles < 0x20
    assert 0x4000 <= src < 0x8000
    v = ((src >> 8) & 0x3F) << 8 | (src & 0xE0) | tiles
    word = v << 2  # 16 bits: b3:b2 = v<<2, low 2 bits of b2 = gbank bits... see below
    b2 = (word & 0xFF) | (gbank >> 2)
    b3 = word >> 8
    b1 = ((meta >> 8) & 0x3F) | ((gbank & 3) << 6)
    b0 = meta & 0xFF
    assert decode_entry(b0, b1, b2, b3) == dict(meta=meta, gbank=gbank, src=src, tiles=tiles), (meta, gbank, src, tiles)
    return bytes([b0, b1, b2, b3])


def state_list_ptr(rom, kong, state):
    return w(rom, 5, TABLES[kong] + 2 * state)


def entry(rom, addr):
    e = decode_entry(*(rd(rom, 5, addr + i) for i in range(4)))
    m = e["meta"]
    n = rd(rom, 5, m) // 4
    e["layout"] = [(rd(rom, 5, m + 1 + 2 * j), rd(rom, 5, m + 2 + 2 * j)) for j in range(n)]
    e["data"] = bytes(rd(rom, e["gbank"], e["src"] + i) for i in range(e["tiles"] * 16))
    return e


def render(e, pal=(255, 0, 85, 255)):
    from PIL import Image
    s8 = lambda v: v - 256 if v >= 128 else v
    pts = [(s8(y), s8(x)) for y, x in e["layout"]]
    if not pts:
        return Image.new("RGB", (8, 16), (255, 200, 200))
    minx = min(x for y, x in pts); miny = min(y for y, x in pts)
    im = Image.new("RGB", (max(x for y, x in pts) + 8 - minx, max(y for y, x in pts) + 16 - miny), (200, 255, 200))
    px = im.load(); t = e["data"]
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
