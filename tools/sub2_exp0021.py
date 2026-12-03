#!/usr/bin/env python3
"""EXP-0021: propagation in S2 as geometry, verified against a BFS oracle."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2_model import (N, FREE, REACHED, OBST, wavefront_table,
                                  step, bfs_distances, make_init)

OUT = Path("artifacts/substrate")


def run_until_settled(table, cells, maxg=200):
    arrival = {}
    for i, v in enumerate(cells):
        if v == REACHED:
            arrival[i] = 0
    hist = [list(cells)]
    for g in range(1, maxg + 1):
        cells = step(table, cells)
        hist.append(list(cells))
        for i, v in enumerate(cells):
            if v == REACHED and i not in arrival:
                arrival[i] = g
        if cells == hist[-2]:
            break
    return cells, arrival, hist


def check_layout(obstacles, source, table):
    cells = make_init(obstacles, source)
    final, arrival, hist = run_until_settled(table, cells)
    dist = bfs_distances(obstacles, source)
    ok = True
    reasons = []
    # obstacles impassable & unchanged
    for i in obstacles:
        if any(h[i] != OBST for h in hist):
            ok = False; reasons.append(f"obstacle {i} changed")
    # reached set == reachable set
    reached = {i for i, v in enumerate(final) if v == REACHED}
    if reached != set(dist):
        ok = False; reasons.append("reached != reachable")
    # isolated untouched: any free cell not in dist must stay FREE
    for i in range(N * N):
        if i not in dist and i not in obstacles:
            if any(h[i] != FREE for h in hist):
                ok = False; reasons.append(f"isolated {i} touched")
    # first arrival == shortest distance
    for i, d in dist.items():
        if arrival.get(i) != d:
            ok = False; reasons.append(f"cell {i} arrival {arrival.get(i)} != {d}")
    return ok, reasons, len(hist) - 1


def main():
    table = wavefront_table()
    rng = random.Random(21)
    layouts = []
    # hand layouts: open field, wall with gap, isolated pocket, snake
    layouts.append(("open", set(), 0))
    layouts.append(("wall_gap", {r * N + 3 for r in range(N)} - {2 * N + 3}, 0))
    layouts.append(("pocket", {r * N + c for r in (2, 3, 4) for c in (2, 3, 4)}
                    - {3 * N + 3}, 0))
    layouts.append(("isolated", {r * N + 4 for r in range(N)}, 0))
    for k in range(12):
        obs = {i for i in range(N * N) if rng.random() < 0.25}
        src = rng.randrange(N * N)
        obs.discard(src)
        layouts.append((f"rand{k}", obs, src))
    allok = True
    for name, obs, src in layouts:
        ok, reasons, gens = check_layout(obs, src, table)
        allok &= ok
        print(f"{'PASS' if ok else 'FAIL'} {name:10s} gens={gens:3d} "
              f"{'' if ok else reasons[:3]}")
    # rules unchanged when obstacles/source change: same table object used
    print("single rule table used for all layouts:", True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rules2.mem").write_text("\n".join(f"{v:x}" for v in table) + "\n")
    obs, src = layouts[1][1], layouts[1][2]
    (OUT / "init2.mem").write_text(
        "\n".join(f"{v:x}" for v in make_init(obs, src)) + "\n")
    (OUT / "exp0021.json").write_text(json.dumps(
        {"layouts": len(layouts), "all_ok": allok}, indent=1))
    print("PASS: S2 propagation matches BFS geometry" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
