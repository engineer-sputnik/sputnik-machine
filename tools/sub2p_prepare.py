#!/usr/bin/env python3
"""Prepare S2-path input data (external code = input prep only)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2p_model import st, FREE, OBST, SRC_REACHED

OUT = Path("artifacts/substrate")


def prepare(a, b, obstacles, t_switch=64, t_stop=140, speed=2700000):
    cells = [st(FREE)] * 64
    for i in obstacles:
        cells[i] = st(OBST)
    cells[a] = st(SRC_REACHED, 0)
    (OUT / "init2p.mem").write_text("\n".join(f"{v:02x}" for v in cells) + "\n")
    (OUT / "tswitch.mem").write_text(f"{t_switch:04x}\n")
    (OUT / "bpos.mem").write_text(f"{b:02x}\n")
    (OUT / "speed.mem").write_text(f"{speed:06x}\n")
    (OUT / "stop.mem").write_text(f"{t_stop:04x}\n")
    (OUT / "speed_sim.mem").write_text("000002\n")
    (OUT / "case2p.json").write_text(json.dumps(
        {"a": a, "b": b, "obstacles": sorted(obstacles),
         "t_switch": t_switch, "t_stop": t_stop}))
    print(f"prepared a={a} b={b} obstacles={len(obstacles)}")


if __name__ == "__main__":
    cfg = json.loads(Path(sys.argv[1]).read_text())
    prepare(cfg["a"], cfg["b"], set(cfg["obstacles"]))
