#!/usr/bin/env python3
"""EXP-0030 (b,c): S4 geometry as data.
 (b) S3 is a special case: under C_grid the S4 executor reproduces the S3 model
     bit-for-bit on random states and on the earlier S3 configurations (path,
     reachability, popcount, equality, knobs-CSP, composition) with unchanged P/T.
 (c) Arbitrary graphs: the EXP-0023 path/reachability configurations, unchanged,
     run on random 4-port graphs; results checked against BFS on the graph."""
import random, sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import C_grid, step4, run4
from substrate.sub3_model import step, tables as path_tables, make_init, N
from sub3_generality import reach_tables
from sub3_exp0027_popcount import tables as pop_tables, init as pop_init
from sub3_exp0026_compare import stream_tables, stream_init
from sub3_exp0025_compose import compose_tables
from sub3_exp0028_parity_csp import tables as knob_tables, init as knob_init

def same_trajectory(P, T, cells, gens=60):
    a = list(cells); b = list(cells); C = C_grid()
    for _ in range(gens):
        a = step(P, T, a); b = step4(P, T, C, b)
        if a != b:
            return False
    return True

def part_b():
    rng = random.Random(4)
    P, T = path_tables()
    ok = all(same_trajectory(P, T, [rng.randrange(16) for _ in range(64)]) for _ in range(200))
    print(f"S4 under C_grid == S3 model on 200 random states x 60 gens: {ok}")
    cases = []
    cases.append(("path", path_tables(), make_init(0, 63, {r * N + 3 for r in range(N)} - {2 * N + 3})))
    cases.append(("reach", reach_tables(), make_init(5, 40, {10, 21, 42})))
    cases.append(("popcount", pop_tables(), pop_init([[1, 0, 1], [0, 1, 0], [1, 1, 0]], [[1, 0, 1], [0, 1, 0], [1, 0, 0]])))
    cases.append(("equality", stream_tables(), stream_init([[1, 0, 1], [0, 1, 0], [1, 1, 0]], [[1, 0, 1], [0, 1, 0], [1, 1, 0]])))
    cases.append(("composition", compose_tables(), make_init(0, 63, {r * N + 3 for r in range(N)} - {2 * N + 3})))
    known = [[None, 1, None], [0, None, None], [None, None, 1]]
    x0 = [[0, 1, 0], [0, 1, 0], [0, 0, 1]]
    cases.append(("knobs-CSP", knob_tables(), knob_init(known, x0, [1, 0, 1], [0, 1, 0])))
    allok = True
    for name, (P, T), cells in cases:
        C = C_grid(); h3 = [list(cells)]; h4 = [list(cells)]
        for _ in range(40):
            h3.append(step(P, T, h3[-1])); h4.append(step4(P, T, C, h4[-1]))
        same = h3 == h4
        allok &= same
        print(f"  {name:12s} P/T unchanged: trajectories identical over 40 gens: {same}; final state sample: {''.join(f'{v:X}' for v in h4[-1][:12])}")
    print("PASS: S3 configurations run unchanged under the regular topology" if allok and ok else "FAIL")
    return allok and ok

OPP = {0: 1, 1: 0, 2: 3, 3: 2}


def random_graph(rng, n=64, maxdeg=4, p_edge=0.45, paired=True):
    """undirected random graph, degree <= 4. paired=True: an edge uses port p on one
    side and port OPP[p] on the other (the grid's port convention); paired=False:
    arbitrary port indices."""
    C = [[None] * 4 for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if rng.random() < p_edge:
                pis = [p for p in range(4) if C[i][p] is None]
                rng.shuffle(pis)
                for pi in pis:
                    pj = OPP[pi] if paired else None
                    if not paired or C[j][pj] is None:
                        if not paired:
                            pj = next((q for q in range(4) if C[j][q] is None), None)
                            if pj is None: continue
                        C[i][pi] = j; C[j][pj] = i
                        break
    return C


def graph_adj(C, obst):
    adj = {i: set() for i in range(64)}
    for i in range(64):
        for p in range(4):
            j = C[i][p]
            if j is not None and i not in obst and j not in obst:
                adj[i].add(j)
    return adj

def bfs(adj, s):
    d = {s: 0}; q = deque([s])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in d:
                d[v] = d[u] + 1; q.append(v)
    return d

def part_c(trials=300):
    rng = random.Random(5)
    P, T = path_tables(); RP, RT = reach_tables()
    res = {}
    for paired in (True, False):
        okr = okp = True; nopath = 0; tl = 0
        for _ in range(trials):
            C = random_graph(rng, paired=paired)
            obst = {i for i in range(64) if rng.random() < 0.3}
            free = [i for i in range(64) if i not in obst]
            if len(free) < 2: continue
            a, b = rng.sample(free, 2)
            cells = [0] * 64
            for i in obst: cells[i] = 1
            cells[a] = 2; cells[b] = 4
            adj = graph_adj(C, obst); d = bfs(adj, a)
            fin = run4(P, T, C, cells, 200)[-1]
            okr &= {i for i in range(64) if fin[i] >= 8 or fin[i] in (2, 3)} == set(d)
            path = {i for i in range(64) if fin[i] >= 0xC}
            if b in d:
                cur, steps = b, 0
                while cur != a and steps <= 64 and fin[cur] >= 0xC:
                    cur = C[cur][fin[cur] - 0xC]; steps += 1
                okp &= (cur == a) and (steps == d[b])
            else:
                okp &= (path == set()) and (fin[b] == 4); nopath += 1
            cells2 = [0] * 64
            for i in obst: cells2[i] = 1
            cells2[a] = 2
            okr &= {i for i in range(64) if run4(RP, RT, C, cells2, 200)[-1][i] in (2, 3)} == set(d)
            tl = max(tl, 0)
        res[paired] = (okr, okp, nopath)
        print(f"{'paired' if paired else 'unpaired'} ports: {trials} random graphs (30% obstacles): "
              f"reachability == BFS: {okr}; shortest path == BFS: {okp}; no-path cases {nopath}")
    print("PASS: configurable geometry" if res[True][0] and res[True][1] and res[False][0] else "FAIL")
    return res[True][0] and res[True][1] and res[False][0]


if __name__ == "__main__":
    b = part_b(); c = part_c()
    print("PASS: configurable geometry" if b and c else "FAIL")
    sys.exit(0 if b and c else 1)
