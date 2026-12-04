#!/usr/bin/env python3
"""EXP-0036: investigating an unknown organisation. 3 controllable binary inputs, 1 output.
Hypotheses = small set of combinational structures. Facts = (input vector, observed output).
H conditioned by AND of matching predictions (constants for controlled inputs); usefulness D
of an input = surviving hypotheses disagree on it. Active cycle recovers behaviour; detects
insufficiency when the true organisation is absent from the hypothesis set."""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0031_stability import tables
from sub4_exp0034_diagnosis import C0, C1
from sub4_exp0035b_factcycle import and_tree
from sub4_exp0035_experiment import Space

FUNCS = {
    "AND3":  lambda a, b, c: a & b & c,
    "OR3":   lambda a, b, c: a | b | c,
    "XOR3":  lambda a, b, c: a ^ b ^ c,
    "MAJ":   lambda a, b, c: (a & b) | (a & c) | (b & c),
    "NAND3": lambda a, b, c: 1 - (a & b & c),
    "NOR3":  lambda a, b, c: 1 - (a | b | c),
    "XNOR3": lambda a, b, c: 1 - (a ^ b ^ c),
    "AB_or_C": lambda a, b, c: (a & b) | c,
}
HYP = list(FUNCS)                                   # hypothesis set
OUTSIDE = {
    "A_and_BorC": lambda a, b, c: a & (b | c),
    "AorB_and_C": lambda a, b, c: (a | b) & c,
    "A_xor_BC":   lambda a, b, c: a ^ (b & c),
    "A_and_notB_or_C": lambda a, b, c: (a & (1 - b)) | c,
}


def table(f):
    return tuple(f((x >> 2) & 1, (x >> 1) & 1, x & 1) for x in range(8))


HT = {name: table(f) for name, f in FUNCS.items()}


def build_space(facts, cand=None):
    sp = Space()
    H = []
    for name in HYP:
        sup = [C1 if HT[name][x] == r else C0 for x, r in facts]
        if not sup:
            i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]; H.append(i)
        else:
            H.append(and_tree(sp, sup))
    D = None
    if cand is not None:
        g0 = [H[k] for k, name in enumerate(HYP) if HT[name][cand] == 0]
        g1 = [H[k] for k, name in enumerate(HYP) if HT[name][cand] == 1]
        s0 = sp.tree(g0, 1) if g0 else None
        s1 = sp.tree(g1, 1) if g1 else None
        D = sp.elem(2, [s0, s1]) if s0 is not None and s1 is not None else None
    return sp, H, D


def surv_of(sp, H):
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    return {HYP[k] for k in range(len(HYP)) if fin[H[k]] >= 2}


def cycle(true_table, order=None):
    order = order or list(range(8))
    facts = []; tested = set(); steps = 0; first_singleton = None
    while len(tested) < 8:
        sp, H, _ = build_space(facts)
        surv = surv_of(sp, H)
        if not surv: break
        if len(surv) == 1 and first_singleton is None: first_singleton = steps
        chosen = None
        for x in order:
            if x in tested: continue
            spc, Hc, D = build_space(facts, cand=x)
            if D is not None and run4(spc.P, spc.T, spc.C, spc.st, 30)[-1][D] >= 2:
                chosen = x; break
        if chosen is None:                      # verification: no discriminating input, but untested remain
            chosen = next(x for x in order if x not in tested)
        facts.append((chosen, true_table[chosen])); tested.add(chosen); steps += 1
    sp, H, _ = build_space(facts)
    surv = surv_of(sp, H)
    return surv, steps, first_singleton, len(tested)


def main():
    ok = 0; total = 0
    print("case 1: true organisation among hypotheses")
    for name in HYP:
        tt = HT[name]
        surv, steps, fs, nt = cycle(tt)
        expect = {n for n in HYP if HT[n] == tt}
        good = surv == expect
        ok += good; total += 1
        print(f"  {name:10s}: identified {sorted(surv)}, experiments {steps} (singleton at {fs}), {'OK' if good else 'FAIL'}")
    print("case 2: true organisation NOT among hypotheses -> insufficiency must be detected")
    for name, f in OUTSIDE.items():
        tt = table(f)
        assert all(tt != HT[n] for n in HYP)
        surv, steps, fs, nt = cycle(tt)
        good = surv == set()
        ok += good; total += 1
        print(f"  {name:18s}: survivors {sorted(surv)} (empty = insufficiency detected), experiments {steps}, {'OK' if good else 'FAIL'}")
    print(f"{ok}/{total} correct")
    print("PASS: active identification + insufficiency detection" if ok == total else "FAIL")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
