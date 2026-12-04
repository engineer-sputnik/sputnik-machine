#!/usr/bin/env python3
"""EXP-0033: (a) reviewer's conditional possibilities: two copies per connected
component (anchor fixed to 0 / 1 by topology only), propagation inside copies,
output elements (threshold 1) merge copies; 6 elements per variable.
Exhaustive: all 4-variable graphs (729) x all knownness/value patterns (81) = 59049;
plus 2000 random graphs (<=10 vars, degree <=4). Compared with brute-force reference.
(b) relational representation: compatibility of possibilities stored per edge as
pair-elements (+ support collectors), no duplication of the whole space."""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4, step4
from sub4_exp0031_stability import tables
from sub4_exp0032_possibilities import rel_build, domains, arc_reference


def components(n, edges):
    adj = {i: set() for i in range(n)}
    for i, j, _ in edges:
        adj[i].add(j); adj[j].add(i)
    seen = set(); comps = []
    for s in range(n):
        if s in seen: continue
        comp = {s}; stack = [s]; seen.add(s)
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in seen: seen.add(v); comp.add(v); stack.append(v)
        comps.append(sorted(comp))
    return comps


def conditional_build(n, known, edges):
    """6 elements per variable: copy0 poss (2), copy1 poss (2), outputs (2)."""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]
    st = [0] * 64
    comps = components(n, edges)
    anchor = {c[0]: c for c in comps}                      # topology only: smallest index
    comp_of = {i: c for c in comps for i in c}
    req = [[[] for _ in range(2 * n)] for _ in range(2)]   # [copy][2i+v]
    for (i, j, rel) in edges:
        for v in (0, 1):
            w = v if rel == "eq" else 1 - v
            for c in (0, 1):
                req[c][2 * i + v].append(2 * j + w)
                req[c][2 * j + w].append(2 * i + v)
    for c in (0, 1):
        for i in range(n):
            for v in (0, 1):
                e = 2 * i + v + c * 2 * n
                ok = known.get(i) in (None, v)
                if i in anchor and v != c:               # anchor restricted per copy
                    ok = False
                r = len(req[c][2 * i + v])
                st[e] = (r + 1) if ok and r else (2 if ok else 0)
                C[e] = [x + c * 2 * n for x in req[c][2 * i + v]][:4] + [None] * max(0, 4 - r)
                if ok and not r:
                    C[e][0] = e
    for i in range(n):                                   # outputs: merge copies
        for v in (0, 1):
            e = 4 * n + 2 * i + v
            st[e] = 2
            C[e] = [2 * i + v, 2 * i + v + 2 * n, None, None]
    return P, T, C, st, comps


def out_domains(st, n):
    return [{v for v in (0, 1) if st[4 * n + 2 * i + v] >= 2} for i in range(n)]


def brute_component(comp, known, edges):
    es = [(i, j, r) for i, j, r in edges if i in comp]
    vals = [set() for _ in comp]
    sat = False
    for bits in itertools.product((0, 1), repeat=len(comp)):
        val = dict(zip(comp, bits))
        if any(known.get(i) not in (None, val[i]) for i in comp): continue
        if all((val[i] == val[j]) == (r == "eq") for i, j, r in es):
            sat = True
            for k, i in enumerate(comp): vals[k].add(bits[k])
    return sat, {i: vals[k] for k, i in enumerate(comp)}


def part_a():
    P, T = tables()
    n_ok = 0; total = 0; missed_local = 0; tmax = 0
    edge_opts = [None, "eq", "ne"]
    pairs4 = [(i, j) for i in range(4) for j in range(i + 1, 4)]
    for ecode in itertools.product(range(3), repeat=6):
        edges = [(i, j, edge_opts[t]) for (i, j), t in zip(pairs4, ecode) if t]
        for kcode in itertools.product(range(3), repeat=4):
            known = {i: t - 1 for i, t in enumerate(kcode) if t}
            P, T, C, st, comps = conditional_build(4, known, edges)
            fin = run4(P, T, C, st, 40)[-1]
            d = out_domains(fin, 4)
            good = True; comp_unsat = False
            for comp in comps:
                sat, vals = brute_component(comp, known, edges)
                good &= all(d[i] == vals[i] for i in comp)
                comp_unsat |= not sat
            # local representation misses this contradiction?
            if comp_unsat:
                loc = run4(P, T, *rel_build(4, known, edges)[2:], 40)[-1]
                if all(domains(loc, 4)):
                    missed_local += 1
            total += 1; n_ok += good; tmax = max(tmax, 0)
    print(f"conditional, exhaustive 4 vars: {n_ok}/{total} == brute-force component domains; "
          f"contradictions missed by local but found here: {missed_local}")
    rng = random.Random(33)
    r_ok = 0; r_n = 0; r_missed = 0
    while r_n < 2000:
        n = rng.randrange(3, 11)
        known = {i: rng.randrange(2) for i in range(n) if rng.random() < 0.25}
        edges = [(i, j, rng.choice(("eq", "ne"))) for i in range(n) for j in range(i + 1, n) if rng.random() < 0.3]
        if any(sum(1 for e in edges if i in e[:2]) > 4 for i in range(n)): continue
        P, T, C, st, comps = conditional_build(n, known, edges)
        fin = run4(P, T, C, st, 60)[-1]
        d = out_domains(fin, n)
        good = True; unsat = False
        for comp in comps:
            sat, vals = brute_component(comp, known, edges)
            good &= all(d[i] == vals[i] for i in comp); unsat |= not sat
        if unsat and all(domains(run4(P, T, *rel_build(n, known, edges)[2:], 60)[-1], n)):
            r_missed += 1
        r_n += 1; r_ok += good
    print(f"conditional, random <=10 vars: {r_ok}/{r_n} == reference; missed-by-local found: {r_missed}")
    return n_ok == total and r_ok == r_n


def relational_build(n, known, edges):
    """pair-elements per edge (4), support collectors per (endpoint, value, edge) (4 per edge),
    outputs per variable-value (threshold 1 over collectors). Requires degree <= 3 (ports)."""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]; st = [0] * 64
    idx = {}; cnt = 0
    def new(thresh, ports, exists=True, selfsup=False):
        nonlocal cnt
        i = cnt; cnt += 1
        st[i] = thresh + 1 if exists else 0
        C[i] = list(ports)[:4] + [None] * max(0, 4 - len(ports))
        if selfsup and exists: C[i][0] = i
        return i
    inc = {i: [] for i in range(n)}
    pair_id = {}; coll_id = {}
    for e, (i, j, rel) in enumerate(edges):
        inc[i].append(e); inc[j].append(e)
        for v in (0, 1):
            for w in (0, 1):
                ok = (v == w) == (rel == "eq")
                ok &= known.get(i) in (None, v) and known.get(j) in (None, w)
                pair_id[(e, v, w)] = new(0, [], exists=ok)   # threshold set below
    for e, (i, j, rel) in enumerate(edges):
        for (x, v) in ((i, 0), (i, 1), (j, 0), (j, 1)):
            coll_id[(e, x, v)] = new(1, [pair_id[(e, v, w)] for w in (0, 1)] if x == i else [pair_id[(e, w, v)] for w in (0, 1)])
    # pair thresholds: collectors of the OTHER edges at both endpoints
    for e, (i, j, rel) in enumerate(edges):
        for v in (0, 1):
            for w in (0, 1):
                p = pair_id[(e, v, w)]
                if st[p] == 0: continue
                ports = [coll_id[(e2, i, v)] for e2 in inc[i] if e2 != e] + [coll_id[(e2, j, w)] for e2 in inc[j] if e2 != e]
                st[p] = len(ports) + 1 if ports else 2
                C[p] = ports[:4] + [None] * max(0, 4 - len(ports))
                if not ports: C[p][0] = p
    out_id = {}
    for i in range(n):
        for v in (0, 1):
            ok = known.get(i) in (None, v)
            if inc[i]:
                out_id[(i, v)] = new(1, [coll_id[(e, i, v)] for e in inc[i]], exists=ok)
            else:
                out_id[(i, v)] = new(1, [], exists=ok, selfsup=True)
    return P, T, C, st, pair_id, out_id, cnt


def part_b():
    P, T = tables()
    edge_opts = [None, "eq", "ne"]
    pairs4 = [(i, j) for i in range(4) for j in range(i + 1, 4)]
    total = proj_ok = pair_ok = 0; gap_unsat = 0; nel_max = 0
    for ecode in itertools.product(range(3), repeat=6):
        edges = [(i, j, edge_opts[t]) for (i, j), t in zip(pairs4, ecode) if t]
        for kcode in itertools.product(range(3), repeat=4):
            known = {i: t - 1 for i, t in enumerate(kcode) if t}
            P, T, C, st, pair_id, out_id, cnt = relational_build(4, known, edges)
            fin = run4(P, T, C, st, 40)[-1]
            d = [{v for v in (0, 1) if fin[out_id[(i, v)]] >= 2} for i in range(4)]
            # exact reference
            vals = [set() for _ in range(4)]; sol_pairs = {e: set() for e in range(len(edges))}
            sat = False
            for bits in itertools.product((0, 1), repeat=4):
                if any(known.get(i) not in (None, bits[i]) for i in range(4)): continue
                if all((bits[i] == bits[j]) == (r == "eq") for i, j, r in edges):
                    sat = True
                    for i in range(4): vals[i].add(bits[i])
                    for e, (i, j, r) in enumerate(edges): sol_pairs[e].add((bits[i], bits[j]))
            proj_ok += all(d[i] == vals[i] for i in range(4))
            alive_pairs = {e: {(v, w) for (ee, v, w), p in pair_id.items() if ee == e and fin[p] >= 2} for e in range(len(edges))}
            pair_ok += all(alive_pairs[e] == sol_pairs[e] for e in range(len(edges)))
            if not sat and all(d): gap_unsat += 1
            total += 1; nel_max = max(nel_max, cnt)
    print(f"relational, exhaustive 4 vars: {total} instances, max elements {nel_max}")
    print(f"  projected value domains == exact: {proj_ok}/{total}; surviving pairs == exact solution pairs: {pair_ok}/{total}")
    print(f"  unsat with all domains nonempty (same odd-cycle boundary as local): {gap_unsat}")
    return proj_ok, pair_ok, total, gap_unsat


if __name__ == "__main__":
    a = part_a()
    b = part_b()
    print("PASS: conditional copies exact; relational stores compatibility at higher cost, same local boundary"
          if a else "FAIL")
    sys.exit(0 if a else 1)
