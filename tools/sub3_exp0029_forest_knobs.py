#!/usr/bin/env python3
"""EXP-0029: same parity-CSP task, constraint-object representation.
Nodes = 6 constraints (rows R0..R2, cols C0..C2); unknown cells = allowed
connections (edges); known cells are constants (no edge). Structural preparation
(pattern only, no values/targets): spanning forest of the node graph; every
non-root node owns exactly one tree edge to its parent and keeps flipping it
until its own constraint holds -- the error flows to the parent and vanishes at
the root (the dependent constraint of each component). Same P/T as EXP-0028;
only the placement of roles changes.  Usage: model | compare"""
import random, sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub3_model import N, step
from sub3_exp0028_parity_csp import tables, init, extract, line_errors, solvable, UR0, UC0, UF0, K0


def forest_roles(known):
    """spanning forest of the bipartite graph lines x lines through unknown cells.
    returns role[i][j] in {'R','C',None}: the unknown cell is the knob of its row / column."""
    adj = {}
    for i in range(3):
        for j in range(3):
            if known[i][j] is None:
                adj.setdefault(("R", i), []).append((("C", j), i, j))
                adj.setdefault(("C", j), []).append((("R", i), i, j))
    role = [[None] * 3 for _ in range(3)]
    seen = set()
    for start in [("R", 0), ("R", 1), ("R", 2), ("C", 0), ("C", 1), ("C", 2)]:
        if start in seen:
            continue
        seen.add(start); q = deque([start])
        while q:
            v = q.popleft()
            for (w, i, j) in adj.get(v, []):
                if w in seen:
                    continue
                seen.add(w); q.append(w)
                role[i][j] = "R" if w[0] == "R" else "C"   # w owns the edge to its parent v
    return role


def place(known, values, r, c):
    cells = [0] * 64
    role = forest_roles(known)
    for i in range(3):
        for j in range(3):
            v = values[i][j]
            if known[i][j] is not None:
                cells[(2 * i) * N + 2 * j] = K0 + v
            else:
                cells[(2 * i) * N + 2 * j] = {"R": UR0, "C": UC0, None: UF0}[role[i][j]] + v
            if j < 2:
                t = r[i] if j == 1 else 0
                cells[(2 * i) * N + 2 * j + 1] = 12 if t else 10      # W10 / W00 (target-carrying right wire)
            if i < 2:
                t = c[j] if i == 1 else 0
                cells[(2 * i + 1) * N + 2 * j] = 12 if t else 10
    return cells, role


def run(P, T, cells, gens=40):
    g = 0
    while g < gens:
        nxt = step(P, T, cells)
        if nxt == cells:
            break
        cells = nxt; g += 1
    return cells, g


def model():
    P, T = tables()
    rng = random.Random(29)
    stats = dict(n=0, solvable=0, solved=0, sign_true=0, sign_false=0, kept=0, conn=0, conn_solved=0)
    tmax = 0; tmax_sol = 0
    for bits in range(3 ** 9):
        known = [[None] * 3 for _ in range(3)]
        b = bits
        for i in range(3):
            for j in range(3):
                known[i][j] = None if b % 3 == 0 else b % 3 - 1
                b //= 3
        for _ in range(4):
            values = [[rng.randrange(2) for _ in range(3)] for _ in range(3)]
            r = [rng.randrange(2) for _ in range(3)]; c = [rng.randrange(2) for _ in range(3)]
            if sum(r) % 2 != sum(c) % 2:
                c[0] ^= 1
            x0 = [[known[i][j] if known[i][j] is not None else values[i][j] for j in range(3)] for i in range(3)]
            cells, role = place(known, x0, r, c)
            cells, g = run(P, T, cells)
            x = extract(cells)
            re_, ce_ = line_errors(x, r, c)
            solved = not any(re_) and not any(ce_)
            sol = solvable(known, x0, r, c) is not None
            kept = all(x[i][j] == x0[i][j] for i in range(3) for j in range(3) if known[i][j] is not None)
            connected = all(role[i][j] is not None or known[i][j] is not None for i in range(3) for j in range(3)) or None
            ncomp = sum(1 for _ in components(known))
            stats["n"] += 1; stats["solvable"] += sol; stats["solved"] += solved
            stats["sign_true"] += (not solved) and (not sol); stats["sign_false"] += (not solved) and sol
            stats["kept"] += kept
            if ncomp == 1:
                stats["conn"] += 1; stats["conn_solved"] += solved
            tmax = max(tmax, g)
            if sol: tmax_sol = max(tmax_sol, g)
            assert kept and solved == sol, ("MISMATCH", known, x0, r, c, x, role)
    print(f"instances {stats['n']}: solvable {stats['solvable']}, solved {stats['solved']}, "
          f"sign raised exactly on unsolvable: true {stats['sign_true']}, false {stats['sign_false']}")
    print(f"connected patterns: {stats['conn']} instances, all solved (consistent targets): {stats['conn_solved'] == stats['conn']}")
    print(f"max settle {tmax} gens (solvable {tmax_sol}); knowns never changed: {stats['kept'] == stats['n']}")
    print("PASS: forest-of-constraints representation solves every solvable instance; sign == unsolvable")
    return 0


def components(known):
    adj = {}
    for i in range(3):
        for j in range(3):
            if known[i][j] is None:
                adj.setdefault(("R", i), set()).add(("C", j)); adj.setdefault(("C", j), set()).add(("R", i))
    seen = set(); comps = []
    for s in [("R", 0), ("R", 1), ("R", 2), ("C", 0), ("C", 1), ("C", 2)]:
        if s in seen: continue
        comp = {s}; q = deque([s]); seen.add(s)
        while q:
            v = q.popleft()
            for w in adj.get(v, ()):
                if w not in seen: seen.add(w); comp.add(w); q.append(w)
        comps.append(comp)
    return comps


if __name__ == "__main__":
    sys.exit(model())
