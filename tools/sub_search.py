#!/usr/bin/env python3
"""Target-directed search: state the *observation* you want, let the search
find a configuration. No algorithm for the behaviour is written here."""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config, run, period, distinct  # noqa: E402
from substrate.sub_config import (write_config, rule_linear_affine,  # noqa: E402
                                  rule_from_fn, seeded_init, OUT)

SPREAD = (0, 11, 21, 32, 42, 53)


def rule_xor(a, b, c, d):
    return rule_from_fn(lambda l, s, r: ((a & l) ^ (b & s) ^ (c & r) ^ d))


def score(seq):
    """What I want to see: many different LED pictures, many transitions."""
    changes = sum(1 for i in range(1, len(seq)) if seq[i] != seq[i - 1])
    return (distinct(seq), changes)


def evaluate(cfg, gens=96):
    seq = run(cfg, gens)
    p = period(seq)
    if p < 6:                      # too static to be interesting
        return None
    return score(seq), p, seq


def main(trials=4000, seed=7):
    rng = random.Random(seed)
    best = None
    hits = 0
    for t in range(trials):
        fam = rng.randrange(2)
        g = [rng.randrange(16) for _ in range(4)]
        rule = rule_linear_affine(*g) if fam == 0 else rule_xor(*g)
        cfg = Config(rule, seeded_init(rng.randrange(64), rng.randrange(1, 16)),
                     4_500_000, SPREAD)
        r = evaluate(cfg)
        if r is None:
            continue
        hits += 1
        sc, p, seq = r
        if best is None or sc > best[0]:
            best = (sc, p, g, fam, cfg, seq)
    OUT.mkdir(parents=True, exist_ok=True)
    if best is None:
        print("no configuration met the requirement")
        return 1
    sc, p, g, fam, cfg, seq = best
    name = "xor" if fam else "affine"
    print(f"{hits}/{trials} configurations met the requirement")
    print(f"best: family={name} genotype={g} period={p} "
          f"distinct={sc[0]} transitions={sc[1]}")
    for i, v in enumerate(seq[1:17], 1):
        print(f"  gen {i:2d}: " + "".join('#' if (v >> k) & 1 else '.'
                                         for k in range(5, -1, -1)))
    write_config(cfg, f"search_{name}_{''.join(format(x, 'x') for x in g)}",
                 sim_speed=2)
    (OUT / "search_best.json").write_text(json.dumps(
        {"family": name, "genotype": g, "period": p,
         "distinct": sc[0], "transitions": sc[1], "trials": trials,
         "hits": hits}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
