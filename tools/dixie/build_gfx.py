#!/usr/bin/env python3
"""Convert Dixie's DKL2 frames into DKL1's format and place them over Diddy-only data.

Reads tools/dixie/mapping.py, writes src/dkl1/dixie/gen/gfx.asm (+ .bin tile files) that
src/dkl1/dixie/patch.asm includes. Also writes build/dkl1/dixie_frames.png (contact sheet).

- tiles: DKL2 raw 2bpp, colour indices kept (DKL2 OBP0 $6C c3 = light grey, DKL1 OBP0 $2F c3 = white)
- layout: DKL2 cumulative (dy, dx) -> DKL1 absolute (dy + DY, dx); DY puts her feet where Diddy's are
- space: graphics/metasprites only referenced by Diddy list entries that get replaced; list entries
  are rewritten in place (same list lengths), so no pointer moves.
"""
import os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dkl1anim as D, dkl2anim as A, inventory as I
from mapping import MAP, ALIASES, CODE_REGIONS
import build_map as M
import freed_layout as FL

ROOT = HERE.parents[1]
GEN = ROOT / "src" / "dkl1" / "dixie" / "gen"
BANK5_CODE_SIZE = 48   # bank-5 bytes for the rope draw nudge (ropedraw.asm)
DY = 19          # DKL2 feet are at y~0 of the origin, Diddy's at y~19 of the DKL1 base
MAX_OBJS = 8
# art frames allowed more objects: the checkpoint respawn (state $1F) uploads up to 20 tiles in the original
# (Diddy's entry 0E), so its frames may use 10 objects (tools/dixie/compose_respawn.py)
ART_MAX_OBJS = {"respawn_": 10}


def s8(v):
    return v - 256 if v >= 128 else v


# ---------------------------------------------------------------- pixels <-> frames
def frame_pixels(f):
    """dict (y, x) -> colour index for a DKL2 frame in origin coordinates."""
    px = {}
    t = f["tiles"]
    for j, (dy, dx) in enumerate(A.absolute(f["layout"])):
        for ty in range(16):
            b = (2 * j + ty // 8) * 16 + (ty % 8) * 2
            lo, hi = t[b], t[b + 1]
            for tx in range(8):
                c = ((hi >> (7 - tx)) & 1) << 1 | ((lo >> (7 - tx)) & 1)
                if c:
                    px[(dy + ty, dx + tx)] = c
    return px


def tile_pixels(px):
    """Cut a pixel dict into 8x16 objects -> (tiles bytes, [(dy, dx)] absolute)."""
    if not px:
        return bytes(32), [(-16, 0)]      # one blank object (never upload 0 tiles)
    ys = [y for y, x in px]; xs = [x for y, x in px]
    y0, y1, x0, x1 = min(ys), max(ys), min(xs), max(xs)
    tiles = bytearray(); lay = []
    for cx in range(x0, x1 + 1, 8):
        # vertical runs of 16 inside this column, skipping empty space
        y = y0
        while y <= y1:
            if not any((yy, xx) in px for yy in range(y, y + 16) for xx in range(cx, cx + 8)):
                y += 1
                continue
            obj = bytearray(32)
            for ty in range(16):
                lo = hi = 0
                for tx in range(8):
                    c = px.get((y + ty, cx + tx), 0)
                    lo |= (c & 1) << (7 - tx); hi |= (c >> 1) << (7 - tx)
                obj[2 * ty] = lo; obj[2 * ty + 1] = hi
            tiles += obj; lay.append((y, cx))
            y += 16
    return bytes(tiles), lay


def scaled(px, pct):
    """Scale about the feet centre (y=0, x=0), nearest neighbour."""
    if pct <= 0:
        return {}
    k = pct / 100.0
    out = {}
    ys = [y for y, x in px]; xs = [x for y, x in px]
    for y in range(int(min(ys) * k) - 1, 2):
        for x in range(int(min(xs) * k) - 1, int(max(xs) * k) + 2):
            sy, sx = round(y / k), round(x / k)
            if (sy, sx) in px:
                out[(y, x)] = px[(sy, sx)]
    return out


def placed(f, dy, dx, rot):
    """Pixels of a DKL2 frame, rotated (0 or 90 = clockwise) and moved by (dy, dx) in DKL1 coordinates
    (the -DY undoes the shift dkl1_frame adds)."""
    px = frame_pixels(f)
    if rot == 90:
        px = {(x, -y): c for (y, x), c in px.items()}
    else:
        assert rot == 0, rot
    return {(y + dy - DY, x + dx): c for (y, x), c in px.items()}


def pack_pixels(px, beam=150):
    """Cover a pixel dict with few 8x16 objects (beam search; objects at any x/y, each pixel owned by one object).
    The anchor is the leftmost uncovered pixel; every object position containing it is tried. Used for "art"
    frames, where tile_pixels' column cut needs more than MAX_OBJS objects (other frames keep tile_pixels).
    -> (tiles bytes, [(dy, dx)])"""
    start = (frozenset(px), ())
    states = [start]
    while True:
        done = [s for s in states if not s[0]]
        if done:
            objs = min(done, key=lambda s: len(s[1]))[1]
            break
        nxt = {}
        for left, objs in states:
            py, pxx = min(left, key=lambda k: (k[1], k[0]))
            for y0 in range(py - 15, py + 1):
                for x0 in range(pxx - 7, pxx + 1):
                    rest = frozenset(k for k in left if not (y0 <= k[0] < y0 + 16 and x0 <= k[1] < x0 + 8))
                    if rest not in nxt or len(nxt[rest][1]) > len(objs) + 1:
                        nxt[rest] = (rest, objs + ((y0, x0),))
        states = sorted(nxt.values(), key=lambda s: (len(s[1]), len(s[0])))[:beam]
    tiles = bytearray(); lay = []; taken = set()
    for y0, x0 in objs:
        obj = bytearray(32)
        for ty in range(16):
            lo = hi = 0
            for tx in range(8):
                k = (y0 + ty, x0 + tx)
                c = px.get(k, 0) if k not in taken else 0
                if c: taken.add(k)
                lo |= (c & 1) << (7 - tx); hi |= (c >> 1) << (7 - tx)
            obj[2 * ty] = lo; obj[2 * ty + 1] = hi
        tiles += obj; lay.append((y0, x0))
    return bytes(tiles), lay


ART = HERE / "art"


def read_art(name):
    """Text frame: first line `origin <y> <x>` (DKL1 metasprite coordinates of the grid's top-left pixel),
    then rows of `.` (clear) `#` (colour 1, black) `=` (colour 2, dark grey) `o` (colour 3, white in DKL1)."""
    lines = [l.rstrip("\n") for l in open(ART / f"{name}.txt") if l.strip() and not l.startswith(";")]
    _, y0, x0 = lines[0].split()
    px = {}
    for r, row in enumerate(lines[1:]):
        for c, ch in enumerate(row):
            if ch in "#=o":
                px[(int(y0) + r, int(x0) + c)] = "#=o".index(ch) + 1
    return px


def write_art(name, px, note=""):
    ys = [y for y, x in px]; xs = [x for y, x in px]
    rows = ["".join(".#=o"[px.get((y, x), 0)] for x in range(min(xs), max(xs) + 1)) for y in range(min(ys), max(ys) + 1)]
    ART.mkdir(exist_ok=True)
    head = [f"; {l}" for l in note.splitlines()]
    (ART / f"{name}.txt").write_text("\n".join(head + [f"origin {min(ys)} {min(xs)}"] + rows) + "\n")


def layout_tiles(px, lay):
    """Tiles for a fixed layout of 8x16 objects (each pixel goes to the first object containing it)."""
    tiles = bytearray(); taken = set()
    for y0, x0 in lay:
        obj = bytearray(32)
        for ty in range(16):
            lo = hi = 0
            for tx in range(8):
                k = (y0 + ty, x0 + tx)
                c = px.get(k, 0) if k not in taken else 0
                if c: taken.add(k)
                lo |= (c & 1) << (7 - tx); hi |= (c >> 1) << (7 - tx)
            obj[2 * ty] = lo; obj[2 * ty + 1] = hi
        tiles += obj
    assert taken == set(px), "pixels outside the layout"
    return bytes(tiles)


# DK barrel partner object (bank 6 list 06:6A9E-6AD6, tools/dixie/compose_freed.py): Diddy's tiles and bank-6
# metasprites are only used by these 15 entries, so they are free once the entries point at Dixie's frames
FREED_TILES = [[0x12, 0x72A0, 0x7680], [0x16, 0x4060, 0x4460]]
FREED_META = [[0x4998, 0x49CC], [0x4A00, 0x4A69]]
FREED_MAX_TILES = 12            # the object engine streams a frame into a 12-tile half of a VRAM slot


def dkl1_frame(tiles, lay_abs, max_objs=MAX_OBJS):
    """-> (tile bytes, metasprite bytes) in DKL1 format."""
    n = len(lay_abs)
    assert n <= max_objs, n
    meta = bytearray([4 * n])
    for dy, dx in lay_abs:
        meta += bytes([(dy + DY) & 0xFF, dx & 0xFF])
    return tiles, bytes(meta)


# ---------------------------------------------------------------- free space
def free_space(rom, replaced, kept_entries):
    """Graphics runs and metasprite chunks referenced only by replaced Diddy entries."""
    dk = I.entries("dk")
    used_g = {}; used_m = set()
    for a, e in list(dk.items()) + [(a, I.entries("diddy")[a]) for a in kept_entries]:
        used_g[(e["gbank"], e["src"])] = max(used_g.get((e["gbank"], e["src"]), 0), e["tiles"])
        used_m.add(e["meta"])
    dd = I.entries("diddy")
    blocked = [(b, s, s + 16 * t) for (b, s), t in used_g.items()]
    g = {}; m = set()
    for a in replaced:
        e = dd[a]
        r = (e["gbank"], e["src"], e["src"] + 16 * e["tiles"])
        if not any(b == r[0] and s < r[2] and r[1] < en for b, s, en in blocked):
            g[(r[0], r[1])] = max(g.get((r[0], r[1]), r[1]), r[2])
        if e["meta"] not in used_m:
            m.add(e["meta"])
    runs = []
    for (b, s), en in sorted(g.items()):
        if runs and runs[-1][0] == b and runs[-1][2] >= s:
            runs[-1][2] = max(runs[-1][2], en)
        else:
            runs.append([b, s, en])
    chunks = []
    for a in sorted(m):
        n = D.rd(rom, 5, a) // 4
        en = a + 1 + 2 * n
        if chunks and chunks[-1][1] >= a:
            chunks[-1][1] = max(chunks[-1][1], en)
        else:
            chunks.append([a, en])
    return runs, chunks


class Alloc:
    def __init__(self, regions, align=1):
        self.free = [list(r) for r in regions]   # [key..., start, end]
        self.align = align

    def take(self, size):
        size = -(-size // self.align) * self.align
        best = None
        for r in self.free:
            st = -(-r[-2] // self.align) * self.align
            if r[-1] - st >= size and (best is None or r[-1] - r[-2] < best[-1] - best[-2]):
                best = r
        if best is None:
            raise SystemExit(f"out of space for {size} bytes")
        st = -(-best[-2] // self.align) * self.align
        best[-2] = st + size
        return best[:-2], st

    def take_where(self, size, ok):
        """Like take, limited to regions whose key passes ok(key)."""
        keep = self.free
        self.free = [r for r in keep if ok(r[:-2])]
        try:
            return self.take(size)
        finally:
            self.free = keep + [r for r in self.free if r not in keep]

    def take_in_page(self, size):
        """Like take, but the block never crosses a 256-byte page: DKL1's OAM builder (00:1C7B) steps
        through a metasprite with `inc e`, so a page crossing wraps back to the start of the page."""
        best = None
        for r in self.free:
            st = r[-2]
            if (st & 0xFF) + size > 0x100:
                st = (st | 0xFF) + 1
            if r[-1] - st >= size and (best is None or r[-1] - r[-2] < best[0][-1] - best[0][-2]):
                best = (r, st)
        if best is None:
            raise SystemExit(f"out of space for {size} bytes (in one page)")
        r, st = best
        if st > r[-2]:                       # keep the skipped bytes before the page start free
            self.free.append(r[:-2] + [r[-2], st])
        r[-2] = st + size
        return r[:-2], st


# ---------------------------------------------------------------- main
def main():
    rom1 = D.load(); rom2 = A.load()
    lists = I.lists("diddy")
    plan = {}          # list address -> item
    kept = []
    relocated = {}     # state -> items (list moved to new space)
    freed = []         # entries of moved lists (their graphics/metasprites are free)
    for st, segs in MAP.items():
        p, n = lists[st]
        items = []
        for seg in segs:
            if seg[0] == "anim":
                _, an, frames, count = seg[:4]
                dx = seg[4].get("dx", 0) if len(seg) > 4 else 0      # int, or {frame: dx}
                for i in range(count):
                    fr = frames[min(len(frames) - 1, i * len(frames) // count)]
                    items.append(("f", an, fr, dx.get(fr, 0) if isinstance(dx, dict) else dx))
            elif seg[0] == "scale":
                _, an, fr, pcts = seg
                items += [("s", an, fr, pc) for pc in pcts]
            elif seg[0] == "keep":
                items += [("k",)] * seg[1]
            elif seg[0] == "frames":
                # one entry each: (anim, frame, dy, dx, rot) -> pixels rotated (90 = clockwise), then moved;
                # dy/dx in DKL1 metasprite coordinates (DY not added)
                items += [("p",) + tuple(e) for e in seg[1]]
            elif seg[0] == "art":
                # one entry each: hand-made frame tools/dixie/art/<name>.txt (DKL1 metasprite coordinates)
                items += [("a", name) for name in seg[1]]
        assert len(items) >= n, f"state {st:02x}: {len(items)} items, list has {n}"
        if len(items) > n:
            # longer than Diddy's list: new list in free bank-5 space, table entry repointed
            relocated[st] = items
            for i, it in enumerate(items):
                if i < n:
                    (kept if it[0] == "k" else freed).append(p + 4 * i)
            continue
        for i, it in enumerate(items):
            a = p + 4 * i
            if it[0] == "k":
                kept.append(a)
            else:
                plan[a] = it
    runs, chunks = free_space(rom1, list(plan) + freed, kept)
    for cb, cs, ce in CODE_REGIONS:
        for a in kept:
            e = I.entries("diddy")[a]
            assert not (e["gbank"] == cb and e["src"] < ce and cs < e["src"] + 16 * e["tiles"]), \
                f"kept entry {a:04x} uses code region"
        new = []
        for b, s0, e0 in runs:
            if b != cb or e0 <= cs or s0 >= ce:
                new.append([b, s0, e0]); continue
            if s0 < cs: new.append([b, s0, cs])
            if e0 > ce: new.append([b, ce, e0])
        runs = new
    galloc = Alloc(runs, 32); malloc = Alloc([[c[0], c[1]] for c in chunks])

    # world-map sprite (build_map.py): its asset entry can only address banks 1-$0F and $12, so it goes first
    mapdata = M.build(rom1, rom2)
    (mapbank,), mapsrc = galloc.take_where(len(mapdata["rle"]), lambda k: k[0] <= 0x0F or k[0] == 0x12)

    # bank-5 code (src/dkl1/dixie/ropedraw.asm) comes out of the metasprite pool first
    _, bank5_code = malloc.take(BANK5_CODE_SIZE)
    # space for moved lists comes out of the bank-5 metasprite pool
    newlists = {}
    for st, items in relocated.items():
        _, la = malloc.take(4 * len(items))
        newlists[st] = la
        for i, it in enumerate(items):
            if it[0] == "k":
                plan[("K", st, i)] = it      # copy of Diddy's original entry
            else:
                plan[("R", st, i)] = it
    frames = {}        # item key -> (gbank, src, ntiles, meta addr)
    gsec = []; msec = []
    anims = {}
    for a, it in sorted(plan.items(), key=lambda kv: str(kv[0])):
        if it[0] == "k":
            continue
        key = it
        if key in frames:
            continue
        if it[0] != "a":
            an = it[1]
            if an not in anims:
                anims[an] = A.anim(rom2, an)
            f = anims[an]["frames"][it[2]]
        if it[0] == "a":
            tiles, lay = pack_pixels({(y - DY, x): c for (y, x), c in read_art(it[1]).items()})
        elif it[0] == "f":
            tiles, lay = f["tiles"], [(y, x + it[3]) for y, x in A.absolute(f["layout"])]
        elif it[0] == "p":
            tiles, lay = tile_pixels(placed(f, *it[3:]))
        else:
            tiles, lay = tile_pixels(scaled(frame_pixels(f), it[3]))
        max_objs = next((v for k, v in ART_MAX_OBJS.items() if it[0] == "a" and it[1].startswith(k)), MAX_OBJS)
        tiles, meta = dkl1_frame(tiles, lay, max_objs)
        (gb,), src = galloc.take(len(tiles))
        assert src + len(tiles) <= 0x8000
        _, ma = malloc.take_in_page(len(meta))
        frames[key] = (gb, src, len(tiles) // 16, ma)
        gsec.append((gb, src, tiles)); msec.append((ma, meta))

    # DK barrel partner object (after the player frames, so their placement does not move)
    galloc.free += [list(r) for r in FREED_TILES]
    falloc = Alloc(FREED_META)
    fmeta = {}; msec6 = []
    for name, lay in FL.LAYOUTS.items():
        meta = bytes([4 * len(lay)]) + b"".join(bytes([dy & 0xFF, dx & 0xFF]) for dy, dx in lay)
        _, ma = falloc.take_in_page(len(meta))
        fmeta[name] = ma
        msec6.append((ma, meta))
    fentries = []
    for a, (art, lname) in FL.ENTRIES.items():
        tiles = layout_tiles(read_art(art), FL.LAYOUTS[lname])
        assert len(tiles) // 16 <= FREED_MAX_TILES
        (gb,), src = galloc.take(len(tiles))
        gsec.append((gb, src, tiles))
        fentries.append((a, D.encode_entry(fmeta[lname], gb, src, len(tiles) // 16), art))

    GEN.mkdir(parents=True, exist_ok=True)
    for old in GEN.glob("g_*.bin"):
        old.unlink()
    out = ["; generated by tools/dixie/build_gfx.py - do not edit", "",
           f"DEF BANK5_CODE EQU ${bank5_code:04x}   ; {BANK5_CODE_SIZE} free bytes in bank 5 (ropedraw.asm)", ""]
    for gb, src, tiles in sorted(gsec):
        name = f"g_{gb:02x}_{src:04x}"
        (GEN / f"{name}.bin").write_bytes(tiles)
        out += [f'SECTION "dixie {name}", ROMX[${src:04x}], BANK[${gb:02x}]', f'    INCBIN "gen/{name}.bin"']
    out += M.asm(mapdata, mapbank, mapsrc)
    for ma, meta in sorted(msec):
        out += [f'SECTION "dixie meta {ma:04x}", ROMX[${ma:04x}], BANK[$05]',
                "    db " + ", ".join(f"${b:02x}" for b in meta)]
    for ma, meta in sorted(msec6):
        out += [f'SECTION "dixie freed meta {ma:04x}", ROMX[${ma:04x}], BANK[$06]',
                "    db " + ", ".join(f"${b:02x}" for b in meta)]
    out.append(f'SECTION "dixie freed list", ROMX[${fentries[0][0]:04x}], BANK[$06]')
    for i, (a, e, art) in enumerate(fentries):
        assert a == fentries[0][0] + 4 * i
        out.append("    db " + ", ".join(f"${b:02x}" for b in e) + f"  ; {art}")
    # list entries, grouped into contiguous runs
    for st, la in newlists.items():
        out.append(f'SECTION "dixie moved list {st:02x}", ROMX[${la:04x}], BANK[$05]')
        p0, n0 = lists[st]
        for i in range(len(relocated[st])):
            if ("K", st, i) in plan:
                raw = bytes(D.rd(rom1, 5, p0 + 4 * i + k) for k in range(4))
                out.append("    db " + ", ".join(f"${b:02x}" for b in raw) + "  ; Diddy's entry kept")
                continue
            gb, src, nt, ma = frames[plan[("R", st, i)]]
            out.append("    db " + ", ".join(f"${b:02x}" for b in D.encode_entry(ma, gb, src, nt)) + f"  ; {plan[('R', st, i)]}")
        for s2 in [st] + [k for k, v in ALIASES.items() if v == st]:
            ta = D.TABLES["diddy"] + 2 * s2
            out.append(f'SECTION "dixie table {s2:02x}", ROMX[${ta:04x}], BANK[$05]')
            out.append(f"    dw ${la:04x}")
    addrs = sorted(a for a in plan if not isinstance(a, tuple))
    i = 0
    while i < len(addrs):
        j = i
        while j + 1 < len(addrs) and addrs[j + 1] == addrs[j] + 4:
            j += 1
        out.append(f'SECTION "dixie list {addrs[i]:04x}", ROMX[${addrs[i]:04x}], BANK[$05]')
        for a in addrs[i:j + 1]:
            gb, src, nt, ma = frames[plan[a]]
            e = D.encode_entry(ma, gb, src, nt)
            out.append("    db " + ", ".join(f"${b:02x}" for b in e) + f"  ; {plan[a]}")
        i = j + 1
    (GEN / "gfx.asm").write_text("\n".join(out) + "\n")
    used_g = sum(len(t) for _, _, t in gsec); free_g = sum(r[2] - r[1] for r in runs)
    used_m = sum(len(m) for _, m in msec); free_m = sum(c[1] - c[0] for c in chunks)
    print(f"frames {len(frames)}, gfx {used_g}/{free_g} bytes, metasprites {used_m}/{free_m} bytes, "
          f"list entries {len(plan)} replaced, {len(kept)} kept")


if __name__ == "__main__":
    main()
