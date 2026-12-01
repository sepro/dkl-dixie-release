#!/usr/bin/env python3
"""Make Dixie's crawl frames (state $18 entries 00-0B, on all fours under low ceilings) -> tools/dixie/art/crawl_*.txt.

DKL1 enters state $18 by itself where the ceiling is too low to stand (e.g. level id 18, save state dkl1_crouch):
00 is the drop to all fours, 01-0B loop while she moves (about 6-7 game frames each). DKL2 has no crawl, so each
frame is built on Diddy's DKL1 crawl frame (his arm and leg motion):
  - his tail removed (it arches up over his back, hangs behind his rump, tip on the floor),
  - his head removed (cap and white face at the front),
  - his deep torso replaced by her slim one: TORSO_T px deep, DROP px below his back line, dark grey top with a
    black outline; below it only his arms and legs stay (no belly), under her head only his hands (no dark
    grey chin/forearm band, it read as a shadow),
  - the whole body a little shorter front to back (SCALE_X), specks removed,
  - Dixie's head and ponytail from DKL2's lowest crouch frame 2C.1 placed where his head was, following his head's
    bob (aligned on the cap's front tip), the ponytail swinging a pixel with the stride (SWAY).
Coordinates are DKL1 metasprite pixels (y down, x right, Diddy's origin). Rerunning overwrites hand edits.

    .venv/bin/python tools/dixie/compose_crawl.py              # write the art files
    .venv/bin/python tools/dixie/compose_crawl.py --png out.png
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dkl2anim as A, build_gfx as B
from compose_net import diddy_pixels, shrink, close_neck

R2 = A.load()
STATE = 0x18
ENTRIES = range(12)
SCALE_X = 0.88                # his body length -> hers
TORSO_T = 7                   # her torso depth (his is 10-12 px)
DROP = 2                      # her back (and head) this much lower than his
NECK_X = 3                    # where her torso meets her head

HEAD_SRC = (0x2C, 1)
# head + ponytail of 2C.1 (DKL2 coordinates): cap and face at the front, the ponytail sweeping back over her back
HAIR = lambda y, x, c: y <= -13 and x <= 3        # the ponytail puff (sways)
HEAD_KEEP = lambda y, x: (x >= 2 and y <= -3) or y <= -13   # cap, face, ponytail; not her back under the hair
BRIM = (-12, 12)                                    # front tip of her cap in 2C.1
SWAY = [0, 0, -1, -1, 0, 0, 0, -1, -1, 0, 0, 0]     # ponytail dx per entry (trails a pixel on the push-offs)


def tail_pixels(px):
    """His tail: a 2 px black line arching over his back and hanging down behind his rump, tip trailing back.
    Flood fill through black pixels from the top of the arch, left of his back (x <= -12), never through a pixel
    with dark grey or white beside it (the hind leg's outline)."""
    def bare(y, x):
        return px.get((y, x)) == 1 and not any(px.get((y + a, x + b), 0) in (2, 3)
                                                for a, b in ((-1, 0), (1, 0), (0, -1), (0, 1)))
    seen = set()
    todo = [k for k in px if k[0] <= 3]
    while todo:
        y, x = todo.pop()
        if (y, x) in seen:
            continue
        seen.add((y, x))
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                k = (y + a, x + b)
                if k not in seen and k[1] <= -12 and bare(*k):
                    todo.append(k)
    # its tip, lying back along the floor behind the hind foot (black line with nothing grey/white above or below)
    seen |= {(y, x) for (y, x), c in px.items() if c == 1 and y >= 12 and x <= -17
             and px.get((y - 1, x), 0) not in (2, 3) and px.get((y + 1, x), 0) not in (2, 3)}
    return seen


def is_head(y, x):
    return x >= 2 and y <= 17


def diddy_brim(px):
    """Front tip of Diddy's cap: rightmost black pixel in the top rows of his head."""
    pts = [(y, x) for (y, x), c in px.items() if c == 1 and x >= 6 and y <= 8]
    top = min(y for y, x in pts)
    row = [x for y, x in pts if y == top + 1] or [x for y, x in pts if y == top]
    return top + 1, max(row)


def head_pixels(e):
    f = A.anim(R2, HEAD_SRC[0])["frames"][HEAD_SRC[1]]
    out = {}
    for (y, x), c in B.frame_pixels(f).items():
        if HEAD_KEEP(y, x):
            out[(y, x + (SWAY[e] if HAIR(y, x, c) else 0))] = c
    return out


def torso(body):
    """Her slim torso along his back line: TORSO_T px deep from DROP px below his back's top, from his rump to her
    neck. Her top: dark grey back with a black outline and a black underside (her DKL2 body is black with dark
    grey folds); the grey keeps it apart from the black of her head."""
    cols = {}
    for (y, x) in body:
        if x <= NECK_X and y <= 9:                      # his back (lower: the hind leg)
            cols[x] = min(cols.get(x, 99), y)
    xs = sorted(cols)
    hip = xs[0]
    out = {}
    for x in range(hip, NECK_X + 1):
        top = min(cols.get(x, 99), cols.get(x - 1, 99), cols.get(x + 1, 99)) + DROP
        if top > 20:
            continue
        t = TORSO_T - (1 if x - hip < 2 else 0)          # round the rump
        for y in range(top, top + t):
            edge = y == top or y >= top + t - 3 or x == hip   # black outline and underside, grey back
            out[(y, x)] = 1 if edge else 2
    return out


def limbs(body, tor):
    """His arms and legs below her torso: grey and white pixels, and the black outline next to them. His belly
    (plain black between the legs) goes: a black pixel stays only beside a limb colour. Under her head (x >= 3) only the hands stay (white and their outline):
    his dark grey chin and forearm there read as a shadow."""
    bottom = {}
    for (y, x) in tor:
        bottom[x] = max(bottom.get(x, -99), y)
    hip = min(bottom)
    below = {k: c for k, c in body.items() if k[0] > bottom.get(k[1], 12)}
    out = {k: c for k, c in body.items() if k[1] < hip}   # behind her rump it is all hind leg: keep it whole
    for (y, x), c in below.items():
        near = [below.get((y + a, x + b), 0) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
        if x >= 3:
            if c == 3 or (c == 1 and 3 in near):
                out[(y, x)] = c
        elif c != 1:
            out[(y, x)] = c
        elif any(n in (2, 3) for n in near):            # outline: beside a limb colour
            out[(y, x)] = c
    return out


def despeckle(px, min_size=3):
    """Drop little islands (8-connected groups under min_size px) the limb filter leaves behind."""
    seen, out = set(), {}
    for k in px:
        if k in seen:
            continue
        group, todo = [], [k]
        seen.add(k)
        while todo:
            y, x = todo.pop()
            group.append((y, x))
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    n = (y + a, x + b)
                    if n in px and n not in seen:
                        seen.add(n); todo.append(n)
        if len(group) >= min_size:
            out.update({g: px[g] for g in group})
    return out


def compose(e):
    src = diddy_pixels(e, STATE)
    by, bx = diddy_brim(src)
    tail = tail_pixels(src)
    body = {k: c for k, c in src.items() if k not in tail and not is_head(*k)}
    tor = torso(body)
    out = dict(tor)
    out.update(limbs(body, tor))
    # a little shorter front to back than him, about her neck (her head keeps its place)
    out = shrink(out, 1.0, SCALE_X, 0, NECK_X)
    hd = head_pixels(e)
    dy, dx = by - BRIM[0] + DROP, bx - BRIM[1]
    head = {(y + dy, x + dx): c for (y, x), c in hd.items()}
    out.update(head)
    out = despeckle(out)
    face = {k for k in head if k[1] >= NECK_X}       # only round her neck: across the ponytail it filled her belly
    close_neck(out, face, max(y for y, x in face))
    return out


def sheet(path, scale=4):
    from PIL import Image
    pal = [None, (0, 0, 0), (85, 85, 85), (255, 255, 255)]
    box = (-26, -6, 18, 24)
    w, h = box[2] - box[0], box[3] - box[1]
    im = Image.new("RGB", (w * len(ENTRIES), 2 * h), (185, 196, 154))
    for i, e in enumerate(ENTRIES):
        for j, px in enumerate((diddy_pixels(e, STATE), compose(e))):
            for (y, x), c in px.items():
                X, Y = i * w + x - box[0], j * h + y - box[1]
                if 0 <= X - i * w < w and 0 <= Y - j * h < h:
                    im.putpixel((X, Y), pal[c])
    im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)


if __name__ == "__main__":
    if "--png" in sys.argv:
        sheet(sys.argv[sys.argv.index("--png") + 1])
    if "--no-write" not in sys.argv:
        for e in ENTRIES:
            B.write_art(f"crawl_{e:02x}", compose(e),
                        f"State $18 entry {e:02X}: crawling on all fours (low ceiling).\n"
                        f"Diddy's DKL1 arms and legs, her slim torso, Dixie's DKL2 head {HEAD_SRC[0]:02X}.{HEAD_SRC[1]}.\n"
                        "Written by tools/dixie/compose_crawl.py (rerunning it overwrites edits).")
