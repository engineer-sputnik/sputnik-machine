#!/usr/bin/env python3
"""Physical S2 check without RX commands: freeze at generation N (data),
read the frozen state, compare with the model and with the BFS ball of radius N."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from substrate.sub2_model import REACHED, step, bfs_distances
from sub2_readback import open_port, read_frame

OUT = Path("artifacts/substrate")


def main():
    rules = [int(l, 16) for l in (OUT / "rules2.mem").read_text().split()]
    init = [int(l, 16) for l in (OUT / "init2.mem").read_text().split()]
    obstacles = {i for i, v in enumerate(init) if v == 2}
    source = init.index(REACHED)
    dist = bfs_distances(obstacles, source)
    allok = True
    for n in (2, 6, 10, 14, 15):
        (OUT / "stop.mem").write_text(f"{n:04x}\n")
        r = subprocess.run(["bash", "-c",
                            "bash tools/sub2_uart_build.sh >/tmp/fz2.log 2>&1 && "
                            "openFPGALoader -b tangnano9k artifacts/substrate/uart2.fs "
                            ">/tmp/fz2f.log 2>&1"], capture_output=True)
        if r.returncode != 0:
            print(f"N={n}: build/flash failed"); allok = False; continue
        import time
        time.sleep(1.0)
        fd = open_port()
        gen, cells = read_frame(fd, timeout=10)
        t0 = __import__("time").time()
        while gen < n and __import__("time").time() - t0 < 15:
            gen, cells = read_frame(fd, timeout=10)
        import os
        os.close(fd)
        model = list(init)
        for _ in range(n):
            model = step(rules, model)
        ball = {i for i, d in dist.items() if d <= n}
        reached = {i for i, v in enumerate(cells) if v == REACHED}
        ok = (gen == n) and cells == model and reached == ball
        allok &= ok
        print(f"N={n:2d}: gen={gen} state_match={cells == model} "
              f"reached==BFS_ball={reached == ball} -> {'PASS' if ok else 'FAIL'}")
    (OUT / "stop.mem").write_text("0000\n")
    print("PASS: S2 physical propagation matches geometry" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
