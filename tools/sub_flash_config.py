#!/usr/bin/env python3
"""Materialise a stored configuration into the data files the substrate reads.

The stored JSON is the single source of truth for "what is flashed"; the .mem
files are derived. (EXP-0013: never reconstruct a configuration from memory.)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config                      # noqa: E402
from substrate.sub_config import write_config, rule_from_fn, rule_linear_affine  # noqa: E402


def main(path: str) -> int:
    c = json.loads(Path(path).read_text())
    g = c.get("genotype", [0, 0, 0, 0])
    if c["family"] == "xor":
        rule = rule_from_fn(lambda l, s, r: ((g[0] & l) ^ (g[1] & s) ^ (g[2] & r) ^ g[3]))
    elif c["family"] == "affine":
        rule = rule_linear_affine(*g)
    elif c["family"] == "table":
        rule = tuple(c["table"])
    elif c["family"] == "cycles":
        f = {i: 0 for i in range(16)}
        for cyc in c["cycles"]:
            for i, st in enumerate(cyc):
                f[st] = cyc[(i + 1) % len(cyc)]
        rule = rule_from_fn(lambda l, s, r: f[s])
    else:
        raise SystemExit(f"unknown family {c['family']}")
    cfg = Config(rule, tuple(c["init"]), c["speed"], tuple(c["readout"]),
                 c.get("stop_after", 0))
    write_config(cfg, c["name"], sim_speed=2)
    print(f"materialised {path} -> artifacts/substrate/*.mem (sim speed 2)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
