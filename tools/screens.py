"""DKL1's own title and game-over pictures, decoded from the player's ROM.

The new pictures ship only as a per-pixel difference from these (see build_dixie.py), so they are
rebuilt here: tree-coded tiles (decoder 00:0CD8, node tables in bank 0 $3D00-$3FFF) plus tilemaps in
the 00:00A4 format. A picture is a list of rows of colour indices 0-3.
"""


def rd(rom, bank, a):
    return rom[a] if a < 0x4000 else rom[bank * 0x4000 + a - 0x4000]


def tree_decode(rom, bank, src, ntiles):
    out = bytearray()
    o = src
    c = rd(rom, bank, o); o += 1; b = 8
    while len(out) < ntiles * 16:
        node = 0xFE
        while True:
            a = rom[0x3F00 + node]
            bit = c >> 7; c = (c << 1) & 0xFF
            if bit:
                h = 0x3E
            else:
                h = 0x3D; a = ((a << 4) | (a >> 4)) & 0xFF
            nxt = rom[h * 256 + node]; b -= 1
            if b == 0:
                c = rd(rom, bank, o); o += 1; b = 8
            if not a & 0x80:
                out.append(nxt)
                break
            node = nxt
    return bytes(out)


def asset(rom, n):
    """Asset table bank 7 $4001, 5 bytes: count, src lo, src hi, dest lo | bank (0 = $12), dest hi."""
    e = [rd(rom, 7, 0x4001 + 5 * n + k) for k in range(5)]
    bank = (e[3] & 0x0F) or 0x12
    return tree_decode(rom, bank, e[2] << 8 | e[1], e[0])


def map_decode(rom, bank, a):
    """-> (w, h, ids, address after the stream)."""
    w, h = rd(rom, bank, a), rd(rom, bank, a + 1)
    a += 2
    out = []
    while len(out) < w * h:
        x = rd(rom, bank, a); a += 1
        if x < 0xFD:
            out.append(x)
        elif x == 0xFD:
            out += [rd(rom, bank, a)] * 3; a += 1
        else:
            n, v = rd(rom, bank, a), rd(rom, bank, a + 1); a += 2
            out += [(v + (x - 0xFE) * k) & 0xFF for k in range(n)]
    return w, h, out[:w * h], a


def tile_rows(data):
    rows = []
    for y in range(8):
        lo, hi = data[2 * y], data[2 * y + 1]
        rows.append([((hi >> (7 - x)) & 1) << 1 | ((lo >> (7 - x)) & 1) for x in range(8)])
    return rows


def render(w, h, ids, tile_of):
    pic = [[0] * (8 * w) for _ in range(8 * h)]
    for i, t in enumerate(ids):
        rows = tile_rows(tile_of(i // w, t))
        for y in range(8):
            pic[(i // w) * 8 + y][(i % w) * 8:(i % w) * 8 + 8] = rows[y]
    return pic


def title(rom):
    """160x144: logo rows 0-3 address tiles from $8800 (ids < $80 = logo tiles at $9000), rows 4-17 from $8000."""
    logo, scene = asset(rom, 0x07), asset(rom, 0x08)
    vram = bytearray(0x1800)
    vram[0:len(scene)] = scene
    vram[0x1000:0x1000 + len(logo)] = logo
    w, h1, top, a = map_decode(rom, 1, 0x5FDB)
    _, h2, bottom, _ = map_decode(rom, 1, a)

    def tile_of(row, t):
        off = (0x1000 + 16 * t if t < 0x80 else 16 * t) if row < h1 else 16 * t
        return vram[off:off + 16]
    return render(w, h1 + h2, top + bottom, tile_of)


def game_over(rom):
    """128x128 picture: asset $15 at $9000 ($8800 addressing, so the id is the index in the stream)."""
    tiles = asset(rom, 0x15)
    w, h, ids, _ = map_decode(rom, 1, 0x6049)
    return render(w, h, ids, lambda row, t: tiles[16 * t:16 * t + 16])
