#!/usr/bin/env python3
"""Rebuild the hack's own pictures from the originals in the ROMs plus the shipped per-pixel differences.

Runs from the scratch copy of tools/dixie (build_dixie.py sets it up). Each .diff is zlib-compressed,
one byte per pixel: new colour index XOR original colour index, row by row.
  title.diff      160x144, against Donkey Kong Land's title screen        -> gen/title.asm
  game_over.diff  128x128, against Donkey Kong Land's game-over picture   -> gen/game_over.asm
  map_art.diff    three 16x16 world-map frames (stand, climbA, climbB), each against Dixie's first
                  world-map walk frame in Donkey Kong Land 2               -> map_art.txt (read by build_gfx.py)
"""
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import screens
import build_title, build_game_over, build_map

ROOT = HERE.parents[1]
MAP_FRAMES = ["stand", "climbA", "climbB"]


def apply_diff(pic, name):
    d = zlib.decompress((HERE / name).read_bytes())
    w = len(pic[0])
    assert len(d) == w * len(pic), name
    return [[c ^ d[y * w + x] for x, c in enumerate(row)] for y, row in enumerate(pic)]


def map_reference(rom2):
    walk = build_map.tree_decode(rom2, 0x1F, 0x642A)
    return build_map.tiles_to_px(walk, 0)


def main():
    rom1 = (ROOT / "rom" / "dkl1.gb").read_bytes()
    rom2 = (ROOT / "rom" / "dkl2.gb").read_bytes()
    build_title.GEN.mkdir(parents=True, exist_ok=True)

    pic = apply_diff(screens.title(rom1), "title.diff")
    (build_title.GEN / "title.asm").write_text("\n".join(build_title.asm(build_title.build(rom1, pic=pic))) + "\n")

    pic = apply_diff(screens.game_over(rom1), "game_over.diff")
    d = build_game_over.build(rom1, pic=pic)
    (build_game_over.GEN / "game_over.asm").write_text("\n".join(build_game_over.asm(d)) + "\n")

    ref = map_reference(rom2)
    frames = apply_diff(ref * len(MAP_FRAMES), "map_art.diff")
    lines = ["# Dixie's world-map frames (rebuilt by make_screens.py)"]
    for i, name in enumerate(MAP_FRAMES):
        lines.append(name)
        lines += ["".join(".#=-"[c] for c in row) for row in frames[16 * i:16 * i + 16]]
    build_map.ART.write_text("\n".join(lines) + "\n")
    assert list(build_map.load_art()) == MAP_FRAMES


if __name__ == "__main__":
    main()
