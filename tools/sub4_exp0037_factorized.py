#!/usr/bin/env python3
"""EXP-0037: factorized hypotheses. Split behaviour by one input (A/B/C); each region's
distinct 4-bit fragments are independent hypothesis elements supported only by their region's
facts. E[v]=OR of admissible fragments; full explanation=AND(E0,E1); full hypotheses are the
Cartesian product (not enumerated). Usefulness D(x)=AND(Some0,Some1,E[other region])."""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0034_diagnosis import C0, C1
from sub4_exp0035b_factcycle import and_tree
from sub4_exp0035_experiment import Space
from sub4_exp0036_unknown import FUNCS, OUTSIDE, table, HT, HYP

SPLITS = {"C": 0, "B": 1, "A": 2}                  # bit index of splitting input


def region_local(x, s):
    v = (x >> s) & 1
    others = [b for b in (2, 1, 0) if b != s]
    local = ((x >> others[0]) & 1) * 2 + ((x >> others[1]) & 1)
    return v, local


def fragments(s):
    frag = {0: set(), 1: set()}
    for name in HYP:
        for v in (0, 1):
            pat = tuple(HT[name][x] for x in range(8) if region_local(x, s)[0] == v)
            # order by local index
            pat = tuple(HT[name][x] for x in sorted(range(8), key=lambda x: region_local(x, s)[1])
                        if region_local(x, s)[0] == v)
            frag[v].add(pat)
    return {v: sorted(frag[v]) for v in (0, 1)}


FRAG = {name: fragments(s) for name, s in SPLITS.items()}


def family_tables(name):
    """Cartesian product of region fragments -> set of 8-bit truth tables (external reference)."""
    s = SPLITS[name]; out = set()
    for f0 in FRAG[name][0]:
        for f1 in FRAG[name][1]:
            tt = [0] * 8
            for x in range(8):
                v, loc = region_local(x, s)
                tt[x] = (f0 if v == 0 else f1)[loc]
            out.add(tuple(tt))
    return out


FAM = {name: family_tables(name) for name in SPLITS}


def build_space(facts, name, cand=None):
    s = SPLITS[name]; sp = Space()
    fe = {0: [], 1: []}
    for v in (0, 1):
        for frag in FRAG[name][v]:
            sup = [C1 if frag[region_local(x, s)[1]] == y else C0
                   for x, y in facts if region_local(x, s)[0] == v]
            if not sup:
                i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]; fe[v].append(i)
            else:
                fe[v].append(and_tree(sp, sup))
    E = {v: (sp.tree(fe[v], 1) if fe[v] else None) for v in (0, 1)}
    full = sp.elem(2, [E[0], E[1]]) if E[0] is not None and E[1] is not None else None
    D = None
    if cand is not None:
        v, loc = region_local(cand, s)
        some = {}
        for w in (0, 1):
            ids = [fe[v][k] for k, frag in enumerate(FRAG[name][v]) if frag[loc] == w]
            some[w] = sp.tree(ids, 1) if ids else None
        if some[0] is not None and some[1] is not None and E[1 - v] is not None:
            D = sp.elem(3, [some[0], some[1], E[1 - v]])
    return sp, fe, E, full, D


def surviving_fragments(sp, fe, name):
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    return {v: [FRAG[name][v][k] for k, i in enumerate(fe[v]) if fin[i] >= 2] for v in (0, 1)}


def cycle(tt, name, order=None):
    s = SPLITS[name]
    order = order or list(range(8))
    facts = []; tested = set(); steps = 0; evals = 0; maxn = 0; maxg = 0
    while len(tested) < 8:
        sp, fe, E, full, _ = build_space(facts, name)
        fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
        maxn = max(maxn, sp.n); maxg = max(maxg, len(run4(sp.P, sp.T, sp.C, sp.st, 30)) - 2)
        if full is None or fin[full] < 2: break
        chosen = None
        for x in order:
            if x in tested: continue
            spc, fec, Ec, fc, D = build_space(facts, name, cand=x)
            evals += 1; maxn = max(maxn, spc.n)
            if D is not None and run4(spc.P, spc.T, spc.C, spc.st, 30)[-1][D] >= 2:
                chosen = x; break
        if chosen is None:
            chosen = next(x for x in order if x not in tested)
        facts.append((chosen, tt[chosen])); tested.add(chosen); steps += 1
    sp, fe, E, full, _ = build_space(facts, name)
    surv = surviving_fragments(sp, fe, name)
    models = len(surv[0]) * len(surv[1])
    return surv, models, steps, evals, maxn, maxg


def main():
    print("fragment counts / model counts:")
    for name, s in SPLITS.items():
        print(f"  split {name}: fragments {len(FRAG[name][0])}x{len(FRAG[name][1])} = {len(FAM[name])} models")
    union = set().union(*FAM.values())
    new = union - set(HT.values())
    print(f"  union: {len(union)} distinct models, {len(new)} new (originals {len(set(HT.values()))})")
    outside_repr = {n: [name for name in SPLITS if table(f) in FAM[name]] for n, f in OUTSIDE.items()}
    print(f"  outside functions representable: {sum(bool(v) for v in outside_repr.values())}/4 -> {outside_repr}")
    ok = 0; total = 0; evals = 0; maxn = 0; maxg = 0; maxsteps = 0
    for tt in itertools.product((0, 1), repeat=8):
        for name in SPLITS:
            surv, models, steps, ev, mn, mg = cycle(tt, name)
            expect = 1 if tt in FAM[name] else 0
            content_ok = True
            if tt in FAM[name]:
                s = SPLITS[name]
                for v in (0, 1):
                    true_frag = tuple(tt[x] for x in sorted(range(8), key=lambda x: region_local(x, s)[1])
                                      if region_local(x, s)[0] == v)
                    content_ok &= surv[v] == [true_frag]
            else:
                content_ok &= models == 0
            ok += (models == expect) and content_ok; total += 1; evals += ev
            maxn = max(maxn, mn); maxg = max(maxg, mg); maxsteps = max(maxsteps, steps)
    print(f"cycles {ok}/{total} correct (256 functions x 3 splits); candidate checks {evals}; "
          f"max elements {maxn}; max gens {maxg}; max experiments {maxsteps}")
    good = ok == total and len(FAM['C']) == 49 and len(FAM['B']) == 56 and len(FAM['A']) == 56 \
        and len(union) == 127 and len(new) == 119 and sum(bool(v) for v in outside_repr.values()) == 3
    print("PASS: factorized hypotheses reproduced" if good else "FAIL")
    return 0 if good else 1


def full_alive(facts, name):
    sp, fe, E, full, _ = build_space(facts, name)
    if full is None: return False, sp, fe
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    return fin[full] >= 2, sp, fe


def adaptive_cycle(tt):
    """Accumulated facts are kept across refutations: when the current factorization becomes
    insufficient, switch to another split that still explains the SAME facts (knowledge preserved)."""
    facts = []; tested = set(); current = "C"; switches = 0; steps = 0
    order = ["C", "B", "A"]
    while len(tested) < 8:
        alive, sp, fe = full_alive(facts, current)
        if not alive:
            alt = [n for n in order if n != current and full_alive(facts, n)[0]]
            if not alt:
                return None, switches, steps, facts          # all factorizations refuted
            current = alt[0]; switches += 1
            alive, sp, fe = full_alive(facts, current)
        chosen = None
        for x in range(8):
            if x in tested: continue
            spc, fec, Ec, fc, D = build_space(facts, current, cand=x)
            if D is not None and run4(spc.P, spc.T, spc.C, spc.st, 30)[-1][D] >= 2:
                chosen = x; break
        if chosen is None:
            chosen = next(x for x in range(8) if x not in tested)
        facts.append((chosen, tt[chosen])); tested.add(chosen); steps += 1
    surv = {}
    for n in order:
        spn, fen = build_space(facts, n)[:2]
        surv[n] = surviving_fragments(spn, fen, n)
    models = {n: len(surv[n][0]) * len(surv[n][1]) for n in order}
    return models, switches, steps, facts


def part_b():
    print("knowledge preservation after refutation of the whole explanation:")
    ok = 0
    for name, f in OUTSIDE.items():
        tt = table(f)
        repr_splits = [n for n in SPLITS if tt in FAM[n]]
        models, switches, steps, facts = adaptive_cycle(tt)
        if repr_splits:
            good = models is not None and any(models[n] == 1 for n in repr_splits)
        else:
            good = models is None or all(v == 0 for v in models.values())   # insufficiency detected
        ok += good
        ms = "all refuted" if models is None else {n: models[n] for n in SPLITS}
        print(f"  {name:18s}: representable by {repr_splits or 'none'}; adaptive -> {ms}, "
              f"switches {switches}, experiments {steps}, facts reused {len(facts)} {'OK' if good else 'FAIL'}")
    # fixed wrong split misses a representable function; adaptive recovers it reusing facts
    tt = table(OUTSIDE["A_and_BorC"])
    fixedC = cycle(tt, "C")[1]
    print(f"  fixed split C on A_and_BorC: models {fixedC} (misses); adaptive recovers reusing facts")
    print("PASS: split choice preserves usable knowledge after refutation" if ok == len(OUTSIDE) else "FAIL")
    return ok == len(OUTSIDE)


if __name__ == "__main__":
    a = main(); b = part_b()
    sys.exit(0 if a == 0 and b else 1)
