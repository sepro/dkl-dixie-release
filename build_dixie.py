#!/usr/bin/env python3
"""Build the Dixie Kong hack of Donkey Kong Land from your own two ROMs.

    python3 build_dixie.py DKL1.gb DKL2.gb [-o dkl1_dixie.gb]

Needs Python 3.8+ and nothing else. Nothing from either game ships with this tool: every byte of game
data is read from the ROMs you pass in.

Steps:
  1. check both ROMs against the supported dumps (SHA-1 in data/manifest.json);
  2. apply data/base.bps to Donkey Kong Land: our own code and tables (where Dixie's graphics go, the ROM
     still holds Donkey Kong Land's bytes at this point);
  3. run the generators in tools/dixie on a scratch copy of both ROMs: they cut Dixie's frames out of
     Donkey Kong Land 2 and convert them to Donkey Kong Land's format; the new title screen, game-over
     screen and world-map frames are rebuilt from the original pictures in the ROM plus the per-pixel
     differences in data/*.diff;
  4. write the generated sections over the ROM, fix the header checksums, and check the SHA-1 of the
     result against the build we tested.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
TOOLS = HERE / "tools"
ROM_SIZE = 0x80000

# generators, in order (each one runs as its own process in the scratch folder, from tools/dixie)
STEPS = [
    ("pictures (title, game over, world map)", "make_screens.py"),
    ("Dixie frames: net hop", "compose_net.py"),
    ("Dixie frames: rope swing", "compose_swing.py"),
    ("Dixie frames: popping out of the tornado", "compose_pop.py"),
    ("Dixie frames: freed from the DK barrel", "compose_freed.py"),
    ("Dixie frames: crawl", "compose_crawl.py"),
    ("Dixie frames: checkpoint respawn", "compose_respawn.py"),
    ("Dixie sprites and animation lists (the slow step: a few minutes)", "build_gfx.py"),
    ("DK coin", "build_coin.py"),
]


class BuildError(Exception):
    pass


# ---------------------------------------------------------------- input checks
def read_rom(path, slot, manifest):
    data = Path(path).read_bytes()
    if len(data) == ROM_SIZE + 512:
        data = data[512:]                       # copier header
    if len(data) != ROM_SIZE:
        raise BuildError(f"{path}: {len(data)} bytes, expected {ROM_SIZE} (a 512 KB Game Boy ROM)")
    sha = hashlib.sha1(data).hexdigest()
    want = manifest["inputs"]
    if sha == want[slot]["sha1"]:
        return data
    other = "dkl2" if slot == "dkl1" else "dkl1"
    if sha == want[other]["sha1"]:
        raise BuildError(f"{path} is {want[other]['name']}: the two ROMs are swapped "
                         f"(first {want['dkl1']['name']}, then {want['dkl2']['name']})")
    title = data[0x134:0x144].rstrip(b"\0").decode("ascii", "replace")
    raise BuildError(f"{path}: unsupported ROM (header title {title!r}, SHA-1 {sha}).\n"
                     f"  expected {want[slot]['name']}, SHA-1 {want[slot]['sha1']}\n"
                     "  (a different revision or a bad dump)")


# ---------------------------------------------------------------- BPS
def crc32(b):
    return zlib.crc32(b) & 0xFFFFFFFF


def bps_apply(src, patch):
    if patch[:4] != b"BPS1" or crc32(patch[:-4]) != int.from_bytes(patch[-4:], "little"):
        raise BuildError("data/base.bps is damaged")
    pos = 4

    def num():
        nonlocal pos
        n, shift = 0, 1
        while True:
            x = patch[pos]; pos += 1
            n += (x & 0x7F) * shift
            if x & 0x80:
                return n
            shift <<= 7
            n += shift

    if num() != len(src):
        raise BuildError("data/base.bps: wrong source size")
    out = bytearray(num())
    meta = num()
    pos += meta                                 # metadata (skipped)
    o = srel = trel = 0
    end = len(patch) - 12
    while pos < end:
        d = num(); action, n = d & 3, (d >> 2) + 1
        if action == 0:
            out[o:o + n] = src[o:o + n]; o += n
        elif action == 1:
            out[o:o + n] = patch[pos:pos + n]; pos += n; o += n
        else:
            v = num(); rel = -(v >> 1) if v & 1 else v >> 1
            if action == 2:
                srel += rel
                out[o:o + n] = src[srel:srel + n]; srel += n; o += n
            else:
                trel += rel
                for _ in range(n):
                    out[o] = out[trel]; o += 1; trel += 1
    if crc32(src) != int.from_bytes(patch[-12:-8], "little") or \
            crc32(out) != int.from_bytes(patch[-8:-4], "little"):
        raise BuildError("data/base.bps: checksum mismatch")
    return out


# ---------------------------------------------------------------- generated sections
SECTION = re.compile(r'SECTION\s+"([^"]*)"\s*,\s*(ROM0|ROMX)\s*\[\$([0-9a-fA-F]+)\]\s*(?:,\s*BANK\[\$([0-9a-fA-F]+)\])?\s*$')


def number(tok):
    tok = tok.strip()
    if tok.startswith("$"):
        return int(tok[1:], 16)
    if tok.startswith("%"):
        return int(tok[1:], 2)
    return int(tok, 10)


def load_sections(asm_path):
    """The RGBDS subset the generators write -> [(name, bank, addr, bytes)].

    SECTION "name", ROMX[$addr], BANK[$b] / ROM0[$addr], db, dw, INCBIN, labels, DEF, ASSERT and comments.
    A floating section (no address) is skipped: it belongs to our code and is already in base.bps."""
    out = []
    cur = None
    for raw in Path(asm_path).read_text().splitlines():
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        if line.startswith("SECTION"):
            m = SECTION.match(line)
            if m:
                bank = 0 if m.group(2) == "ROM0" else int(m.group(4), 16)
                cur = [m.group(1), bank, int(m.group(3), 16), bytearray()]
                out.append(cur)
            elif "[$" not in line:
                cur = None                       # floating: skip its contents
            else:
                raise BuildError(f"{asm_path}: unsupported section: {raw}")
            continue
        word = line.split(None, 1)[0]
        if word in ("DEF", "ASSERT") or re.match(r"^[A-Za-z_][\w.]*:+$", line):
            continue
        if cur is None:
            continue
        if word == "db":
            cur[3] += bytes(number(t) & 0xFF for t in line[2:].split(","))
        elif word == "dw":
            for t in line[2:].split(","):
                v = number(t) & 0xFFFF
                cur[3] += bytes([v & 0xFF, v >> 8])
        elif word == "INCBIN":
            name = re.match(r'INCBIN\s+"([^"]+)"$', line).group(1)
            cur[3] += (Path(asm_path).parent.parent / name).read_bytes()
        else:
            raise BuildError(f"{asm_path}: unsupported line: {raw}")
    return [(n, b, a, bytes(d)) for n, b, a, d in out]


def rom_offset(bank, addr):
    return addr if bank == 0 else bank * 0x4000 + addr - 0x4000


def generate(rom1, rom2, log=print, keep=None):
    """Run every generator on scratch copies of the ROMs -> [(name, bank, addr, bytes)]."""
    tmp = Path(keep) if keep else Path(tempfile.mkdtemp(prefix="dixie_build_"))
    try:
        (tmp / "rom").mkdir(parents=True, exist_ok=True)
        (tmp / "rom" / "dkl1.gb").write_bytes(rom1)
        (tmp / "rom" / "dkl2.gb").write_bytes(rom2)
        dixie = tmp / "tools" / "dixie"
        if dixie.exists():
            shutil.rmtree(dixie)
        shutil.copytree(TOOLS / "dixie", dixie)
        for f in ("screens.py", "make_screens.py"):
            shutil.copy(TOOLS / f, dixie / f)
        for f in ("title.diff", "game_over.diff", "map_art.diff"):
            shutil.copy(DATA / f, dixie / f)
        gen = tmp / "src" / "dkl1" / "dixie" / "gen"
        gen.mkdir(parents=True, exist_ok=True)
        (tmp / "build" / "dkl1").mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
        for i, (what, script) in enumerate(STEPS, 1):
            log(f"  [{i}/{len(STEPS)}] {what}")
            r = subprocess.run([sys.executable, str(dixie / script)], cwd=str(tmp), env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            if r.returncode:
                raise BuildError(f"{script} failed:\n{r.stdout}")
        sections = []
        for asm in ("gfx.asm", "coin.asm", "title.asm", "game_over.asm"):
            sections += load_sections(gen / asm)
        return sections
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)


def overlay(rom, sections):
    for name, bank, addr, data in sections:
        o = rom_offset(bank, addr)
        rom[o:o + len(data)] = data


def fix_checksums(rom):
    """rgbfix -v: header checksum $14D, global checksum $14E-$14F (big endian)."""
    c = 0
    for b in rom[0x134:0x14D]:
        c = (c - b - 1) & 0xFF
    rom[0x14D] = c
    g = (sum(rom) - rom[0x14E] - rom[0x14F]) & 0xFFFF
    rom[0x14E], rom[0x14F] = g >> 8, g & 0xFF


# ---------------------------------------------------------------- main
def build(dkl1_path, dkl2_path, log=print, keep=None):
    manifest = json.loads((DATA / "manifest.json").read_text())
    rom1 = read_rom(dkl1_path, "dkl1", manifest)
    rom2 = read_rom(dkl2_path, "dkl2", manifest)
    rom = bps_apply(rom1, (DATA / "base.bps").read_bytes())
    log(f"  base patch applied ({len(manifest['generated'])} generated ranges to fill)")
    sections = generate(rom1, rom2, log, keep)
    got = sorted([bank, addr, len(d)] for _, bank, addr, d in sections)
    if got != sorted(manifest["generated"]):
        raise BuildError("the generators wrote different ranges than the release expects")
    overlay(rom, sections)
    fix_checksums(rom)
    return bytes(rom), manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dkl1", help="Donkey Kong Land ROM (Game Boy, 1995)")
    ap.add_argument("dkl2", help="Donkey Kong Land 2 ROM (Game Boy, 1996)")
    ap.add_argument("-o", "--output", default="dkl1_dixie.gb", help="output ROM (default: %(default)s)")
    ap.add_argument("--keep", metavar="DIR", help="keep the scratch folder in DIR (for debugging)")
    a = ap.parse_args()
    if sys.version_info < (3, 8):
        sys.exit("Python 3.8 or newer is needed")
    t0 = time.time()
    try:
        rom, manifest = build(a.dkl1, a.dkl2, keep=a.keep)
    except BuildError as e:
        sys.exit(f"error: {e}")
    sha = hashlib.sha1(rom).hexdigest()
    if sha != manifest["output_sha1"]:
        sys.exit(f"error: the result has SHA-1 {sha}, expected {manifest['output_sha1']}.\n"
                 "  Nothing was written. Please report this, with your Python version.")
    out = Path(a.output)
    part = out.with_name(out.name + ".part")
    part.write_bytes(rom)
    os.replace(str(part), str(out))
    print(f"OK  {out}  v{manifest['version']}  sha1 {sha}  ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
