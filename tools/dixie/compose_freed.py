#!/usr/bin/env python3
"""Dixie freed from the DK barrel (DK breaks it) -> frames for the bank 6 object list 06:6A9E-6AD6.

Writes tools/dixie/art/freed_XXXX.txt (fitted pixels) and tools/dixie/freed_layout.py (object layouts, shared
where frames fit the same one); tools/dixie/build_gfx.py turns them into tiles, bank 6 metasprites and list
entries. Option B (helicopter) is the one built.

When DK breaks the DK barrel (level 1: run into it with B held, it bursts at once), the partner jumps out as an
object of its own, not the player: list 06:6A56 + 4*n, 4-byte entries [b0 b1 b2 b3] in the player format
(gfx bank / source / tiles from b1-b3), metasprite = ((b1&$3F)|$40)<<8|b0 in BANK 6. 06:6A56-6A9A is the same
scene with DK inside (Diddy breaks it: unchanged). 06:6A9E-6AD6 (15 entries, tiles in banks $12/$16, untouched
by the mod) is Diddy, played once, 3-6 game frames each (recorded, save state dkl1_dk_barrel):
    6A9E 6AA2   barrel bursting, Diddy's tail curl and cap poking out
    6AA6 6AAA   his head and tail come out of the pieces
    6AAE        stands, side view facing right            6AB2        three-quarter front
    6AB6-6ABE   crouches looking up (jumps up behind DK)
    6AC2-6AD6   spins round while flying up off the top of the screen: side, back, back, 3/4 left, 3/4 front, front

Proposed Dixie frames (DKL2 art, DKL1 colours: her light grey shows white), matched view by view:
    barrel (6A9E-6AAA): Diddy's barrel pieces, his tail/cap/head cut out, her beret, ponytail and front head (27.2)
    6AAE 24.0 idle  6AB2 27.1 turn 3/4  6AB6-6ABE 26.0-26.2 jump take-off
    rise, option A "twirl": 2A.4 2A.C 2A.D 2A.7 2A.2 2A.3 (her ponytail twirl has the same side/back/front views)
    rise, option B "heli":  25.0-25.5 (helicopter spin: she spins her ponytail and flies up)
Frames stand on Diddy's lowest row and are centred on his feet.

Limits (the object engine, 06:65C8-66CE): a frame streams into a 12-tile half of an object VRAM slot, so at most
6 objects (8x16) per frame. The rise frames are shrunk to RISE_SCALE and every frame is covered by the 6 objects
that keep the most pixels (beam search); pixels outside them are dropped. Metasprites must stay in bank 6, where
only Diddy's own 157 bytes are free (4998-49CB, 4A00-4A68), so frames share a layout where one fits them all:
SHARED groups get one layout fitted to the union of their pixels.

    .venv/bin/python tools/dixie/compose_freed.py [--png sheet.png]     (slow: a few minutes of beam search)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dkl2anim as A, build_gfx as B
import compose_net as N, compose_pop as P

ROM1 = (Path(__file__).resolve().parents[2] / "rom" / "dkl1.gb").read_bytes()
ENTRIES = list(range(0x6A9E, 0x6ADA, 4))
TIMING = [6, 4, 5, 6, 5, 5, 6, 3, 3, 3, 3, 3, 3, 3, 3]   # game frames per entry (recorded)
R2 = N.R2


def off(bank, addr):
    return bank * 0x4000 + addr - 0x4000


def diddy(addr):
    """Diddy's frame of list entry 06:addr, metasprite coordinates (y, x) -> colour."""
    b0, b1, b2, b3 = ROM1[off(6, addr):off(6, addr) + 4]
    bank = ((b2 << 2) | (b1 >> 6)) & 0x1F
    v = (b3 << 8 | b2) >> 2
    src = (((v >> 8) | 0x40) << 8) | (v & 0xE0)
    ms = (((b1 & 0x3F) | 0x40) << 8) | b0
    n = ROM1[off(6, ms)] // 4
    px = {}
    for k in range(n):
        dy, dx = (A.s8(ROM1[off(6, ms) + 1 + 2 * k + j]) for j in range(2))
        d = ROM1[off(bank, src) + 32 * k: off(bank, src) + 32 * k + 32]
        for ty in range(16):
            lo, hi = d[2 * ty], d[2 * ty + 1]
            for tx in range(8):
                c = ((hi >> (7 - tx)) & 1) << 1 | ((lo >> (7 - tx)) & 1)
                if c:
                    px[(dy + ty, dx + tx)] = c
    return px


def feet(px):
    yb = max(y for y, x in px)
    xs = [x for (y, x) in px if y >= yb - 4]
    return yb, (min(xs) + max(xs)) / 2


def dixie_on(anim, frame, ref):
    """DKL2 frame standing on ref's lowest row, centred on ref's feet."""
    src = {(y, x): c for (y, x), c in B.frame_pixels(A.anim(R2, anim)["frames"][frame]).items()}
    yb, cx = feet(ref)
    syb, scx = feet(src)
    dy, dx = yb - syb, round(cx - scx)
    return {(y + dy, x + dx): c for (y, x), c in src.items()}


def barrel(addr):
    """Barrel pieces without Diddy's tail, cap and head; her beret / head and ponytail pasted in."""
    px = diddy(addr)
    tail = lambda y, x: x <= 5 and y <= (21 if addr == 0x6AAA else 7) and not (x >= 2 and y >= 8)
    if addr in (0x6A9E, 0x6AA2):
        head_box = lambda y, x: y <= 2 and 10 <= x <= 19                 # his cap
    else:
        head_box = lambda y, x: y <= 9 and 8 <= x <= 20                  # cap and face
    out = {k: c for k, c in px.items() if not tail(*k) and not head_box(*k)}
    hd, corners = P.head(back=False)                                     # 27.2's head, neck at (0, 0)
    if addr in (0x6A9E, 0x6AA2):
        top = {k: c for k, c in hd.items() if k[0] <= min(y for y, x in hd) + 3}   # beret only
        ny, nx = 10 + (addr == 0x6AA2), 14
        part = {(y + ny, x + nx): c for (y, x), c in top.items()}
        cy, cx = corners[0]
        hair = {(y + ny + cy + 1, x + nx + cx - 2): c for (y, x), c in P.swoosh(True).items()
                if x >= -8}                                              # just the tip of the ponytail
    else:
        ny, nx = 10, 14
        part = {(y + ny, x + nx): c for (y, x), c in hd.items()}
        cy, cx = corners[0]
        hair = {(y + ny + cy, x + nx + cx): c for (y, x), c in P.swoosh(True).items()}
    out.update(hair)
    out.update(part)
    return out


PLAIN = {0x6AAE: (0x24, 0), 0x6AB2: (0x27, 1), 0x6AB6: (0x26, 0), 0x6ABA: (0x26, 1), 0x6ABE: (0x26, 2)}
RISE = {
    "twirl": [(0x2A, 4), (0x2A, 0xC), (0x2A, 0xD), (0x2A, 7), (0x2A, 2), (0x2A, 3)],
    "heli": [(0x25, 0), (0x25, 1), (0x25, 2), (0x25, 3), (0x25, 4), (0x25, 5)],
}


def frames(option="twirl"):
    out = {}
    for a in ENTRIES:
        ref = diddy(a)
        if a <= 0x6AAA:
            out[a] = barrel(a)
        elif a in PLAIN:
            out[a] = dixie_on(*PLAIN[a], ref)
        else:
            out[a] = dixie_on(*RISE[option][(a - 0x6AC2) // 4], ref)
    return out


def sheet(path, scale=5):
    from PIL import Image
    pal = [None, (0, 0, 0), (85, 85, 85), (255, 255, 255)]
    rows = [{a: diddy(a) for a in ENTRIES}, frames("twirl"), frames("heli")]
    w, h = 48, 44
    im = Image.new("RGB", (w * len(ENTRIES), h * len(rows)), (185, 196, 154))
    for j, fr in enumerate(rows):
        for i, a in enumerate(ENTRIES):
            for (y, x), c in fr[a].items():
                X, Y = i * w + x + 12, j * h + y + 14
                if i * w <= X < (i + 1) * w and j * h <= Y < (j + 1) * h:
                    im.putpixel((X, Y), pal[c])
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


MAX_OBJS = 6
RISE_SCALE = (0.95, 0.85)       # (height, width): the helicopter frames, so the trimmed blade tips stay small
SHARED = [(0x6A9E, 0x6AA2), (0x6AAE, 0x6AB2, 0x6ABA)]
OPTION = "heli"


def cover_max(px, n=MAX_OBJS, beam=40):
    """n 8x16 objects keeping the most pixels. The anchor is the leftmost uncovered pixel. -> [(y0, x0)]"""
    states = [(frozenset(px), ())]
    for _ in range(n):
        nxt = {}
        for left, objs in states:
            if not left:
                nxt[left] = (left, objs); continue
            py, pxx = min(left, key=lambda k: (k[1], k[0]))
            ys = [k[0] for k in left]
            for y0 in range(min(ys) - 15, max(ys) + 1):
                for x0 in range(pxx - 7, pxx + 1):
                    rest = frozenset(k for k in left if not (y0 <= k[0] < y0 + 16 and x0 <= k[1] < x0 + 8))
                    if len(rest) < len(left):
                        nxt.setdefault(rest, (rest, objs + ((y0, x0),)))
        states = sorted(nxt.values(), key=lambda s: (len(s[0]), len(s[1])))[:beam]
    return list(min(states, key=lambda s: (len(s[0]), len(s[1])))[1])


def inside(k, objs):
    return any(y0 <= k[0] < y0 + 16 and x0 <= k[1] < x0 + 8 for y0, x0 in objs)


def fitted():
    """-> ({entry: pixels kept}, {entry: layout name}, {layout name: [(y0, x0)]})"""
    fr = frames(OPTION)
    for a in ENTRIES[9:]:
        yb, cx = feet(fr[a])
        fr[a] = N.shrink(fr[a], *RISE_SCALE, yb, cx)
    groups = [g for g in SHARED] + [(a,) for a in ENTRIES if not any(a in g for g in SHARED)]
    use, lays = {}, {}
    for g in groups:
        union = {}
        for a in g:
            union.update({k: 1 for k in fr[a]})
        name = f"freed_{g[0]:04x}"
        lays[name] = cover_max(union)
        for a in g:
            use[a] = name
    kept = {a: {k: c for k, c in fr[a].items() if inside(k, lays[use[a]])} for a in ENTRIES}
    for a in ENTRIES:
        print(f"{a:04X} layout {use[a]} ({len(lays[use[a]])} objects), {len(fr[a]) - len(kept[a])} pixels dropped")
    return kept, use, lays


def write():
    kept, use, lays = fitted()
    for a, px in kept.items():
        B.write_art(f"freed_{a:04x}", px,
                    f"Dixie out of the DK barrel, object list entry 06:{a:04X} (tools/dixie/compose_freed.py;\n"
                    "rerunning it overwrites edits). Object coordinates, no DY. Pixels must stay inside the layout\n"
                    f"{use[a]} in tools/dixie/freed_layout.py.")
    out = ['"""Generated by tools/dixie/compose_freed.py: object layouts (8x16, (y0, x0) in object coordinates) for',
           'the DK-barrel partner object, list 06:6A9E-6AD6, and which layout each entry uses."""', "",
           "LAYOUTS = {"]
    out += [f"    {n!r}: {[tuple(o) for o in l]}," for n, l in lays.items()]
    out += ["}", "", "ENTRIES = {  # list entry (bank 6) -> (art name, layout name)"]
    out += [f"    0x{a:04X}: ('freed_{a:04x}', {use[a]!r})," for a in ENTRIES]
    out += ["}", ""]
    (Path(__file__).resolve().parent / "freed_layout.py").write_text("\n".join(out))


if __name__ == "__main__":
    write()
    if "--png" in sys.argv:
        sheet(sys.argv[sys.argv.index("--png") + 1])
