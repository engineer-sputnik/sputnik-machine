#!/usr/bin/env python3
"""Same S3 executor, a different computation: reachability wave.
Only P and T data change; HDL untouched."""
import json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from substrate.sub3_model import N, tables, step, bfs, make_init
from sub3_freeze_check import freeze_and_read
OUT = Path("artifacts/substrate")


def reach_tables():
    P = [[0]*4 for _ in range(16)]
    for d in range(4):
        P[0][d] = 0x000C          # perceive source(2) or reached(3)
    T = [[s]*16 for s in range(16)]
    T[0] = [0 if m == 0 else 3 for m in range(16)]
    return P, T


def main():
    P, T = reach_tables()
    case = json.loads((OUT/"case3_wall.json").read_text())
    obs = set(case["obstacles"])
    dist = bfs(obs, case["a"])
    cells = make_init(case["a"], case["b"], obs)
    cells[case["b"]] = 0      # reachability has no special target
    for _ in range(150):
        cells = step(P, T, cells)
    reached = {i for i, v in enumerate(cells) if v in (2, 3)}
    ok_model = reached == set(dist)
    print("model reachability == BFS reachable:", ok_model)
    # write alternative data and run on the SAME executor
    (OUT/"p3.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row)+"\n")
    (OUT/"t3.mem").write_text("\n".join(f"{v:x}" for row in T for v in row)+"\n")
    init = make_init(case["a"], case["b"], obs)
    init[case["b"]] = 0
    (OUT/"init3.mem").write_text("\n".join(f"{v:x}" for v in init)+"\n")
    g, hw = freeze_and_read(140)
    ok_phys = hw is not None and {i for i, v in enumerate(hw) if v in (2, 3)} == set(dist)
    print("physical reachability == BFS reachable:", ok_phys, "gen", g)
    # restore the reviewed path configuration
    subprocess.run(["python3","tools/sub3_exp0023.py"], check=True, capture_output=True)
    subprocess.run(["python3","tools/sub3_prepare.py",str(OUT/"case3_wall.json")],
                   check=True, capture_output=True)
    freeze_and_read(140)
    print("PASS: one executor, two different computations by data alone"
          if (ok_model and ok_phys) else "FAIL")
    return 0 if (ok_model and ok_phys) else 1


if __name__ == "__main__":
    sys.exit(main())
