#!/usr/bin/env python3
"""EXP-0040: preserving distinguishability. Gain/Loss of an action computed in S4 from
dual prediction representations, without the true hidden state.
Pair: Both=AND(Hi,Hj); GainPair=AND(Both, immediate differ);
LossPair=AND(Both, immediate agree, distinguishable before, indistinguishable after).
Gain=OR GainPair; Loss=OR LossPair. Distinguishability = existence of a diverging sequence
(for 2-state models length 4 suffices; reference = reachability in pair state space).
Then: decision sufficiency - stop when required decision coincides across survivors."""
import itertools, random, sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0034_diagnosis import C0, C1
from sub4_exp0035_experiment import Space


def rand_model(rng):
    """2-state Mealy model: delta[s][a], lam[s][a]."""
    return ([[rng.randrange(2) for _ in range(2)] for _ in range(2)],
            [[rng.randrange(2) for _ in range(2)] for _ in range(2)])


def traj(model, s0, w):
    s = s0; outs = []
    for a in w:
        outs.append(model[1][s][a]); s = model[0][s][a]
    return outs, s


def distinguishable(mi, si, mj, sj):
    """reference: reachability of output difference in pair state space (<=4 steps suffice)."""
    seen = {(si, sj)}; q = deque([(si, sj)])
    while q:
        a_, b_ = q.popleft()
        for act in (0, 1):
            if mi[1][a_][act] != mj[1][b_][act]:
                return True
            ns = (mi[0][a_][act], mj[0][b_][act])
            if ns not in seen:
                seen.add(ns); q.append(ns)
    return False


def build_space(models, states, subset, cand):
    sp = Space()
    H = {}
    for k in subset:
        i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]; H[k] = i
    P = {(k, v): (C1 if models[k][1][states[k]][cand] == v else C0) for k in subset for v in (0, 1)}
    gains = []; losses = []
    for i, j in itertools.combinations(sorted(subset), 2):
        both = sp.elem(2, [H[i], H[j]])
        diff = sp.elem(1, [sp.elem(2, [P[(i, 1)], P[(j, 0)]]), sp.elem(2, [P[(i, 0)], P[(j, 1)]])])
        agree = sp.elem(1, [sp.elem(2, [P[(i, 0)], P[(j, 0)]]), sp.elem(2, [P[(i, 1)], P[(j, 1)]])])
        gains.append(sp.elem(2, [both, diff]))
        db = distinguishable(models[i], states[i], models[j], states[j])
        ni, nj = models[i][0][states[i]][cand], models[j][0][states[j]][cand]
        da = distinguishable(models[i], ni, models[j], nj)
        Db1 = C1 if db else C0; Da0 = C0 if da else C1
        losses.append(sp.elem(4, [both, agree, Db1, Da0]))
    Gain = sp.tree(gains, 1) if gains else None
    Loss = sp.tree(losses, 1) if losses else None
    return sp, Gain, Loss


def part_a():
    rng = random.Random(40)
    checks = 0; ok = 0; maxn = 0; maxg = 0
    loss_n = 0; loss_gain = 0; gain_only = 0
    for _ in range(256):
        models = [rand_model(rng) for _ in range(4)]
        states = [rng.randrange(2) for _ in range(4)]
        for mask in range(16):
            subset = [k for k in range(4) if mask & (1 << k)]
            for cand in (0, 1):
                sp, G, L = build_space(models, states, subset, cand)
                fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
                g = G is not None and fin[G] >= 2
                l = L is not None and fin[L] >= 2
                # reference
                rg = any(models[i][1][states[i]][cand] != models[j][1][states[j]][cand]
                         for i, j in itertools.combinations(subset, 2))
                rl = False
                for i, j in itertools.combinations(subset, 2):
                    if models[i][1][states[i]][cand] == models[j][1][states[j]][cand]:
                        db = distinguishable(models[i], states[i], models[j], states[j])
                        ni, nj = models[i][0][states[i]][cand], models[j][0][states[j]][cand]
                        da = distinguishable(models[i], ni, models[j], nj)
                        if db and not da: rl = True
                checks += 1; ok += (g == rg and l == rl)
                maxn = max(maxn, sp.n); maxg = max(maxg, len(run4(sp.P, sp.T, sp.C, sp.st, 30)) - 2)
                loss_n += l; loss_gain += l and g; gain_only += g and not l
    print(f"checks {ok}/{checks}; max elements {maxn}; max gens {maxg}; "
          f"Loss {loss_n} (also Gain {loss_gain}); Gain without Loss {gain_only}")
    return ok == checks


def fuse_check():
    """fuse env: hypotheses (a,b); x=0 reads a & blows; x=1 reads b while intact.
    Gain/Loss in S4 without true state. Initial intact, all 4 hypotheses alive."""
    hyps = [(a, b) for a in (0, 1) for b in (0, 1)]
    # represent as 2-state? fuse has 4 hidden + fuse; use pair distinguishability over sequences len<=4
    def out(h, x, blown): return 0 if blown else (h[0] if x == 0 else h[1])
    def dist(hi, hj, blown):
        # exist sequence diverging from current blown state
        for L in range(1, 5):
            for w in itertools.product((0, 1), repeat=L):
                bi = bj = blown; oi = []; oj = []
                for x in w:
                    oi.append(out(hi, x, bi)); oj.append(out(hj, x, bj))
                    bi = bi or x == 0; bj = bj or x == 0
                if oi != oj: return True
        return False
    sp = Space()
    H = {}
    for k, h in enumerate(hyps):
        i = sp.n; sp.n += 1; sp.st[i] = 2; sp.C[i] = [i, None, None, None]; H[k] = i
    res = {}
    for cand in (0, 1):
        gains = []; losses = []
        for i, j in itertools.combinations(range(4), 2):
            both = sp.elem(2, [H[i], H[j]])
            pi = out(hyps[i], cand, False); pj = out(hyps[j], cand, False)
            diff = C1 if pi != pj else C0; agree = C1 if pi == pj else C0
            gains.append(sp.elem(2, [both, diff]))
            db = dist(hyps[i], hyps[j], False)
            da = dist(hyps[i], hyps[j], True if cand == 0 else False)
            losses.append(sp.elem(4, [both, agree, C1 if db else C0, C0 if da else C1]))
        G = sp.tree(gains, 1); L = sp.tree(losses, 1)
        fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
        res[cand] = (fin[G] >= 2, fin[L] >= 2)
    print(f"fuse Gain/Loss (no true state): x=0 -> Gain={res[0][0]}, Loss={res[0][1]}; "
          f"x=1 -> Gain={res[1][0]}, Loss={res[1][1]}")
    return res[0] == (True, True) and res[1] == (True, False)


def part_c():
    """decision sufficiency: task decision d(h)=a. Destructive x=0 loses b but decision determined."""
    hyps = [(a, b) for a in (0, 1) for b in (0, 1)]
    dec = lambda h: h[0]
    def out(h, x, blown): return 0 if blown else (h[0] if x == 0 else h[1])
    # identification goal vs decision goal after destructive action x=0 (true a=1)
    alive = [h for h in hyps if out(h, 0, False) == 1]      # observed a=1
    ident = len(alive) == 1
    dec_ready = len({dec(h) for h in alive}) == 1
    # S4 decision-conflict element: OR over pairs Both AND decision-differ
    sp = Space(); H = {}
    for k, h in enumerate(hyps):
        i = sp.n; sp.n += 1; sp.st[i] = 2 if h in alive else 0; sp.C[i] = [i, None, None, None]; H[k] = i
    conf = []
    for i, j in itertools.combinations(range(4), 2):
        dd = C1 if dec(hyps[i]) != dec(hyps[j]) else C0
        conf.append(sp.elem(3, [H[i], H[j], dd]))
    Conflict = sp.tree(conf, 1)
    fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
    conflict = fin[Conflict] >= 2
    print(f"decision task d=a: after destructive x=0 (a=1): survivors {alive}; "
          f"full identification={ident}; decision ready={dec_ready}; S4 decision-conflict={conflict}")
    ok = (not ident) and dec_ready and (not conflict)
    print("PASS: correct decision available despite impossible full identification; loss of b is task-irrelevant"
          if ok else "FAIL")
    return ok


if __name__ == "__main__":
    a = part_a(); f = fuse_check(); c = part_c()
    print("PASS: Gain/Loss in S4 + fuse + decision sufficiency" if a and f and c else "FAIL")
    sys.exit(0 if a and f and c else 1)
