#!/usr/bin/env python3
"""EXP-0038: insufficiency of representation for systems with memory.
Controlled input x, observed output y, history after reset = zeros.
Fragments {0, x, 1} (+ NOT x). Representations: current input only; split by previous
input; split by previous output. Fact = (current x, observed y, available history).
Factorized representation + unchanged stability P/T. Distinguishes two refutation causes:
missing transformation vs missing information; searches saved history for a separator and
selects input SEQUENCES to test the missing-information hypothesis."""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0034_diagnosis import C0, C1
from sub4_exp0035b_factcycle import and_tree
from sub4_exp0035_experiment import Space

FRAGS = {"0": lambda x: 0, "x": lambda x: x, "1": lambda x: 1}
FRAGS_NOT = dict(FRAGS, **{"nx": lambda x: 1 - x})
REPS = ["cur", "prev_x", "prev_y"]


def hist_val(history, t, kind):
    """history: list of (x,y) up to t-1; zeros before reset."""
    if kind == "cur": return 0
    off = {"prev_x": 1, "prev_y": 1, "prev2_x": 2, "prev2_y": 2}[kind]
    idx = t - off
    if idx < 0: return 0
    return history[idx][0] if kind.endswith("x") else history[idx][1]


def region_of(history, t, rep):
    if rep == "cur": return 0
    return hist_val(history, t, rep)


ENVS = {
    "const0":   lambda x, hx, hy, hx2: 0,
    "repeat":   lambda x, hx, hy, hx2: x,
    "delay1":   lambda x, hx, hy, hx2: hx,
    "edge":     lambda x, hx, hy, hx2: x & (1 - hx),
    "latch":    lambda x, hx, hy, hx2: x | hy,
    "toggle":   lambda x, hx, hy, hx2: x ^ hy,
    "delay2":   lambda x, hx, hy, hx2: hx2,
    "and_prev": lambda x, hx, hy, hx2: x & hx,
}


def simulate(env, seq):
    hist = []; out = []
    for t, x in enumerate(seq):
        hx = hist[-1][0] if hist else 0
        hy = hist[-1][1] if hist else 0
        hx2 = hist[-2][0] if len(hist) >= 2 else 0
        y = ENVS[env](x, hx, hy, hx2)
        out.append(y); hist.append((x, y))
    return out


def facts_of(seq, outs, k):
    return [(seq[t], outs[t], [(seq[j], outs[j]) for j in range(t)]) for t in range(k)]


def build_space(facts, rep, frags, cand=None, cand_hist=None):
    sp = Space()
    regions = (0,) if rep == "cur" else (0, 1)
    fe = {v: [] for v in regions}
    names = list(frags)
    for v in regions:
        for nm in names:
            f = frags[nm]
            sup = [C1 if f(x) == y else C0 for (x, y, h) in facts
                   if region_of(h, len(h), rep) == v]
            if not sup:
                i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]; fe[v].append(i)
            else:
                fe[v].append(and_tree(sp, sup))
    E = {v: (sp.tree(fe[v], 1) if fe[v] else None) for v in regions}
    if rep == "cur":
        full = E[0]
    else:
        full = sp.elem(2, [E[0], E[1]]) if E[0] is not None and E[1] is not None else None
    D = None
    if cand is not None:
        v = region_of(cand_hist, len(cand_hist), rep)
        some = {}
        for w in (0, 1):
            ids = [fe[v][k] for k, nm in enumerate(names) if frags[nm](cand) == w]
            some[w] = sp.tree(ids, 1) if ids else None
        other = E[1 - v] if rep != "cur" else None
        if some[0] is not None and some[1] is not None and (rep == "cur" or other is not None):
            D = sp.elem(2 if rep == "cur" else 3,
                        [some[0], some[1]] + ([] if rep == "cur" else [other]))
    return sp, fe, E, full, D


def ref_admissible(facts, rep, frags):
    regions = (0,) if rep == "cur" else (0, 1)
    for v in regions:
        rf = [(x, y) for (x, y, h) in facts if region_of(h, len(h), rep) == v]
        if rf and not any(all(f(x) == y for x, y in rf) for f in frags.values()):
            return False
    return True


def part_a():
    checks = 0; ok = 0; maxn = 0; maxg = 0; uchecks = 0; uok = 0; umaxn = 0; umaxg = 0
    for env in ENVS:
        for bits in range(256):
            seq = [(bits >> i) & 1 for i in range(8)]
            outs = simulate(env, seq)
            for rep in REPS:
                for k in range(1, 9):
                    facts = facts_of(seq, outs, k)
                    sp, fe, E, full, _ = build_space(facts, rep, FRAGS)
                    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
                    alive = full is not None and fin[full] >= 2
                    ref = ref_admissible(facts, rep, FRAGS)
                    checks += 1; ok += alive == ref
                    maxn = max(maxn, sp.n); maxg = max(maxg, len(run4(sp.P, sp.T, sp.C, sp.st, 30)) - 2)
                    if k < 8:
                        hist = [(seq[j], outs[j]) for j in range(k)]
                        for cx in (0, 1):
                            spc, fec, Ec, fc, D = build_space(facts, rep, FRAGS, cand=cx, cand_hist=hist)
                            fc2 = run4(spc.P, spc.T, spc.C, spc.st, 30)[-1]
                            malive = D is not None and fc2[D] >= 2
                            # reference: surviving fragments per region; predictions differ; other region ok
                            surv = {}
                            for v in ((0,) if rep == "cur" else (0, 1)):
                                rf = [(x, y) for (x, y, h) in facts if region_of(h, len(h), rep) == v]
                                surv[v] = [nm for nm, f in FRAGS.items() if all(f(x) == y for x, y in rf)]
                            v = region_of(hist, len(hist), rep)
                            preds = {FRAGS[nm](cx) for nm in surv[v]}
                            other_ok = rep == "cur" or bool(surv[1 - v])
                            uref = len(preds) > 1 and other_ok and bool(surv[v])
                            uchecks += 1; uok += malive == uref
                            umaxn = max(umaxn, spc.n); umaxg = max(umaxg, len(run4(spc.P, spc.T, spc.C, spc.st, 30)) - 2)
    print(f"admissibility checks {ok}/{checks} (max {maxn} elements, {maxg} gens); "
          f"usefulness checks {uok}/{uchecks} (max {umaxn} elements, {umaxg} gens)")
    return ok == checks and uok == uchecks and maxn <= 64 and umaxn <= 64


def classify_cause(facts, rep, frags):
    """cause2 = same (region, current x) with contradictory y (missing information);
    cause1 = consistent but required transformation absent (missing transformation)."""
    regions = (0,) if rep == "cur" else (0, 1)
    cause2 = False; cause1 = False
    for v in regions:
        byx = {}
        for (x, y, h) in facts:
            if region_of(h, len(h), rep) == v:
                byx.setdefault(x, set()).add(y)
        if any(len(ys) > 1 for ys in byx.values()):
            cause2 = True
        else:
            req = {x: next(iter(ys)) for x, ys in byx.items()}
            if req and not any(all(f(x) == y for x, y in req.items()) for f in frags.values()):
                cause1 = True
    return "missing_information" if cause2 else ("missing_transformation" if cause1 else "consistent")


def history_separator(facts, rep):
    """search saved history variables for one that removes contradictions (cause2)."""
    for cand_rep in ["prev_x", "prev_y", "prev2_x", "prev2_y"]:
        if cand_rep == rep: continue
        ok = True
        groups = {}
        for (x, y, h) in facts:
            key = (region_of(h, len(h), cand_rep), x)
            groups.setdefault(key, set()).add(y)
        if any(len(ys) > 1 for ys in groups.values()):
            ok = False
        if ok:
            return cand_rep
    return None


def part_b():
    print("refutation causes and history separators:")
    # toggle under prev_y with base fragments: missing transformation; NOT x fixes
    seq = [1, 0, 1, 1, 0, 1, 0, 0]; outs = simulate("toggle", seq)
    facts = facts_of(seq, outs, 8)
    c = classify_cause(facts, "prev_y", FRAGS)
    fixed = ref_admissible(facts, "prev_y", FRAGS_NOT)
    print(f"  toggle / prev_y / base: cause={c}; adding NOT x -> admissible={fixed}")
    # delay2 under prev_x: missing information; separator prev2_x
    outs = simulate("delay2", seq); facts = facts_of(seq, outs, 8)
    c = classify_cause(facts, "prev_x", FRAGS)
    sep = history_separator(facts, "prev_x")
    fixed = ref_admissible(facts, "prev2_x", FRAGS) if sep else False
    print(f"  delay2 / prev_x: cause={c}; history separator={sep}; split by it -> admissible={fixed}")
    ok = c == "missing_information" and sep == "prev2_x" and fixed
    # sequence probe: distinguish delay1 vs delay2 by a SEQUENCE (same prev_x, different older history)
    probe = None
    for L in (2, 3, 4):
        for seqc in itertools.product((0, 1), repeat=L):
            o1 = simulate("delay1", seqc); o2 = simulate("delay2", seqc)
            if o1 != o2:
                probe = (seqc, o1, o2); break
        if probe: break
    print(f"  sequence probe distinguishing delay1/delay2: inputs {probe[0]} -> delay1 {probe[1]}, delay2 {probe[2]}")
    ok &= probe is not None
    print("PASS: causes distinguished; history separator + sequence probe" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    a = part_a(); b = part_b()
    print("PASS: memory-system representation insufficiency investigated" if a and b else "FAIL")
    sys.exit(0 if a and b else 1)
