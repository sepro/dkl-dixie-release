#!/usr/bin/env python3
"""Make Dixie's frames for the net hop (rope list entries 42-48, states $19/$23) -> tools/dixie/art/net_*.txt.

DKL1: holding the d-pad away from the rope's side, with another rope 32 px away (the net in the tall mast level,
level id 11), plays 42-48 (hop to the next rope), then 3A-41 (swing round it). DKL2 has no such move, so each frame
is Diddy's DKL1 frame with:
  - his head and tail removed (`erase` region),
  - his white belly turned dark grey (her top) with a black rim so it keeps its shape (`belly` box),
  - the white chin rows under her head turned black (neck), elsewhere removed (`chin` box),
  - a Dixie head from DKL2 pasted on (`head`, mirrored with `flip`, moved by `off` = (dy, dx)):
    42/43/48 the head and long hanging ponytail of 28.0 (the rope hanging frame shown before and after the hop),
    44-47 the front head of 27.2.
Coordinates are DKL1 metasprite pixels (as tools/dixie/grid output: y down, x right, Diddy's origin).
The art files are the build input: rerunning this overwrites hand edits made to them.

    .venv/bin/python tools/dixie/compose_net.py            # write the art files
    .venv/bin/python tools/dixie/compose_net.py --png out.png   # also a side-by-side sheet (Diddy | Dixie)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dkl1anim as D, dkl2anim as A, build_gfx as B

R1, R2 = D.load(), A.load()

SCALE = (0.85, 0.75)   # (height, width) of the body: Dixie is shorter and slimmer than Diddy (standing ~25 px to ~28, front torso ~11 px wide to ~14; her head is used at its own size)

HEAD = {  # (DKL2 anim, frame, keep(y, x) -> part of the head/hair, in the DKL2 frame's coordinates)
    "front": (0x27, 2, lambda y, x: y <= -12),
    "hang": (0x28, 0, lambda y, x: y <= -17 or x <= -12),
}
HAIR = {  # part of the kept pixels that hangs along the body: shrunk with the body instead of kept at head size
    "hang": lambda y, x: y > -17,
}
SPEC = {
    0x42: dict(head="hang", flip=True, off=(15, -20), belly=(6, 11, -16, -9),
               erase=lambda y, x: y <= -1 or (17 <= y <= 24 and -12 <= x <= -8) or y >= 25),
    0x43: dict(head="hang", flip=True, off=(16, -14), belly=(5, 12, -14, -5),
               erase=lambda y, x: y < -2 or (y <= 1 and -12 <= x <= 1) or (20 <= y <= 25 and -11 <= x <= -6) or y >= 26),
    0x44: dict(head="front", flip=False, off=(13, -6), belly=(3, 13, -14, -2), chin=(0, 1, -9, 5),
               erase=lambda y, x: (y <= -1 and -9 <= x <= 5) or (15 <= y <= 23 and -9 <= x <= -5) or y >= 24),
    0x45: dict(head="front", flip=False, off=(13, -1), belly=(2, 11, -8, 4), chin=(-1, 0, -5, 8),
               erase=lambda y, x: (y <= -2 and -5 <= x <= 9) or (13 <= y <= 23 and -4 <= x <= -1) or y >= 24),
    0x46: dict(head="front", flip=False, off=(13, 1), belly=(2, 10, -4, 8), chin=(-2, 0, -3, 10),
               erase=lambda y, x: (y <= -3 and -3 <= x <= 12) or (20 <= y <= 23 and 1 <= x <= 6) or y >= 24),
    0x47: dict(head="front", flip=False, off=(13, 4), belly=(3, 10, -3, 10), chin=(-2, 0, -1, 12),
               erase=lambda y, x: (y <= -3 and -1 <= x <= 13) or (22 <= y <= 23 and 5 <= x <= 9) or y >= 24),
    0x48: dict(head="hang", flip=False, off=(16, 12), belly=(4, 11, 7, 15), chin=(0, 1, 0, 12),
               erase=lambda y, x: (y <= -4 and 0 <= x <= 14) or (-3 <= y <= -1 and 0 <= x <= 12)
               or (y == 24 and x >= 12) or y >= 25),
}


def diddy_pixels(entry, state=0x19):
    """Diddy's DKL1 list entry as {(y, x): colour} in metasprite coordinates."""
    e = D.entry(R1, D.state_list_ptr(R1, "diddy", state) + 4 * entry)
    px = {}
    for j, (dy, dx) in enumerate(e["layout"]):
        dy, dx = B.s8(dy), B.s8(dx)
        for ty in range(16):
            b = (2 * j + ty // 8) * 16 + (ty % 8) * 2
            if b + 1 >= len(e["data"]):
                continue
            lo, hi = e["data"][b], e["data"][b + 1]
            for tx in range(8):
                c = ((hi >> (7 - tx)) & 1) << 1 | ((lo >> (7 - tx)) & 1)
                if c:
                    px[(dy + ty, dx + tx)] = c
    return px


def compose(entry):
    sp = SPEC[entry]
    out = {k: c for k, c in diddy_pixels(entry).items() if not sp["erase"](*k)}
    an, fr, keep = HEAD[sp["head"]]
    dy, dx = sp["off"]
    hair = HAIR.get(sp["head"], lambda y, x: False)
    head, tail = {}, {}
    for (y, x), c in B.frame_pixels(A.anim(R2, an)["frames"][fr]).items():
        if keep(y, x):
            (tail if hair(y, x) else head)[(y + dy, (-x if sp["flip"] else x) + dx)] = c
    if "chin" in sp:
        y0, y1, x0, x1 = sp["chin"]
        for (y, x), c in list(out.items()):
            if c == 3 and y0 <= y <= y1 and x0 <= x <= x1:
                hx = [X for (Y, X) in head if Y == y]
                if hx and min(hx) - 1 <= x <= max(hx) + 1:
                    out[(y, x)] = 1
                else:
                    del out[(y, x)]
    y0, y1, x0, x1 = sp["belly"]
    belly = {k for k, c in out.items() if c == 3 and y0 <= k[0] <= y1 and x0 <= k[1] <= x1}
    for k in belly:
        out[k] = 2
    for (y, x), c in list(out.items()):
        if c == 2 and (y, x) not in belly and any((y + a, x + b) in belly for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0))):
            out[(y, x)] = 1
    # Dixie is smaller and slimmer than Diddy: shrink his body about its centre, then seat her head (own size)
    # on the shrunken neck
    out.update(tail)                       # her ponytail hangs over his back
    ky, kx = sp.get("scale", SCALE)
    ys = [y for y, x in out]; xs = [x for y, x in out]
    ay, ax = (min(ys) + max(ys)) / 2, (min(xs) + max(xs)) / 2
    out = shrink(out, ky, kx, ay, ax)
    ny, nx = max(y for y, x in head), sum(x for y, x in head) / len(head)
    sy, sx = round((ny - ay) * (ky - 1)), round((nx - ax) * (kx - 1))
    head = {(y + sy, x + sx): c for (y, x), c in head.items()}
    out.update(head)
    close_neck(out, set(head), ny + sy)
    return out


def close_neck(px, head, chin):
    """Fill the empty notches and pinholes where her head meets his shrunken body: in rows chin-7 .. chin+3 and
    within 2 px of the head's sides, an empty pixel with opaque pixels within 3 px in at least 3 of the 4
    directions becomes black (her outline colour)."""
    hx = [x for (y, x) in head]
    x0, x1 = min(hx) - 2, max(hx) + 2
    for _ in range(3):
        add = []
        for y in range(chin - 7, chin + 4):
            for x in range(x0, x1 + 1):
                if (y, x) in px:
                    continue
                dirs = sum(any((y + a * d, x + b * d) in px for d in (1, 2, 3))
                           for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)))
                if dirs >= 3:
                    add.append((y, x))
        if not add:
            break
        for k in add:
            px[k] = 1


def shrink(px, ky, kx, ay, ax):
    """Area-weighted downscale about (ay, ax): a target pixel is drawn when at least 30% of the source area it
    covers is opaque; its colour is the most common one there (ties to the darker), so outlines survive."""
    ys = [y for y, x in px]; xs = [x for y, x in px]
    ty0, ty1 = int((min(ys) - ay) * ky + ay) - 1, int((max(ys) + 1 - ay) * ky + ay) + 1
    tx0, tx1 = int((min(xs) - ax) * kx + ax) - 1, int((max(xs) + 1 - ax) * kx + ax) + 1
    out = {}
    n = 4                                          # samples per axis per target pixel
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            votes = {}
            for i in range(n):
                for j in range(n):
                    sy = (ty + (i + .5) / n - ay) / ky + ay
                    sx = (tx + (j + .5) / n - ax) / kx + ax
                    c = px.get((int(sy // 1), int(sx // 1)), 0)
                    votes[c] = votes.get(c, 0) + 1
            opaque = n * n - votes.pop(0, 0)
            if opaque >= .3 * n * n:
                out[(ty, tx)] = max(votes, key=lambda c: (votes[c], -c))
    return out


def sheet(path, scale=4):
    from PIL import Image
    pal = [None, (0, 0, 0), (85, 85, 85), (255, 255, 255)]
    box = (-24, -30, 26, 34)
    w, h = box[2] - box[0], box[3] - box[1]
    im = Image.new("RGB", (2 * w * len(SPEC), h), (185, 196, 154))
    for i, e in enumerate(sorted(SPEC)):
        for j, px in enumerate((diddy_pixels(e), compose(e))):
            for (y, x), c in px.items():
                X, Y = (2 * i + j) * w + x - box[0], y - box[1]
                if 0 <= Y < h:
                    im.putpixel((X, Y), pal[c])
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


if __name__ == "__main__":
    for e, sp in sorted(SPEC.items()):
        an, fr, _ = HEAD[sp["head"]]
        B.write_art(f"net_{e:02x}", compose(e),
                    f"Rope list entry {e:02X} (states $19/$23): hop to the next rope of a net (level id 11).\n"
                    f"Diddy's DKL1 frame, head and tail removed, belly recoloured, Dixie's DKL2 head {an:02X}.{fr}"
                    f"{' mirrored' if sp['flip'] else ''}.\nWritten by tools/dixie/compose_net.py (rerunning it overwrites edits).")
    if "--png" in sys.argv:
        sheet(sys.argv[sys.argv.index("--png") + 1])
