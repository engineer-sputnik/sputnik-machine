#!/usr/bin/env python3
"""EXP-0041: sets of admissible decisions. Dual H[i,0]/H[i,1] (absence/presence).
Present=OR H[i,1]; Compatible[d]=AND H[i,0] over hypotheses forbidding d; Safe[d]=AND(Present,Compatible);
Ready=OR Safe. Empty conjunction true, empty disjunction false; no hypotheses -> not ready.
Binary observation -> two branches by prediction; per branch Present/Empty/Compatible/Ready/Pass;
Guaranteed=AND(Present,Pass0,Pass1); Possible=OR(Ready0,Ready1); Informative=AND(Present0,Present1).
All in S4, unchanged P/T."""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0034_diagnosis import C0, C1
from sub4_exp0035b_factcycle import and_tree
from sub4_exp0035_experiment import Space


def build(A, subset, pred, nd):
    n = len(A); sp = Space()
    H1 = {}; H0 = {}
    for i in range(n):
        present = i in subset
        i1 = sp.n; sp.n += 1; sp.st[i1] = 2 if present else 0; sp.C[i1] = [i1, None, None, None]; H1[i] = i1
        i0 = sp.n; sp.n += 1; sp.st[i0] = 0 if present else 2; sp.C[i0] = [i0, None, None, None]; H0[i] = i0
    def AND(ids): return and_tree(sp, ids) if ids else C1
    def OR(ids): return sp.tree(ids, 1) if ids else C0
    Present = OR([H1[i] for i in range(n)])
    Comp = [AND([H0[i] for i in range(n) if not A[i][d]]) for d in range(nd)]
    Safe = [sp.elem(2, [Present, Comp[d]]) for d in range(nd)]
    Ready = OR(Safe)
    branches = {b: [i for i in range(n) if pred[i] == b] for b in (0, 1)}
    Pb = {}; Rb = {}; Passb = {}
    for b, ids in branches.items():
        Pb[b] = OR([H1[i] for i in ids])
        Empty = AND([H0[i] for i in ids])
        Cb = [AND([H0[i] for i in ids if not A[i][d]]) for d in range(nd)]
        Rb[b] = sp.elem(2, [Pb[b], OR(Cb)])
        Passb[b] = OR([Empty] + Cb)
    Guaranteed = sp.elem(3, [Present, Passb[0], Passb[1]])
    Possible = OR([Rb[0], Rb[1]])
    Informative = sp.elem(2, [Pb[0], Pb[1]])
    return sp, {"Ready": Ready, "Guaranteed": Guaranteed, "Possible": Possible, "Informative": Informative}


def reference(A, subset, pred, nd):
    n = len(A); S = set(subset)
    present = bool(S)
    comp = [all(A[i][d] for i in S) for d in range(nd)]
    ready = present and any(comp)
    br = {b: [i for i in S if pred[i] == b] for b in (0, 1)}
    Pb = {b: bool(br[b]) for b in (0, 1)}
    Rb = {}; Passb = {}
    for b in (0, 1):
        cb = [all(A[i][d] for i in br[b]) for d in range(nd)]
        Rb[b] = Pb[b] and any(cb)
        Passb[b] = (not br[b]) or any(cb)
    guar = present and Passb[0] and Passb[1]
    poss = Rb[0] or Rb[1]
    info = Pb[0] and Pb[1]
    return {"Ready": ready, "Guaranteed": guar, "Possible": poss, "Informative": info}


def check(A, subset, pred, nd):
    sp, els = build(A, subset, pred, nd)
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    got = {k: fin[i] >= 2 for k, i in els.items()}
    ref = reference(A, subset, pred, nd)
    return got == ref, sp.n, len(run4(sp.P, sp.T, sp.C, sp.st, 30)) - 2


def main():
    ok = 0; total = 0; maxn = 0; maxg = 0
    # exhaustive 3x3: 512 matrices x 8 subsets x 8 predictions = 32768
    for m in range(512):
        A = [[(m >> (i * 3 + d)) & 1 for d in range(3)] for i in range(3)]
        for mask in range(8):
            subset = [i for i in range(3) if mask & (1 << i)]
            for pm in range(8):
                pred = [(pm >> i) & 1 for i in range(3)]
                good, n, g = check(A, subset, pred, 3)
                ok += good; total += 1; maxn = max(maxn, n); maxg = max(maxg, g)
    # random 4x4: 8192
    rng = random.Random(41)
    for _ in range(8192):
        A = [[rng.randrange(2) for _ in range(4)] for _ in range(4)]
        subset = [i for i in range(4) if rng.random() < 0.5]
        pred = [rng.randrange(2) for _ in range(4)]
        good, n, g = check(A, subset, pred, 4)
        ok += good; total += 1; maxn = max(maxn, n); maxg = max(maxg, g)
    print(f"checks {ok}/{total} (32768 exhaustive 3x3 + 8192 random 4x4); max elements {maxn}; max gens {maxg}")
    print("PASS: admissible decision sets reproduced" if ok == total else "FAIL")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(main())
