#!/usr/bin/env python3
"""EXP-0032: computation by elimination of possibilities on the unchanged stability P/T.
(a) reviewer's 4-bit adder with carry-in: dual-rail bits (possibilities 0/1), MAJ/ANY/ALL/MIX/SUM
    per value; 58 elements; all 512 input combinations.
(b) constraint propagation between ambiguous values (equality / inequality):
    determination, preserved ambiguity, contradiction; boundary: local (arc) consistency
    vs global satisfiability (odd inequality cycles)."""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import step4, run4
from sub4_exp0031_stability import tables


def adder_build(a, b, cin):
    """elements: inputs A_k[v], B_k[v] (8+8), Cin[v] (2) = 18; per bit MAJ/ANY/ALL/MIX/SUM x2 = 40"""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]
    st = [0] * 64
    idx = {}; n = 0
    def new(name, thresh, ports, exists=True):
        nonlocal n
        i = n; n += 1; idx[name] = i
        st[i] = thresh + 1 if exists else 0
        C[i] = list(ports) + [None] * (4 - len(ports))
        return i
    carry = []
    for v in (0, 1):
        i = new(f"Cin{v}", 1, [], exists=(cin == v))
        C[i][0] = i                                   # self-support
        carry.append(i)
    cin_pair = tuple(carry)
    for k in range(4):
        ap, bp = [], []
        for v in (0, 1):
            i = new(f"A{k}_{v}", 1, [], exists=((a >> k) & 1 == v))
            C[i][0] = i; ap.append(i)
            j = new(f"B{k}_{v}", 1, [], exists=((b >> k) & 1 == v))
            C[j][0] = j; bp.append(j)
        maj, any_, all_, mix, summ = [], [], [], [], []
        for v in (0, 1):
            ins = [ap[v], bp[v], cin_pair[v]]
            maj.append(new(f"MAJ{k}_{v}", 2, ins))
            any_.append(new(f"ANY{k}_{v}", 1, ins))
            all_.append(new(f"ALL{k}_{v}", 3, ins))
        for v in (0, 1):
            mix.append(new(f"MIX{k}_{v}", 2, [any_[v], maj[1 - v]]))
        for v in (0, 1):
            summ.append(new(f"SUM{k}_{v}", 1, [all_[v], mix[v]]))
        cin_pair = tuple(maj)
    return P, T, C, st, idx, n


def pair_value(st, idx, name):
    v = [x for x in (0, 1) if st[idx[f"{name}_{x}"]] >= 2]
    return v[0] if len(v) == 1 else None


def part_a():
    ok = 0; tmax = 0; nel = 0
    for a in range(16):
        for b in range(16):
            for cin in (0, 1):
                P, T, C, st, idx, n = adder_build(a, b, cin)
                h = run4(P, T, C, st, 40)
                fin = h[-1]
                s = a + b + cin
                good = all(pair_value(fin, idx, f"SUM{k}") == (s >> k) & 1 for k in range(4))
                good &= pair_value(fin, idx, "MAJ3") == (s >> 4) & 1
                ok += good; tmax = max(tmax, len(h) - 2); nel = n
    print(f"adder: {ok}/512 combinations correct (sum bits + carry-out), {nel} elements, max settle {tmax} gens")
    return ok == 512


# ---------------------------------------------------------------- (b) relations
def rel_build(n, known, edges):
    """variable i: elements 2i (value 0), 2i+1 (value 1). edges: (i, j, 'eq'|'ne').
    possibility x_v needs, per constraint, the counterpart possibility; threshold = degree."""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]
    st = [0] * 64
    req = [[] for _ in range(2 * n)]
    for (i, j, rel) in edges:
        for v in (0, 1):
            w = v if rel == "eq" else 1 - v
            req[2 * i + v].append(2 * j + w)
            req[2 * j + w].append(2 * i + v)
    for i in range(n):
        for v in (0, 1):
            e = 2 * i + v
            exists = known.get(i) in (None, v)
            st[e] = (len(req[e]) + 1) if exists and req[e] else (2 if exists else 0)
            C[e] = req[e][:4] + [None] * (4 - len(req[e]))
            if exists and not req[e]:
                C[e][0] = e                                # isolated known/unknown: self-support
    return P, T, C, st


def domains(st, n):
    return [{v for v in (0, 1) if st[2 * i + v] >= 2} for i in range(n)]


def arc_reference(n, known, edges):
    dom = [{0, 1} if known.get(i) is None else {known[i]} for i in range(n)]
    while True:
        nd = [set(d) for d in dom]
        for (i, j, rel) in edges:
            for v in list(nd[i]):
                w = v if rel == "eq" else 1 - v
                if w not in nd[j]: nd[i].discard(v)
            for v in list(nd[j]):
                w = v if rel == "eq" else 1 - v
                if w not in nd[i]: nd[j].discard(v)
        if nd == dom: return dom
        dom = nd


def globally_sat(n, known, edges):
    free = [i for i in range(n) if i not in known]
    for bits in itertools.product((0, 1), repeat=len(free)):
        val = dict(known); val.update(zip(free, bits))
        if all((val[i] == val[j]) == (rel == "eq") for i, j, rel in edges):
            return True
    return False


def part_b():
    P, T = tables()
    demos = []
    # determination through a chain: x0=0 known, eq/ne chain
    n = 5; known = {0: 0}; edges = [(0, 1, "eq"), (1, 2, "ne"), (2, 3, "eq"), (3, 4, "ne")]
    fin = run4(P, T, *rel_build(n, known, edges)[2:], 40)[-1]
    demos.append(("determination along eq/ne chain", domains(fin, n) == [{0}, {0}, {1}, {1}, {0}]))
    # ambiguity preserved: two unknowns, equality
    fin = run4(P, T, *rel_build(2, {}, [(0, 1, "eq")])[2:], 40)[-1]
    demos.append(("ambiguity preserved (unknown eq unknown)", domains(fin, 2) == [{0, 1}, {0, 1}]))
    # contradiction: known 0 eq known 1
    fin = run4(P, T, *rel_build(2, {0: 0, 1: 1}, [(0, 1, "eq")])[2:], 40)[-1]
    demos.append(("contradiction: empty domains", domains(fin, 2) == [set(), set()]))
    # boundary: odd inequality cycle -- locally consistent, globally unsatisfiable
    fin = run4(P, T, *rel_build(3, {}, [(0, 1, "ne"), (1, 2, "ne"), (2, 0, "ne")])[2:], 40)[-1]
    d = domains(fin, 3)
    demos.append(("odd ne-cycle: all possibilities survive (local consistency)", d == [{0, 1}] * 3))
    demos.append(("odd ne-cycle: globally UNSAT (brute force)", not globally_sat(3, {}, [(0, 1, "ne"), (1, 2, "ne"), (2, 0, "ne")])))
    # even cycle: satisfiable, ambiguity preserved
    fin = run4(P, T, *rel_build(4, {}, [(0, 1, "ne"), (1, 2, "ne"), (2, 3, "ne"), (3, 0, "ne")])[2:], 40)[-1]
    demos.append(("even ne-cycle: ambiguity preserved, SAT", domains(fin, 4) == [{0, 1}] * 4 and globally_sat(4, {}, [(0, 1, "ne"), (1, 2, "ne"), (2, 3, "ne"), (3, 0, "ne")])))
    for name, ok in demos:
        print(f"  {name:62s}: {'PASS' if ok else 'FAIL'}")
    # random graphs: survivors == arc consistency; measure local-vs-global gap
    rng = random.Random(32)
    n_inst = arc_ok = local_nonsat = sat_empty = 0; sol_subset = 0; tmax = 0
    for _ in range(600):
        n = rng.randrange(3, 11)
        known = {i: rng.randrange(2) for i in range(n) if rng.random() < 0.25}
        edges = []
        for i in range(n):
            for j in range(i + 1, n):
                if rng.random() < 0.3:
                    edges.append((i, j, rng.choice(("eq", "ne"))))
        if any(len([1 for e in edges if i in e[:2]]) > 4 for i in range(n)):
            continue
        P, T, C, st = rel_build(n, known, edges)
        h = run4(P, T, C, st, 60); fin = h[-1]
        d = domains(fin, n); ref = arc_reference(n, known, edges)
        arc_ok += d == ref
        sat = globally_sat(n, known, edges)
        local = all(d)                       # no empty domain
        n_inst += 1; tmax = max(tmax, len(h) - 2)
        local_nonsat += local and not sat
        sat_empty += sat and not local
        if sat:
            # every solution's values must survive
            free = [i for i in range(n) if i not in known]
            good = True
            for bits in itertools.product((0, 1), repeat=len(free)):
                val = dict(known); val.update(zip(free, bits))
                if all((val[i] == val[j]) == (rel == "eq") for i, j, rel in edges):
                    good &= all(val[i] in d[i] for i in range(n))
            sol_subset += good
    print(f"random graphs: {n_inst} instances; survivors == arc-consistency reference: {arc_ok}/{n_inst}; "
          f"max settle {tmax}")
    print(f"  locally consistent but globally UNSAT: {local_nonsat}; SAT with empty domain: {sat_empty}; "
          f"all solution values survive: {sol_subset}")
    ok = all(o for _, o in demos) and arc_ok == n_inst and sat_empty == 0
    print("PASS: possibilities + elimination; boundary = arc consistency, not global consistency" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    a = part_a(); b = part_b()
    sys.exit(0 if a and b else 1)
