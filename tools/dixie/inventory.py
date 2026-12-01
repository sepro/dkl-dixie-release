#!/usr/bin/env python3
"""Space DKL1 can give to Dixie: Diddy-only graphics, metasprites and list space (bank 5)."""
import sys, json
sys.path.insert(0, __import__("os").path.dirname(__file__))
import dkl1anim as D
rom = D.load()

def lists(kong):
    """state -> (ptr, n entries) using the next pointer of the same table as the end."""
    ptrs = {s: D.state_list_ptr(rom, kong, s) for s in range(0x15, 0x2A)}
    allp = sorted(set(D.state_list_ptr(rom, k, s) for k in D.TABLES for s in range(0x15, 0x2A)))
    out = {}
    for s, p in ptrs.items():
        nxt = min([q for q in allp if q > p] + [0x6DAE + 4 * 64])
        out[s] = (p, (nxt - p) // 4)
    return out

def entries(kong):
    seen = {}
    for s, (p, n) in lists(kong).items():
        for i in range(n):
            seen[p + 4 * i] = D.decode_entry(*(D.rd(rom, 5, p + 4 * i + k) for k in range(4)))
    return seen

if __name__ == "__main__":
    dk, dd = entries("dk"), entries("diddy")
    dk_gfx = {(e["gbank"], e["src"]) for e in dk.values()}
    dk_meta = {e["meta"] for e in dk.values()}
    only_entries = sorted(a for a in dd if a not in dk)
    gfx = {}
    for a in only_entries:
        e = dd[a]
        if (e["gbank"], e["src"]) not in dk_gfx:
            gfx[(e["gbank"], e["src"])] = max(gfx.get((e["gbank"], e["src"]), 0), e["tiles"])
    metas = sorted({dd[a]["meta"] for a in only_entries} - dk_meta)
    meta_bytes = sum(1 + 2 * (D.rd(rom, 5, m) // 4) for m in metas)
    # merge gfx into contiguous runs per bank
    runs = []
    for (b, s), t in sorted(gfx.items()):
        e = s + t * 16
        if runs and runs[-1][0] == b and runs[-1][2] >= s:
            runs[-1][2] = max(runs[-1][2], e)
        else:
            runs.append([b, s, e])
    tot = sum(e - s for b, s, e in runs)
    print("Diddy-only list entries: %d (%04x-%04x)" % (len(only_entries), only_entries[0], only_entries[-1]))
    print("Diddy-only metasprites: %d, %d bytes, %04x-%04x" % (len(metas), meta_bytes, metas[0], metas[-1]))
    print("Diddy-only gfx: %d frames, %d bytes in %d runs" % (len(gfx), tot, len(runs)))
    big = sorted(runs, key=lambda r: r[1] - r[2])[:12]
    for b, s, e in big:
        print("  %02x:%04x-%04x %5d" % (b, s, e, e - s))
    json.dump(dict(runs=runs, metas=metas, entries=only_entries), open("build/dkl1/diddy_free.json", "w"))
