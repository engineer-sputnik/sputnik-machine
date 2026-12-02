#!/usr/bin/env python3
"""EXP-0013: can behaviour be produced by generating data?

Two sources of configuration, kept strictly apart:
  A. produced directly by the model (I reason about a rule and write it down),
  B. found by automated search over a compact genotype.

For every configuration the model's LED sequence is compared with the HDL
executor's sequence, so "behaviour" is measured, not assumed.
"""
import json
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from substrate.sub_model import (Config, run, period, distinct,  # noqa: E402
                                 rule_from_fn, step)
from substrate.sub_config import (write_config, rule_linear_affine,  # noqa: E402
                                  seeded_init, ramp_init, OUT)

GENS = 64
SPREAD = (0, 11, 21, 32, 42, 53)     # readout cells around the ring


def hdl_sequence(gens=GENS):
    """Run the HDL substrate and return its LED sequence."""
    out = subprocess.run(
        ["bash", "-c",
         "iverilog -g2005 -Ihardware/substrate -o /tmp/tb_sub_gen "
         "hardware/substrate/sub_core.v hardware/substrate/sim/tb_sub.v "
         f"-Ptb_sub.GENS={gens} && /tmp/tb_sub_gen 2>/dev/null"],
        capture_output=True, text=True, check=True)
    for line in out.stdout.splitlines():
        if line.startswith("LEDS"):
            return [int(v) for v in line.split()[1:]]
    raise RuntimeError("no LEDS line from HDL")


# ---------------------------------------------------------------- A: direct
def direct_configs():
    return {
        # all cells keep their state -> steady display
        "steady": Config(rule_from_fn(lambda l, s, r: s),
                         tuple([1] * 64), 4_000_000, SPREAD),
        # every cell flips its lowest bit -> everything blinks together
        "blink": Config(rule_from_fn(lambda l, s, r: s ^ 1),
                        tuple([0] * 64), 4_000_000, SPREAD),
        # one seed travels around the ring -> a moving point of light
        "traveller": Config(rule_from_fn(lambda l, s, r: r),
                            seeded_init(0, 1), 4_000_000,
                            (0, 1, 2, 3, 4, 5)),
        # each cell counts; the observed LSBs form a period-2 wave
        "counter": Config(rule_from_fn(lambda l, s, r: (s + 1) & 0xF),
                          ramp_init(1), 4_000_000, SPREAD),
    }


# ---------------------------------------------------------------- B: search
def search(trials=400, gens=96, seed=1):
    """Random affine genotypes; keep ones whose LED behaviour is non-trivial."""
    rng = random.Random(seed)
    hits = []
    for t in range(trials):
        a, b, c, d = (rng.randrange(16) for _ in range(4))
        cfg = Config(rule_linear_affine(a, b, c, d), seeded_init(0, 1),
                     4_000_000, SPREAD)
        seq = run(cfg, gens)
        p = period(seq)
        if 4 <= p <= 48 and distinct(seq) >= 3:
            hits.append({"genotype": [a, b, c, d], "period": p,
                         "distinct": distinct(seq), "trial": t, "cfg": cfg})
    return hits


def main():
    report = {"direct": [], "search": [], "gens": GENS}
    print("== A: configurations produced directly by the model ==")
    for name, cfg in direct_configs().items():
        write_config(cfg, name, sim_speed=2)
        model = [cfg.leds(step(cfg, list(cfg.init)))] if False else None
        seq_full = run(cfg, GENS)
        model_seq = seq_full[1:]          # after each generation
        hw_seq = hdl_sequence()
        same = model_seq == hw_seq
        report["direct"].append({
            "name": name, "period": period(seq_full),
            "distinct": distinct(seq_full), "model_eq_hdl": same,
            "first8": model_seq[:8],
        })
        print(f"{name:10s} period={period(seq_full):3d} distinct={distinct(seq_full):2d} "
              f"model==hdl={same}  {[format(v, '06b') for v in model_seq[:6]]}")

    print("\n== B: configurations found by automated search ==")
    hits = search()
    print(f"search: {len(hits)} useful configurations out of 400 random genotypes")
    for h in hits[:5]:
        cfg = h["cfg"]
        write_config(cfg, f"search_{h['trial']}", sim_speed=2)
        seq_full = run(cfg, GENS)
        hw_seq = hdl_sequence()
        same = seq_full[1:] == hw_seq
        h["model_eq_hdl"] = same
        h["first8"] = seq_full[1:9]
        print(f"  trial {h['trial']:3d} {h['genotype']} period={h['period']:2d} "
              f"distinct={h['distinct']:2d} model==hdl={same}")
        report["search"].append({k: v for k, v in h.items() if k != "cfg"})
        if not same:
            break

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "exp0013.json").write_text(json.dumps(report, indent=1))
    ok = all(d["model_eq_hdl"] for d in report["direct"]) and \
         all(s["model_eq_hdl"] for s in report["search"])
    print("\nPASS: model and HDL agree on every configuration" if ok else "\nFAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
