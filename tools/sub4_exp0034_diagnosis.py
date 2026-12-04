#!/usr/bin/env python3
"""EXP-0034: diagnostic hypotheses + shared computation on the unchanged stability P/T.
(a) reviewer's construction: dual-rail outputs, AND(thr2 for 1 / thr1 for 0), OR(thr1 / thr2),
    constants 0(absent)/1(self-support), per-hypothesis element thr3 over observed-output
    possibilities (unknown -> constant 1). Independent: 2+48+8=58 elements.
    Shared: merge transformation elements with equal threshold + multiset of supporter addresses
    at C-build time (no output values computed). Verify 6939 instances vs brute force.
(b) active diagnosis: the machine itself decides which further observation distinguishes the
    surviving hypotheses (usefulness element D_p), from its own state."""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4, step4
from sub4_exp0031_stability import tables

C0, C1 = 0, 1


def gate_thr(op, v):
    return 2 if ((op == "AND") == (v == 1)) else 1


def build(circuit, obs, merge):
    """circuit: list of 3 (op, in1, in2); inputs 'A','B','C' or gate index < current.
    obs: tuple of 3 values in {None,0,1}. Returns P,T,C,st,hyp_ids,gate_ids[(h,g,v)]."""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]; st = [0] * 64
    st[C1] = 2; C[C1] = [C1, None, None, None]
    nxt = 2; memo = {}; gate_ids = {}
    def elem(thr, ports):
        nonlocal nxt
        key = (thr, tuple(sorted(ports)))
        if merge and key in memo:
            return memo[key]
        i = nxt; nxt += 1
        st[i] = thr + 1
        C[i] = list(ports) + [None] * (4 - len(ports))
        if merge: memo[key] = i
        return i
    hyp_ids = []
    for h in range(8):
        a, b, c = (h >> 2) & 1, (h >> 1) & 1, h & 1
        val = {"A": a, "B": b, "C": c}
        gid = {}
        for g, (op, i1, i2) in enumerate(circuit):
            for v in (0, 1):
                # variable input -> constant of the hypothesis value; possibility v survives iff val==v
                s1 = (C1 if val[i1] == 1 else C0) if i1 in val else gid[(i1, 1)]
                s0 = (C1 if val[i1] == 0 else C0) if i1 in val else gid[(i1, 0)]
                t1 = (C1 if val[i2] == 1 else C0) if i2 in val else gid[(i2, 1)]
                t0 = (C1 if val[i2] == 0 else C0) if i2 in val else gid[(i2, 0)]
                ports = [s1, t1] if v == 1 else [s0, t0]
                gid[(g, v)] = elem(gate_thr(op, v), ports)
                gate_ids[(h, g, v)] = gid[(g, v)]
        ports = [C1 if obs[g] is None else gid[(g, obs[g])] for g in range(3)]
        i = nxt; nxt += 1                      # hypothesis elements are never merged
        st[i] = 4; C[i] = list(ports) + [None]
        hyp_ids.append(i)
    return P, T, C, st, hyp_ids, gate_ids, nxt


def evaluate(circuit, h):
    a, b, c = (h >> 2) & 1, (h >> 1) & 1, h & 1
    val = {"A": a, "B": b, "C": c}; out = []
    for g, (op, i1, i2) in enumerate(circuit):
        x = val[i1] if i1 in val else out[i1]
        y = val[i2] if i2 in val else out[i2]
        r = (x and y) if op == "AND" else (x or y)
        out.append(int(r)); val[g] = int(r)
    return out


def admissible(circuit, obs):
    return {h for h in range(8) if all(obs[g] is None or evaluate(circuit, h)[g] == obs[g] for g in range(3))}


def survivors(st, hyp_ids):
    return {h for h, i in enumerate(hyp_ids) if st[i] >= 2}


def part_a():
    orig = [("AND", "A", "B"), ("OR", "B", "C"), ("OR", 0, "C")]
    P, T, C, st, hyp, gid, n = build(orig, (None, None, None), merge=True)
    print(f"original circuit: independent 58 elements; shared {n} elements (reviewer: 28)")
    rng = random.Random(34)
    circuits = [orig]
    for _ in range(256):
        circ = []
        for g in range(3):
            pool = ["A", "B", "C"] + list(range(g))
            i1 = rng.choice(pool); i2 = rng.choice(pool)
            while i2 == i1: i2 = rng.choice(pool)      # two distinct inputs per gate
            circ.append((rng.choice(("AND", "OR")), i1, i2))
        circuits.append(circ)
    ok = 0; total = 0; sizes = []; tmax = 0
    for circ in circuits:
        for obs in itertools.product((None, 0, 1), repeat=3):
            ref = admissible(circ, obs)
            Pi, Ti, Ci, si, hi, gi, ni = build(circ, obs, merge=False)
            fi = run4(Pi, Ti, Ci, si, 30)[-1]
            Pm, Tm, Cm, sm, hm, gm, nm = build(circ, obs, merge=True)
            fm = run4(Pm, Tm, Cm, sm, 30)[-1]
            good = survivors(fi, hi) == ref and survivors(fm, hm) == ref
            ok += good; total += 1; sizes.append(nm); tmax = max(tmax, 0)
            if not good:
                print("FAIL", circ, obs, survivors(fi, hi), survivors(fm, hm), ref)
    print(f"instances {ok}/{total} match reference (both independent and shared); "
          f"shared elements min {min(sizes)} max {max(sizes)} mean {sum(sizes)/len(sizes):.2f}")
    return ok == total and n == 28


def probe_network(circuit, obs, probe, fin_state, hyp_ids, gate_ids):
    """Second stage, built from the diagnosis run's own final state.
    hyp elements initialised to survivors; probe per-hypothesis possibilities initialised to
    their final states; D_probe (thr2) survives iff surviving hypotheses disagree on probe."""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]; st = [0] * 64
    st[C1] = 2; C[C1] = [C1, None, None, None]
    nxt = 2
    def elem(thr, ports, exists=True, selfsup=False):
        nonlocal nxt
        i = nxt; nxt += 1
        st[i] = thr + 1 if exists else 0
        C[i] = list(ports) + [None] * (4 - len(ports))
        if selfsup and exists: C[i][0] = i
        return i
    hyp = [elem(1, [], exists=fin_state[hyp_ids[h]] >= 2, selfsup=True) for h in range(8)]
    pv = {(h, v): elem(1, [], exists=fin_state[gate_ids[(h, probe, v)]] >= 2, selfsup=True)
          for h in range(8) for v in (0, 1)}
    E = {(h, v): elem(2, [hyp[h], pv[(h, v)]]) for h in range(8) for v in (0, 1)}
    some = {}
    for v in (0, 1):
        l = elem(1, [E[(h, v)] for h in range(4)])
        r = elem(1, [E[(h, v)] for h in range(4, 8)])
        some[v] = elem(1, [l, r])
    D = elem(2, [some[0], some[1]])
    return P, T, C, st, D, nxt


def part_b():
    orig = [("AND", "A", "B"), ("OR", "B", "C"), ("OR", 0, "C")]
    ok = 0; total = 0; generated = 0; nel = 0
    for obs in itertools.product((None, 0, 1), repeat=3):
        P, T, C, st, hyp, gid, n = build(orig, obs, merge=False)
        fin = run4(P, T, C, st, 30)[-1]
        surv = survivors(fin, hyp)
        useful_ref = {g for g in range(3) if obs[g] is None and
                      len({evaluate(orig, h)[g] for h in surv}) > 1}
        useful_machine = set()
        for g in range(3):
            if obs[g] is not None: continue
            Pp, Tp, Cp, sp, D, nn = probe_network(orig, obs, g, fin, hyp, gid)
            fp = run4(Pp, Tp, Cp, sp, 30)[-1]
            if fp[D] >= 2: useful_machine.add(g)
            nel = max(nel, nn)
        good = useful_machine == useful_ref
        ok += good; total += 1; generated += len(useful_machine)
        if not good:
            print("FAIL", obs, surv, useful_machine, useful_ref)
    print(f"active diagnosis: {ok}/{total} observation patterns; machine-generated useful probes "
          f"agree with reference; {generated} questions generated; probe network <= {nel} elements")
    # demonstration: show a concrete generated question
    obs = (0, None, None)
    P, T, C, st, hyp, gid, n = build(orig, obs, merge=False)
    fin = run4(P, T, C, st, 30)[-1]
    surv = survivors(fin, hyp)
    qs = []
    for g in range(3):
        if obs[g] is not None: continue
        Pp, Tp, Cp, sp, D, nn = probe_network(orig, obs, g, fin, hyp, gid)
        if run4(Pp, Tp, Cp, sp, 30)[-1][D] >= 2: qs.append(g)
    names = [["X", "Y", "Z"][q] for q in qs]
    print(f"  example: observed X=0 -> surviving hypotheses {sorted(surv)}; machine asks to observe {names}")
    return ok == total


if __name__ == "__main__":
    a = part_a(); b = part_b()
    print("PASS: shared diagnosis + machine-generated discriminating observations" if a and b else "FAIL")
    sys.exit(0 if a and b else 1)
