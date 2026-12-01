#!/usr/bin/env python3
"""Dixie popping out of the tornado (state $20 entries 06-11) -> tools/dixie/art/pop_*.txt.

When the active Kong is hit, the partner arrives in a tornado (entries 00-05, no face, Diddy's kept) and pops out
of it spinning on the spot (06-10, 2 -> 12 game frames per entry; 11 is never shown). Diddy's pop-out, entry by
entry: 06-07 dark, still in the tornado; 08 side (facing left), 09 back with arms spread, 0A side (right) - all
three drawn as dark silhouettes -; 0B three-quarter front, arms out; 0C front, arms spread; 0D side (left);
0E back, arms spread; 0F side (right), arms out; 10 standing (right).

DKL2 has no such move. Dixie's frames are built from her own art, matched view by view:
  - side and three-quarter views: her twirl (anim 2A, spinning on the spot, the ponytail swinging around her):
    08 = 2A.8 (left), 0A = 2A.9 (right), 0B = 2A.2 (3/4 front), 0D = 2A.7 (left), 0F = 2A.4 (right, arm out),
    10 = 2A.F (end of the twirl, standing, hair settling), 11 = 24.0 (idle);
  - arms spread (09, 0C, 0E): Diddy's body (head removed, belly turned into her top, shrunk to her size about
    his feet) with her head: front = 27.2, back = 27.2 with the face area dark below the beret (DKL2 never
    shows the back of her head; Diddy's back views are dark too), and her ponytail streaming out level from the top of her head (the ponytail of twirl frame 2A.8);
  - 06-07: Diddy's dark tornado blob (his face hints darkened, shrunk) with her white ponytail lashing out;
  - 08-0A dark like Diddy's (greys -> black), her hair stays white.
Frames stand on Diddy's feet (y 19) and are centred on his body, in DKL1 metasprite coordinates.

    .venv/bin/python tools/dixie/compose_pop.py [--png sheet.png]
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dkl2anim as A, build_gfx as B
import compose_net as N

STATE = 0x20
FEET = 19                 # Diddy's feet row in these frames (DKL2 frames: y 0)
SCALE = N.SCALE           # Diddy's body -> hers (tornado blob)
BODY_SCALE = (0.9, 0.9)   # arms-spread bodies: slimmed less, so her shoulders stay wider than her own-size head
HAIR_SCALE = (1.0, 0.85)  # the 2A.8 ponytail, a little shorter
R2 = N.R2


def dixie(anim, frame, flip=False):
    """DKL2 frame in DKL1 coordinates (feet on FEET), optionally mirrored."""
    return {(y + FEET, -x if flip else x): c for (y, x), c in B.frame_pixels(A.anim(R2, anim)["frames"][frame]).items()}


def darken(px, level):
    """level 1: greys -> black (Diddy's dark silhouettes); level 2: also white -> grey (inside the tornado)."""
    m = {1: {1: 1, 2: 1, 3: 3}, 2: {1: 1, 2: 1, 3: 2}}[level]
    return {k: m[c] for k, c in px.items()}


def feet_x(px):
    xs = [x for (y, x) in px if y >= FEET - 4]
    return (min(xs) + max(xs)) / 2


def place(px, cx):
    """Move a frame so its feet are centred on cx."""
    d = round(cx - feet_x(px))
    return {(y, x + d): c for (y, x), c in px.items()}


def swoosh(flip):
    """Her ponytail streaming out level from the top of her head (twirl 2A.8, as in frame 08), attachment point
    (where it leaves the beret) at (0, 0), pointing right (or left when flipped)."""
    src = dixie(0x2A, 8)
    def hair(y, x, c):
        y -= FEET
        return y <= -26 or (x >= 4 and y <= -20) or (-25 <= y <= -21 and x >= 1 and c in (2, 3))
    h = {(y, x): c for (y, x), c in src.items() if hair(y, x, c)}
    ay, ax = -23 + FEET, 2
    h = N.shrink(h, HAIR_SCALE[0], HAIR_SCALE[1], ay, ax)
    return {(y - ay, -(x - ax) if flip else x - ax): c for (y, x), c in h.items()}


def head(back):
    """27.2's head without its tuft (the streaming ponytail replaces it), neck at (0, 0); also the beret's top
    corners (left, right) where the ponytail leaves it."""
    src = dixie(0x27, 2)
    h = {(y, x): c for (y, x), c in src.items() if -22 + FEET <= y <= -12 + FEET}
    if back:
        # back of her head: below the beret's grey band a dark silhouette, as Diddy's back views
        for (y, x) in list(h):
            if y >= -17 + FEET:
                edge = not all((y + a, x + b) in h for a, b in ((0, 1), (0, -1)))
                h[(y, x)] = 2 if edge else 1             # grey rim: the head stays apart from the dark body
    ny, nx = -12 + FEET, 2
    top = -22 + FEET
    xs = [x for (y, x) in h if y == top]
    corners = ((top - ny, min(xs) - nx), (top - ny, max(xs) - nx))
    return {(y - ny, x - nx): c for (y, x), c in h.items()}, corners


def composite(entry, back, flip_hair, dark):
    """Diddy's arms-spread body + her head and streaming ponytail."""
    chin, cx = {0x09: (1, 0), 0x0C: (0, -1), 0x0E: (0, -1)}[entry]
    px = N.diddy_pixels(entry, STATE)
    body = {k: c for k, c in px.items() if not (k[0] <= chin and abs(k[1] - cx) <= 6)}
    if not back:                                   # his white belly -> her top, black rim
        belly = {k for k, c in body.items() if c == 3 and chin < k[0] < 8 and abs(k[1] - cx) <= 6}
        for k in belly:
            body[k] = 2
    if dark:
        body = darken(body, 1)
    fx = feet_x(body)
    ky, kx = BODY_SCALE
    out = N.shrink(body, ky, kx, FEET, fx)
    ny, nx = round(FEET + (chin + 1 - FEET) * ky), round(fx + (cx - fx) * kx)   # his neck after shrinking
    hd, corners = head(back)
    cy, cxx = corners[0] if flip_hair else corners[1]
    hd = {(y + ny, x + nx): c for (y, x), c in hd.items()}
    hair = {(y + ny + cy, x + nx + cxx): c for (y, x), c in swoosh(flip_hair).items()}
    out.update(hair)
    out.update(hd)
    N.close_neck(out, set(hd), ny)
    return out


def tornado(entry, flip_hair):
    """Diddy still inside the tornado: his dark blob (face hints darkened, shrunk) + her ponytail lashing out."""
    px = darken(N.diddy_pixels(entry, STATE), 2)
    fx = feet_x(px)
    out = N.shrink(px, SCALE[0], SCALE[1], FEET, fx)
    top = min(y for y, x in out)
    xs = [x for (y, x) in out if y <= top + 2]
    ax = min(xs) + 2 if flip_hair else max(xs) - 2   # out of the blob's upper corner, streaming outwards
    for (y, x), c in swoosh(flip_hair).items():
        out[(y + top + 2, x + ax)] = c
    return out


def frames():
    cx = {e: feet_x(N.diddy_pixels(e, STATE)) for e in range(0x06, 0x12)}
    return {
        0x06: tornado(0x06, False),
        0x07: tornado(0x07, True),
        0x08: place(darken(dixie(0x2A, 8), 1), cx[0x08]),
        0x09: composite(0x09, back=True, flip_hair=True, dark=True),
        0x0A: place(darken(dixie(0x2A, 9), 1), cx[0x0A]),
        0x0B: place(dixie(0x2A, 2), cx[0x0B]),
        0x0C: composite(0x0C, back=False, flip_hair=False, dark=False),
        0x0D: place(dixie(0x2A, 7), cx[0x0D]),
        0x0E: composite(0x0E, back=True, flip_hair=True, dark=False),
        0x0F: place(dixie(0x2A, 4), cx[0x0F]),
        0x10: place(dixie(0x2A, 0xF), cx[0x10]),
        0x11: place(dixie(0x24, 0), cx[0x11]),
    }


def sheet(path, scale=5):
    from PIL import Image
    pal = [None, (0, 0, 0), (85, 85, 85), (255, 255, 255)]
    fr = frames()
    w, h = 52, 44
    im = Image.new("RGB", (w * len(fr), 2 * h), (185, 196, 154))
    for i, e in enumerate(sorted(fr)):
        for j, px in enumerate((N.diddy_pixels(e, STATE), fr[e])):
            for (y, x), c in px.items():
                X, Y = i * w + x + w // 2, j * h + y + h - 22
                if 0 <= Y - j * h < h and i * w <= X < (i + 1) * w:
                    im.putpixel((X, Y), pal[c])
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


if __name__ == "__main__":
    for e, px in sorted(frames().items()):
        B.write_art(f"pop_{e:02x}", px,
                    f"Partner pops out of the tornado, state $20 entry {e:02X} (tools/dixie/compose_pop.py;\n"
                    "rerunning it overwrites edits). Built from Dixie's DKL2 frames, matched to Diddy's view.")
    if "--png" in sys.argv:
        sheet(sys.argv[sys.argv.index("--png") + 1])
