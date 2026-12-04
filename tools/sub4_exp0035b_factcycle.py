#!/usr/bin/env python3
"""EXP-0035 corrected: every fact = (experiment, result). For each fact a dual prediction
branch per hypothesis; H = AND-tree of the matching predictions over ALL facts (no external
filtering). Usefulness uses these H directly. External code stores facts, builds the space,
executes the first useful experiment, passes the result. Reproduce reviewer's cycle stats."""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0031_stability import tables
from sub4_exp0034_diagnosis import gate_thr, evaluate, C0, C1
from sub4_exp0035_experiment import Space, ORIG, NAMES, cand_result

EXPS = [("obs", 0, {}, 0), ("obs", 1, {}, 1), ("obs", 2, {}, 2),
        ("force", "X0Z", {0: 0}, 2), ("force", "B0Y", {"B": 0}, 1)]


def predictions(sp, force, target):
    pid = {}
    for h in range(8):
        val = {"A": (h >> 2) & 1, "B": (h >> 1) & 1, "C": h & 1}; val.update(force)
        g = {}
        for gi, (op, i1, i2) in enumerate(ORIG):
            if gi in force:
                g[(gi, 1)] = C1 if force[gi] == 1 else C0
                g[(gi, 0)] = C1 if force[gi] == 0 else C0
            else:
                for v in (0, 1):
                    s1 = (C1 if val[i1] == 1 else C0) if i1 in val else g[(i1, 1)]
                    s0 = (C1 if val[i1] == 0 else C0) if i1 in val else g[(i1, 0)]
                    t1 = (C1 if val[i2] == 1 else C0) if i2 in val else g[(i2, 1)]
                    t0 = (C1 if val[i2] == 0 else C0) if i2 in val else g[(i2, 0)]
                    g[(gi, v)] = sp.elem(gate_thr(op, v), [s1, t1] if v == 1 else [s0, t0])
            if gi == target:
                pid[(h, 0)] = g[(gi, 0)]; pid[(h, 1)] = g[(gi, 1)]
    return pid


def and_tree(sp, ids):
    ids = list(ids)
    if len(ids) == 1: return ids[0]
    while len(ids) > 4:
        nxt = []
        for k in range(0, len(ids), 4):
            chunk = ids[k:k + 4]
            nxt.append(sp.elem(len(chunk), chunk))
        ids = nxt
    return sp.elem(len(ids), ids)


def build_space(facts, cand=None):
    """facts: list of (exp_index, result). H conditioned by all facts. If cand given, add D."""
    sp = Space()
    preds = {}
    for ei, r in facts:
        kind, name, force, target = EXPS[ei]
        preds[ei] = predictions(sp, force, target)
    H = []
    for h in range(8):
        sup = [preds[ei][(h, r)] for ei, r in facts]
        if not sup:
            i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]
            H.append(i)
        else:
            H.append(and_tree(sp, sup))
    D = None
    if cand is not None:
        kind, name, force, target = EXPS[cand]
        pid = preds[cand] if cand in preds else predictions(sp, force, target)
        some = []
        for v in (0, 1):
            groups = {}
            for h in range(8): groups.setdefault(pid[(h, v)], []).append(h)
            terms = []
            for addr, hs in groups.items():
                orH = sp.tree([H[h] for h in hs], 1) if len(hs) > 1 else H[hs[0]]
                terms.append(sp.elem(2, [orH, addr]))
            some.append(sp.tree(terms, 1) if len(terms) > 1 else terms[0])
        D = sp.elem(2, some)
    return sp, H, D


def survivors(sp, H):
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    return {h for h in range(8) if fin[H[h]] >= 2}, fin


def consistent(facts):
    return {h for h in range(8) if all(cand_result(ORIG, h, EXPS[ei][2], EXPS[ei][3]) == r for ei, r in facts)}


def run_cycle(hidden, mask, order):
    facts = [(g, evaluate(ORIG, hidden)[g]) for g in range(3) if mask & (1 << g)]
    done = {ei for ei, r in facts}
    evals = 0; steps = 0; maxn = 0; repeat_useful = 0
    while steps < 8:
        chosen = None
        for ei in order:
            if ei in done: continue
            sp, H, D = build_space(facts, cand=ei)
            fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
            evals += 1; maxn = max(maxn, sp.n)
            if fin[D] >= 2:
                chosen = ei; break
        if chosen is None: break
        kind, name, force, target = EXPS[chosen]
        r = cand_result(ORIG, hidden, force, target)
        facts.append((chosen, r)); done.add(chosen); steps += 1
        # check no performed experiment is useful again
        for ei in done:
            sp, H, D = build_space(facts, cand=ei)
            fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
            evals += 1; maxn = max(maxn, sp.n)
            if fin[D] >= 2: repeat_useful += 1
    sp, H, _ = build_space(facts)
    surv, _ = survivors(sp, H)
    return surv, consistent(facts), evals, steps, maxn, repeat_useful


def main():
    total_evals = 0; ok = 0; cycles = 0; maxn = 0; maxsteps = 0; repeats = 0
    orders = list(itertools.permutations(range(5)))
    for hidden in range(8):
        for mask in range(8):
            for order in orders:
                surv, ref, ev, st, mn, rep = run_cycle(hidden, mask, order)
                ok += surv == ref; cycles += 1; total_evals += ev
                maxn = max(maxn, mn); maxsteps = max(maxsteps, st); repeats += rep
    print(f"cycles {cycles} (8x8x120); correct {ok}/{cycles}; candidate evaluations {total_evals}; "
          f"max elements {maxn}; max additional experiments {maxsteps}; repeated-useful {repeats}")
    good = ok == cycles and repeats == 0 and maxn <= 64
    print("PASS: fact-conditioned H, machine-only filtering" if good else "FAIL")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
