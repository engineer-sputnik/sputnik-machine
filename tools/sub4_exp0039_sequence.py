#!/usr/bin/env python3
"""EXP-0039: delayed usefulness of a sequence as one experiment.
H[h] conditioned by all facts (incl. previous sequences). Per tick t of candidate w:
Some[t,v]=OR of surviving hypotheses predicting v; D[t]=AND(Some0,Some1); Useful[w]=OR D[t].
Predictions external data; hypothesis exclusion + usefulness in S4. Then: research without
reset, irreversible environment change, greedy first-useful vs alternative."""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0034_diagnosis import C0, C1
from sub4_exp0035b_factcycle import and_tree
from sub4_exp0035_experiment import Space
from sub4_exp0038_memory import ENVS, simulate

HYP = list(ENVS)
SEQS = sorted([w for L in (1, 2, 3, 4) for w in itertools.product((0, 1), repeat=L)],
              key=lambda w: (len(w), int("".join(map(str, w)), 2)))
PRED = {(h, w): tuple(simulate(h, w)) for h in HYP for w in SEQS}


def build_space(facts, subset, cand=None):
    sp = Space()
    H = {}
    for h in HYP:
        if h not in subset:
            continue
        sup = [C1 if PRED[(h, w)][t] == y else C0
               for (w, outs) in facts for t, y in enumerate(outs)]
        if not sup:
            i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]; H[h] = i
        else:
            H[h] = and_tree(sp, sup)
    U = None
    if cand is not None:
        Ds = []
        for t in range(len(cand)):
            g0 = [H[h] for h in H if PRED[(h, cand)][t] == 0]
            g1 = [H[h] for h in H if PRED[(h, cand)][t] == 1]
            s0 = sp.tree(g0, 1) if g0 else None
            s1 = sp.tree(g1, 1) if g1 else None
            if s0 is not None and s1 is not None:
                Ds.append(sp.elem(2, [s0, s1]))
        U = sp.tree(Ds, 1) if Ds else None
    return sp, H, U


def surv(sp, H):
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    return {h for h, i in H.items() if fin[i] >= 2}, fin


def part_a():
    checks = 0; ok = 0; maxn = 0; maxg = 0; delayed = 0
    for mask in range(256):
        subset = {HYP[k] for k in range(8) if mask & (1 << k)}
        for w in SEQS:
            sp, H, U = build_space([], subset, cand=w)
            fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
            useful = U is not None and fin[U] >= 2
            preds = [{PRED[(h, w)][t] for h in subset} for t in range(len(w))]
            ref = any(p == {0, 1} for p in preds)
            checks += 1; ok += useful == ref
            maxn = max(maxn, sp.n); maxg = max(maxg, len(run4(sp.P, sp.T, sp.C, sp.st, 30)) - 2)
            if ref and preds[0] != {0, 1}:
                delayed += 1
    print(f"subset checks {ok}/{checks}; delayed-useful (no first-tick difference) {delayed}; "
          f"max elements {maxn}; max gens {maxg}")
    # full cycles: true env present, subsets of others
    cycles = 0; cok = 0; evals = 0; cmaxn = 0; cmaxg = 0; maxexp = 0; maxact = 0; repeats = 0
    for true in HYP:
        others = [h for h in HYP if h != true]
        for mask in range(128):
            subset = {true} | {others[k] for k in range(7) if mask & (1 << k)}
            facts = []; done = set(); steps = 0; acts = 0
            while steps < 8:
                chosen = None
                for w in SEQS:
                    if w in done: continue
                    sp, H, U = build_space(facts, subset, cand=w)
                    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
                    evals += 1; cmaxn = max(cmaxn, sp.n)
                    cmaxg = max(cmaxg, len(run4(sp.P, sp.T, sp.C, sp.st, 30)) - 2)
                    if U is not None and fin[U] >= 2:
                        chosen = w; break
                if chosen is None: break
                outs = simulate(true, chosen)
                facts.append((chosen, outs)); done.add(chosen); steps += 1; acts += len(chosen)
                for w in done:
                    sp, H, U = build_space(facts, subset, cand=w)
                    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
                    evals += 1
                    if U is not None and fin[U] >= 2: repeats += 1
            sp, H, _ = build_space(facts, subset)
            s, _ = surv(sp, H)
            cycles += 1; cok += s == {true}; maxexp = max(maxexp, steps); maxact = max(maxact, acts)
    print(f"cycles {cok}/{cycles}; candidate evaluations {evals}; max elements {cmaxn}; max gens {cmaxg}; "
          f"max experiments {maxexp}; max input actions {maxact}; repeated-useful {repeats}")
    return ok == checks and cok == cycles and repeats == 0 and delayed == 2902


def part_b():
    """No reset; irreversible 'fuse' environment, stateful across actions.
    Hidden (a,b); fuse intact initially. x=0 reads a and BLOWS the fuse (irreversible);
    x=1 reads b safely while intact; after blown every output is 0. Blown state depends only
    on the action history (any x=0), common to all hypotheses."""
    hyps = [(a, b) for a in (0, 1) for b in (0, 1)]

    def predict(h, x, blown):
        if blown: return 0
        return h[0] if x == 0 else h[1]

    def outputs(h, actions):
        blown = False; outs = []
        for x in actions:
            outs.append(predict(h, x, blown)); blown = blown or x == 0
        return outs

    def run_policy(true, prefer_safe):
        actions = []; observed = []
        for _ in range(4):
            blown = any(x == 0 for x in actions)
            alive = [h for h in hyps if outputs(h, actions) == observed]
            if len(alive) <= 1: break
            cand = [x for x in (0, 1) if {predict(h, x, blown) for h in alive} == {0, 1}]
            if not cand: break
            if prefer_safe:
                def future(x):
                    if blown or x == 0: return 0          # destructive: no future info
                    rem = [h for h in alive if predict(h, x, blown) == predict(true, x, blown)]
                    return len({predict(h, 1 - x, blown) for h in rem})
                cand.sort(key=lambda x: -future(x))
            x = cand[0]
            observed.append(predict(true, x, blown)); actions.append(x)
        alive = [h for h in hyps if outputs(h, actions) == observed]
        return alive, actions

    greedy_bad = 0; alt_good = 0
    for true in hyps:
        g, gs = run_policy(true, False)
        a, as_ = run_policy(true, True)
        greedy_bad += len(g) > 1
        alt_good += len(a) == 1
    print(f"no-reset fuse env: greedy first-useful leaves ambiguity in {greedy_bad}/4 hidden states; "
          f"alternative (non-destructive first) identifies {alt_good}/4")
    ex_g, ex_gs = run_policy((1, 0), False); ex_a, ex_as = run_policy((1, 0), True)
    print(f"  example hidden (a=1,b=0): greedy actions {ex_gs} -> survivors {ex_g}; "
          f"alternative {ex_as} -> {ex_a}")
    ok = greedy_bad == 4 and alt_good == 4
    print("PASS: irreversible action acquires info but destroys future info; greedy myopic choice worse"
          if ok else "FAIL")
    return ok


if __name__ == "__main__":
    a = part_a(); b = part_b()
    print("PASS: delayed sequence usefulness + irreversible-information phenomenon" if a and b else "FAIL")
    sys.exit(0 if a and b else 1)
