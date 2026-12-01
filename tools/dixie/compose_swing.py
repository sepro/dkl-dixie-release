#!/usr/bin/env python3
"""Make Dixie's frames for the swinging rope (rope list entries 0A-39, state $23) -> tools/dixie/art/swing_*.txt.

DKL1 (level id 9, x ~1216): grabbing a swinging rope sets the entry to $0A + the rope's phase (rope object $F9,
0-47, 3 game frames each; +24 mod 48 when facing left, sprite mirrored). The 48 entries use 25 different
metasprites, each drawn at its place on the swing arc (metasprite coordinates are relative to the Kong's X/Y,
which stay on the rope; the arc's pivot fits (y -102.5, x 16), radius ~99). DKL2 has no swinging rope, so each
frame is Diddy's frame turned into Dixie, the same way as the net hop (compose_net.py):
  - his tail removed (thin pixels more than 2 px away from the solid body),
  - his head erased around his face (largest white blob that isn't the feet; the feet are the white blob
    farthest from the pivot), hands kept,
  - body shrunk to SCALE about the head (she is smaller and slimmer),
  - her ponytail (28.0) flying away from her body, opposite to her motion along the arc (one frame per entry),
  - her hanging head from DKL2 28.0 pasted at its own size, her face on his face, neck notches closed.
Output keeps Diddy's metasprite coordinates, so every frame stays on the arc.

    .venv/bin/python tools/dixie/compose_swing.py [--png sheet.png]
"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dkl1anim as D, dkl2anim as A, build_gfx as B
import compose_net as N

STATE = 0x23
PIVOT = (-102.5, 16.0)
SCALE = N.SCALE
HAIR_GRAVITY = 1.0  # ponytail direction = -(her velocity, px per phase) + this much straight down ...
HAIR_BACK = 3.5     # ... + this much towards the back of her head
HAIR_RANGE = (-180, -35)  # allowed directions (degrees from straight down, + = her front): behind her, never across her face
HEAD_R = 8          # radius of Diddy's head (erased) around its centre
R1 = N.R1


def entries():
    """entry -> art name. One frame per entry: the same pose of Diddy's shows on the way out and on the way back,
    and her ponytail trails her motion, which differs."""
    return {e: f"swing_{e:02x}" for e in range(0x0A, 0x3A)}


def blobs(px, col):
    left = {k for k, c in px.items() if c == col}
    out = []
    while left:
        st = [left.pop()]; cc = set(st)
        while st:
            y, x = st.pop()
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    k = (y + a, x + b)
                    if k in left:
                        left.remove(k); cc.add(k); st.append(k)
        out.append(cc)
    return out


def centroid(ps):
    return sum(y for y, x in ps) / len(ps), sum(x for y, x in ps) / len(ps)


def no_tail(px):
    """Drop thin pixels (not in any fully opaque 3x3 block) lying more than 2 px from the solid body."""
    core = set()
    for (y, x) in px:
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                blk = [(y + a + i, x + b + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
                if all(k in px for k in blk):
                    core.update(blk)
    near = {(y + i, x + j) for (y, x) in core for i in range(-2, 3) for j in range(-2, 3)}
    return {k: c for k, c in px.items() if k in near}


def rotate(px, a):
    """Rotate a pixel dict by angle a (0 = unchanged; positive turns 'down' towards +x) about its top centre,
    nearest neighbour from the target side."""
    if not px or abs(a) < 0.05:
        return dict(px)
    ty = min(y for y, x in px)
    tx = sum(x for y, x in px if y == ty) / sum(1 for y, x in px if y == ty)
    ca, sa = math.cos(a), math.sin(a)
    r = max(math.hypot(y - ty, x - tx) for y, x in px) + 2
    out = {}
    for y in range(int(ty - r), int(ty + r) + 1):
        for x in range(int(tx - r), int(tx + r) + 1):
            dy, dx = y - ty, x - tx
            sy, sx = dy * ca + dx * sa, dx * ca - dy * sa          # inverse rotation
            k = (round(ty + sy), round(tx + sx))
            if k in px:
                out[(y, x)] = px[k]
    return out


def outlined(px):
    """Black outline where white hair touches empty space (rotation leaves bare white edges)."""
    out = dict(px)
    for (y, x), c in px.items():
        if c == 3:
            for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                k = (y + a, x + b)
                if k not in px:
                    out[k] = 1
    return out


def dixie_head():
    """28.0 split into head (own size), ponytail (shrinks with the body) and the head's face centroid."""
    an, fr, keep = N.HEAD["hang"]
    hair = N.HAIR["hang"]
    head, tail = {}, {}
    for (y, x), c in B.frame_pixels(A.anim(N.R2, an)["frames"][fr]).items():
        if keep(y, x):
            (tail if hair(y, x) else head)[(y, x)] = c
    face = centroid([k for k, c in head.items() if c == 3 and k[1] > -11])
    return head, tail, face


_parts = {}


def parts(entry):
    """(pixels without tail, white blobs, feet blob, face blob) of Diddy's frame."""
    if entry not in _parts:
        px = no_tail(N.diddy_pixels(entry, STATE))
        whites = [b for b in blobs(px, 3) if len(b) >= 6]
        whites.sort(key=lambda b: math.hypot(centroid(b)[0] - PIVOT[0], centroid(b)[1] - PIVOT[1]))
        _parts[entry] = (px, whites, whites[-1], max(whites[:-1], key=len))
    return _parts[entry]


def hair_angle(entry):
    """Ponytail direction (0 = straight down, positive towards +x = her front): opposite to her motion (face
    position one phase before/after), plus gravity and a pull to the back of her head; kept out of her face."""
    ph = entry - 0x0A
    (y0, x0), (y1, x1) = (centroid(parts(0x0A + (ph + d) % 48)[3]) for d in (-1, 1))
    vy, vx = (y1 - y0) / 2, (x1 - x0) / 2
    dy, dx = -vy + HAIR_GRAVITY, -vx - HAIR_BACK
    a = math.degrees(math.atan2(dx, dy))
    if a > 0:
        # swinging backwards the wind would blow it across her face: mirror it to her back (continuous at 0)
        a = -a
    return math.radians(max(HAIR_RANGE[0], min(HAIR_RANGE[1], a)))


def compose(entry):
    px, whites, feet, face = parts(entry)
    fy, fx = centroid(face)
    hy, hx = fy - 3, fx - 1                      # head centre: the cap sits above-behind the face (facing right)
    keep = set().union(*[b for b in whites if b is not face])
    keep |= {(y + a, x + b) for (y, x) in keep for a in (-1, 0, 1) for b in (-1, 0, 1)}
    body = {k: c for k, c in px.items()
            if k in keep or math.hypot(k[0] - hy, k[1] - hx) > HEAD_R or k in feet}
    head, tail, (dfy, dfx) = dixie_head()
    oy, ox = round(fy - dfy), round(fx - dfx)
    head = {(y + oy, x + ox): c for (y, x), c in head.items()}
    # her ponytail flies away from her body, trailing her motion (own length, over the body)
    hair = {(y + oy, x + ox): c for (y, x), c in tail.items()}
    ty, tx = min(y for y, x in hair), sum(x for y, x in hair) / len(hair)
    hair = rotate(N.shrink(hair, SCALE[0], SCALE[1], ty, tx), hair_angle(entry))   # slimmer, like the body
    hair = outlined(hair)
    ky, kx = SCALE
    out = N.shrink(body, ky, kx, hy, hx)         # about the head: hands stay next to it, on the rope
    out.update(hair)
    out.update(head)
    N.close_neck(out, set(head), max(y for y, x in head))
    opaque = {k: 1 for k in out}
    for b in blobs(opaque, 1):                   # stray leftovers of his cap: tiny loose clusters
        if len(b) <= 3:
            for k in b:
                del out[k]
    return out


def sheet(path, scale=4):
    from PIL import Image
    pal = [None, (0, 0, 0), (85, 85, 85), (255, 255, 255)]
    names = sorted(set(entries().values()))
    w, h = 48, 46
    im = Image.new("RGB", (2 * w * len(names), h), (185, 196, 154))
    for i, n in enumerate(names):
        e = int(n[-2:], 16)
        for j, px in enumerate((N.diddy_pixels(e, STATE), compose(e))):
            cy, cx = centroid(list(N.diddy_pixels(e, STATE)))
            for (y, x), c in px.items():
                X, Y = (2 * i + j) * w + round(x - cx) + w // 2, round(y - cy) + h // 2
                if 0 <= Y < h and (2 * i + j) * w <= X < (2 * i + j + 1) * w:
                    im.putpixel((X, Y), pal[c])
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


if __name__ == "__main__":
    for n in sorted(set(entries().values())):
        e = int(n[-2:], 16)
        B.write_art(n, compose(e),
                    f"Swinging rope, rope list entry {e:02X} (state $23, and every entry sharing its metasprite).\n"
                    "Diddy's DKL1 frame, tail and head removed, body shrunk, Dixie's DKL2 head 28.0 pasted.\n"
                    "Written by tools/dixie/compose_swing.py (rerunning it overwrites edits).")
    if "--png" in sys.argv:
        sheet(sys.argv[sys.argv.index("--png") + 1])
