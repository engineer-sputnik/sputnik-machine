#!/usr/bin/env python3
"""EXP-0014: targeted generation and composition of behaviour on S1.

Targets (reviewer's formulation):
  A: LED1 on for one generation every 3 generations, others off.
  B: LED2 on for one generation every 5 generations, others off.
  C: A and B running independently at once, both starting with a pulse at
     generation 0.

Method: construction (one tiny helper), then a blind search for comparison.
"""
import json
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import (Config, run, period, distinct,  # noqa: E402
                                 rule_from_fn)
from substrate.sub_config import (write_config, rule_linear_affine,  # noqa: E402
                                  seeded_init)
from substrate import sub_config                                  # noqa: E402

OUT = Path("artifacts/substrate")
RO = (0, 1, 2, 3, 4)          # LED1..LED5 observe cells 0..4


# --- the only construction helper: a table made of disjoint cycles -----------
def rule_from_cycles(cycles):
    """next = f(self): every listed set of states becomes a cycle, 0 is a sink.

    One uniform table, so different cells can follow different cycles because
    they start in different states. Neighbours are ignored on purpose.
    """
    f = {i: 0 for i in range(16)}
    for cyc in cycles:
        for i, st in enumerate(cyc):
            f[st] = cyc[(i + 1) % len(cyc)]
    return rule_from_fn(lambda l, s, r: f[s])


CY3 = [1, 2, 4]               # LSB pattern over the cycle: 1,0,0
CY5 = [3, 6, 8, 10, 12]       # LSB pattern over the cycle: 1,0,0,0,0


def cfg_A():
    return Config(rule_from_cycles([CY3]), seeded_init(0, 1), 13_500_000, RO)


def cfg_B():
    # B pulses LED2 every 5: charge in cell 1 so LED2 is the observed one
    cells = [0] * 64
    cells[1] = 3
    return Config(rule_from_cycles([CY5]), tuple(cells), 13_500_000, RO)


def cfg_C():
    cells = [0] * 64
    cells[0] = 1              # 3-cycle in cell 0 -> LED1
    cells[1] = 3              # 5-cycle in cell 1 -> LED2
    return Config(rule_from_cycles([CY3, CY5]), tuple(cells), 13_500_000, RO)


def leds(seq, n):
    return ["".join('#' if (v >> k) & 1 else '.' for k in range(5))
            for v in seq[:n]]


def hdl(gens):
    out = subprocess.run(["bash", "-c",
        f"iverilog -g2005 -Ihardware/substrate -o /tmp/tb14 "
        f"hardware/substrate/sub_core.v hardware/substrate/sim/tb_sub.v "
        f"-Ptb_sub.GENS={gens} && /tmp/tb14 2>/dev/null"],
        capture_output=True, text=True)
    line = [l for l in out.stdout.splitlines() if l.startswith("LEDS")][0]
    return [int(v) for v in line.split()[1:]]


def check(name, cfg, gens=64):
    write_config(cfg, name, sim_speed=2)
    model = run(cfg, gens)[1:]
    got = hdl(gens)
    ok = model == got
    seq = run(cfg, gens + 1)
    print(f"{'PASS' if ok else 'FAIL'} {name}: model==hdl {ok} "
          f"period={period(seq)} distinct={distinct(seq)}")
    return ok


def reproduce_reviewer_claim():
    """[7,11,5,13]+init 3 must equal [1,1,1,1]+init 1 on the LSB sequence."""
    def seq_for(g, init_val, gens=256):
        rule = rule_from_fn(lambda l, s, r: ((g[0] & l) ^ (g[1] & s)
                                             ^ (g[2] & r) ^ g[3]))
        cfg = Config(rule, seeded_init(0, init_val), 4_500_000, (0, 11, 21, 32, 42))
        return run(cfg, gens)
    a = seq_for([7, 11, 5, 13], 3)
    b = seq_for([1, 1, 1, 1], 1)
    same = a == b
    print(f"reviewer claim reproduced on 256 generations: {same}")
    return same


def blind_search_for_C(trials=20000, gens=15):
    """Could the search alone have found C, without the experience from A/B?"""
    target = run(cfg_C(), gens)
    rng = random.Random(11)
    best, hits = 0, 0
    for _ in range(trials):
        fam = rng.randrange(2)
        g = [rng.randrange(16) for _ in range(4)]
        rule = (rule_linear_affine(*g) if fam == 0 else
                rule_from_fn(lambda l, s, r: ((g[0] & l) ^ (g[1] & s)
                                              ^ (g[2] & r) ^ g[3])))
        for init_val in (1, 3, 5, 7):
            cfg = Config(rule, seeded_init(rng.randrange(64), init_val),
                         4_500_000, RO)
            seq = run(cfg, gens)
            if seq == target:
                hits += 1
                return {"trials": trials, "found": True, "genotype": g,
                        "family": "affine" if fam == 0 else "xor"}
            # how many of the 15 pictures match (a crude closeness measure)
            m = sum(1 for x, y in zip(seq, target) if x == y)
            best = max(best, m)
    return {"trials": trials, "found": False, "best_pictures_of_16": best}


def main():
    report = {}
    report["reviewer_claim_reproduced"] = reproduce_reviewer_claim()
    okA = check("target_A", cfg_A())
    okB = check("target_B", cfg_B())
    okC = check("target_C", cfg_C())
    report["model_eq_hdl"] = {"A": okA, "B": okB, "C": okC}

    print("\nA pattern (LED1 every 3 generations):")
    for i, s in enumerate(leds(run(cfg_A(), 17), 12)):
        print(f"  gen {i:2d}: {s}")
    print("\nB pattern (LED2 every 5 generations):")
    for i, s in enumerate(leds(run(cfg_B(), 17), 12)):
        print(f"  gen {i:2d}: {s}")
    print("\nC pattern (A and B composed in one configuration):")
    for i, s in enumerate(leds(run(cfg_C(), 17), 16)):
        print(f"  gen {i:2d}: {s}")

    print("\nblind search for C (no experience from A/B):")
    res = blind_search_for_C()
    report["blind_search_C"] = res
    print(f"  {res}")

    (OUT / "exp0014.json").write_text(json.dumps(report, indent=1))
    return 0 if all(report["model_eq_hdl"].values()) and \
        report["reviewer_claim_reproduced"] else 1


if __name__ == "__main__":
    sys.exit(main())
