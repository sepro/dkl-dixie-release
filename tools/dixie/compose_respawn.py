#!/usr/bin/env python3
"""Dixie dropping out of the checkpoint whirlwind (state $1F entries 05-0E) -> tools/dixie/art/respawn_*.txt.

Level start after touching a checkpoint ($C464 != 0, 0C:5C33) puts the player in state $1F (03:45CA): list $1F
plays one entry per 3 game frames, then state $29 (falling). Entries 00-04 (empty, then a spinning ring that
flattens into a disc) are shared with DK and kept. In 05-0E Diddy falls out of the disc back first: his tail
hangs out (05-08), then his body, crouched, until he is fully below the disc (0E, feet at y 19).

Dixie's version: the disc of entry 04 (mirrored on odd entries, so it keeps spinning), and Dixie falling out
of it feet first in her falling pose 26.0B (ponytail straight up, trailing into the disc). She is drawn in front
of the disc's lower half and hidden above its centre line; she comes down 4 px per entry, as Diddy does, and in
0E stands where her air frames draw her (x unchanged, feet on y 19), so the handover to state $29 does not jump.
At most 10 objects (20 tiles) per frame: Diddy's entry 0E already uploads 20 tiles in this state.

    .venv/bin/python tools/dixie/compose_respawn.py [--png sheet.png]
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_gfx as B
import compose_net as N
import compose_pop as P

STATE = 0x1F
POSE = (0x26, 0x0B)
ENTRIES = range(0x05, 0x0F)
MAX_OBJS = 10            # Diddy's entry 0E uploads 20 tiles in this state (build_gfx.STATE_MAX_OBJS)
STEP = 4                  # px per entry (Diddy's lowest pixel goes -14, -14, -10, -6 ... 14, 19)


def disc(entry):
    px = N.diddy_pixels(0x04, STATE)
    if entry % 2:
        xs = [x for y, x in px]
        m = min(xs) + max(xs)
        px = {(y, m - x): c for (y, x), c in px.items()}
    return px


def frame(entry):
    d = disc(entry)
    ys = [y for y, x in d]
    clip = (min(ys) + max(ys)) // 2 + 1          # first row below the disc's centre line
    dy = -STEP * (0x0E - entry)
    out = dict(d)
    for (y, x), c in P.dixie(*POSE).items():
        if y + dy >= clip:
            out[(y + dy, x)] = c
    return out


def objects(px):
    return len(B.pack_pixels({(y - B.DY, x): c for (y, x), c in px.items()})[1])


def frames():
    return {e: frame(e) for e in ENTRIES}


if __name__ == "__main__":
    import dkl1anim as D
    fr = frames()
    for e, px in sorted(fr.items()):
        diddy = len(D.entry(N.R1, D.state_list_ptr(N.R1, "diddy", STATE) + 4 * e)["layout"])
        n = objects(px)
        print(f"entry {e:02X}: {n} objects (Diddy {diddy})")
        assert n <= MAX_OBJS, "more objects than the state uploads"
        B.write_art(f"respawn_{e:02x}", px,
                    f"Checkpoint respawn, state $1F entry {e:02X} (tools/dixie/compose_respawn.py;\n"
                    "rerunning it overwrites edits). Whirlwind disc of entry 04 + Dixie's falling pose 26.0B.")
    if "--png" in sys.argv:
        from PIL import Image
        pal = [None, (0, 0, 0), (85, 85, 85), (255, 255, 255)]
        w, h, scale = 44, 56, 5
        im = Image.new("RGB", (w * len(fr), 2 * h), (185, 196, 154))
        for i, e in enumerate(sorted(fr)):
            for j, px in enumerate((N.diddy_pixels(e, STATE), fr[e])):
                for (y, x), c in px.items():
                    X, Y = i * w + x + w // 2, j * h + y + 34
                    if 0 <= Y - j * h < h and 0 <= X - i * w < w:
                        im.putpixel((X, Y), pal[c])
        im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(sys.argv[sys.argv.index("--png") + 1])
