#!/usr/bin/env python3
"""EXP-0023: reproduce reviewer's P/T path configuration; verify geometry."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import N, tables, step, bfs, make_init, path_dir

OUT = Path("artifacts/substrate")


def run_settled(P, T, cells, maxg=200):
    hist = [list(cells)]
    for g in range(1, maxg + 1):
        cells = step(P, T, cells)
        hist.append(list(cells))
        if cells == hist[-2]:
            for _ in range(10):
                cells = step(P, T, cells)
                hist.append(list(cells))
            break
    return cells, hist


def check(a, b, obstacles, P, T):
    dist = bfs(obstacles, a)
    cells, hist = run_settled(P, T, make_init(a, b, obstacles))
    pc = {i for i, v in enumerate(cells) if v >= 0xC or v == 3}
    reasons = []
    if b not in dist:
        if pc:
            reasons.append("false structure")
        return (not reasons), reasons, 0
    if a not in pc or b not in pc:
        reasons.append("endpoints missing")
    cur, chain, steps = b, {b}, 0
    while cur != a:
        d = path_dir(cells[cur])
        r, c = divmod(cur, N)
        cur = [(r - 1) * N + c if r > 0 else -1,
               (r + 1) * N + c if r < N - 1 else -1,
               r * N + c - 1 if c > 0 else -1,
               r * N + c + 1 if c < N - 1 else -1][d]
        if cur not in pc:
            reasons.append("parent outside")
            break
        chain.add(cur)
        steps += 1
        if steps > 64:
            reasons.append("loop")
            break
    if steps != dist[b]:
        reasons.append(f"len {steps} != {dist[b]}")
    if pc != chain:
        reasons.append("extra cells")
    if any(h != hist[-1] for h in hist[-10:]):
        reasons.append("unstable")
    return (not reasons), reasons, dist[b]


def main():
    P, T = tables()
    rng = random.Random(23)
    cases = [("open", set(), 0, 63),
             ("wall_gap", {r * N + 3 for r in range(N)} - {2 * N + 3}, 0, 63),
             ("no_path", {r * N + 4 for r in range(N)}, 0, 63)]
    for k in range(60):
        obs = {i for i in range(64) if rng.random() < 0.25}
        a, b = rng.sample(range(64), 2)
        obs.discard(a)
        obs.discard(b)
        cases.append((f"rand{k}", obs, a, b))
    allok = True
    for name, obs, a, b in cases:
        ok, reasons, d = check(a, b, obs, P, T)
        allok &= ok
        if not ok:
            print(f"FAIL {name} {reasons[:2]}")
    print(f"{len(cases)} layouts checked")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "p3.mem").write_text(
        "\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t3.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    print("PASS: reviewer P/T configuration reproduces shortest paths"
          if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
