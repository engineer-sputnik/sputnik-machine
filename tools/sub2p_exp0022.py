#!/usr/bin/env python3
"""EXP-0022: stable shortest-path structure left inside S2 by local rules."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2p_model import (N, PATH, SRC_PATH, REACHED, OBST, mark,
                                   parent, build_table, run, bfs, st)

OUT = Path("artifacts/substrate")


def path_cells(cells):
    return {i for i, v in enumerate(cells) if mark(v) in (PATH, SRC_PATH)}


def check(a, b, obstacles, table):
    dist = bfs(obstacles, a)
    cells, hist = run(table, a, b, obstacles)
    pc = path_cells(cells)
    reasons = []
    if b not in dist:
        if pc:
            reasons.append("false structure without path")
        return (not reasons), reasons, 0
    # path must be a simple adjacent chain from b to a of length dist[b]
    if not pc:
        return False, ["no structure although path exists"], dist[b]
    if a not in pc or b not in pc:
        reasons.append("endpoints missing")
    # walk from b following the stored parent pointers (the structure's own
    # provenance), not arbitrary adjacency: a chain may touch itself.
    cur = b
    chain = {b}
    steps = 0
    while cur != a:
        pdir = parent(cells[cur])
        r, c = divmod(cur, N)
        nxt = [(r - 1) * N + c if r > 0 else -1,
               (r + 1) * N + c if r < N - 1 else -1,
               r * N + c - 1 if c > 0 else -1,
               r * N + c + 1 if c < N - 1 else -1][pdir]
        if nxt not in pc:
            reasons.append(f"parent of {cur} not in structure")
            break
        cur = nxt
        chain.add(cur)
        steps += 1
        if steps > 64:
            reasons.append("loop")
            break
    if steps != dist[b]:
        reasons.append(f"length {steps} != shortest {dist[b]}")
    if pc != chain:
        reasons.append(f"extra cells {sorted(pc - chain)}")
    # stability: last 20 generations identical
    if any(h != hist[-1] for h in hist[-20:]):
        reasons.append("not stable")
    return (not reasons), reasons, dist[b]


def main():
    table = build_table()
    rng = random.Random(22)
    cases = [("open", set(), 0, 63),
             ("wall_gap", {r * N + 3 for r in range(N)} - {2 * N + 3}, 0, 63),
             ("no_path", {r * N + 4 for r in range(N)}, 0, 63)]
    for k in range(24):
        obs = {i for i in range(N * N) if rng.random() < 0.25}
        a, b = rng.sample(range(N * N), 2)
        obs.discard(a)
        obs.discard(b)
        cases.append((f"rand{k}", obs, a, b))
    allok = True
    for name, obs, a, b in cases:
        ok, reasons, d = check(a, b, obs, table)
        allok &= ok
        print(f"{'PASS' if ok else 'FAIL'} {name:9s} dist={d:2d} "
              f"{'' if ok else reasons[:2]}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rules2p.mem").write_text("\n".join(f"{v:x}" for v in table) + "\n")
    print("PASS: stable shortest-path structures emerge locally"
          if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
