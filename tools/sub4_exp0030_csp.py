#!/usr/bin/env python3
"""EXP-0030: S4 (topology as data) -- reviewer's CSP configuration.
6 constraint elements + 9 variable elements wired by C per the task structure;
spanning forest by the unknown mask only. Exhaustive: all 3^9 known patterns x all 64
target vectors (incl. inconsistent global parity) + 10000 random initialisations.
Usage: run | dump"""
import random, sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import step4, run4
from sub3_exp0028_parity_csp import solvable
OUT = Path("artifacts/substrate")

INERT, BORDER, K0, K1, E0, E1 = 0, 1, 2, 3, 4, 5
NR0, NR1 = 8, 10          # non-root, target 0 / 1 (low bit: required parent-edge value)
RT0, RT1 = 12, 14         # root, target 0 / 1 (low bit: residual violation)
P_TXT = """0000 0000 0000 0000
0000 0000 0000 0000
0000 0000 0000 0000
0000 0000 0000 0000
0A00 0000 0000 0000
0A00 0000 0000 0000
0000 0000 0000 0000
0000 0000 0000 0000
0000 0028 0028 0028
0000 0028 0028 0028
0000 0028 0028 0028
0000 0028 0028 0028
0028 0028 0028 0028
0028 0028 0028 0028
0028 0028 0028 0028
0028 0028 0028 0028"""
T_TXT = """0000000000000000
1111111111111111
2222222222222222
3333333333333333
4545454545454545
4545454545454545
6666666666666666
7777777777777777
8998988998898998
8998988998898998
BAABABBAABBABAAB
BAABABBAABBABAAB
CDDCDCCDDCCDCDDC
CDDCDCCDDCCDCDDC
FEEFEFFEEFFEFEEF
FEEFEFFEEFFEFEEF"""


def tables():
    P = [[int(x, 16) for x in row.split()] for row in P_TXT.splitlines()]
    T = [[int(ch, 16) for ch in row.strip()] for row in T_TXT.splitlines()]
    assert len(P) == 16 and all(len(r) == 4 for r in P) and all(len(r) == 16 for r in T)
    return P, T


def forest(known):
    """spanning forest over lines through unknown cells -> (parent_line, edge_cell) per non-root line"""
    adj = {}
    for i in range(3):
        for j in range(3):
            if known[i][j] is None:
                adj.setdefault(("R", i), []).append((("C", j), (i, j)))
                adj.setdefault(("C", j), []).append((("R", i), (i, j)))
    parent = {}; seen = set()
    for s in [("R", 0), ("R", 1), ("R", 2), ("C", 0), ("C", 1), ("C", 2)]:
        if s in seen: continue
        seen.add(s); q = deque([s])
        while q:
            v = q.popleft()
            for w, cell in adj.get(v, []):
                if w in seen: continue
                seen.add(w); parent[w] = (v, cell); q.append(w)
    return parent


def build(known, values, r, c):
    """elements: 0..8 variables (cells), 9..11 rows R0..R2, 12..14 cols C0..C2"""
    P, T = tables()
    cells = [INERT] * 64
    C = [[None] * 4 for _ in range(64)]
    parent = forest(known)
    line_cells = {("R", i): [(i, j) for j in range(3)] for i in range(3)}
    line_cells.update({("C", j): [(i, j) for i in range(3)] for j in range(3)})
    line_idx = {("R", i): 9 + i for i in range(3)}; line_idx.update({("C", j): 12 + j for j in range(3)})
    target = {("R", i): r[i] for i in range(3)}; target.update({("C", j): c[j] for j in range(3)})
    edge_owner = {cell: (w, v) for w, (v, cell) in parent.items()}   # cell -> (child line, parent line)
    for i in range(3):
        for j in range(3):
            cell = (i, j); idx = i * 3 + j
            v = values[i][j]
            if cell in edge_owner:
                child, par = edge_owner[cell]
                cells[idx] = E0 + v
                C[idx] = [line_idx[child], line_idx[par], None, None]     # port0 child, port1 parent
            else:
                cells[idx] = K0 + v                                        # known or non-forest: immutable
    for line, idx in line_idx.items():
        t = target[line]
        cs = line_cells[line]
        if line in parent:
            pcell = parent[line][1]
            others = [x for x in cs if x != pcell]
            C[idx] = [pcell[0] * 3 + pcell[1]] + [x[0] * 3 + x[1] for x in others] + [None]
            cells[idx] = NR1 if t else NR0
        else:
            root = RT1 if t else RT0
            cells[idx] = root
            C[idx] = [x[0] * 3 + x[1] for x in cs] + [None]
    return P, T, C, cells, list(range(15)), parent


def read_values(cells):
    return [[cells[i * 3 + j] & 1 for j in range(3)] for i in range(3)]


def line_ok(x, r, c):
    return all(sum(x[i]) % 2 == r[i] for i in range(3)) and all(sum(x[i][j] for i in range(3)) % 2 == c[j] for j in range(3))


def roots_clean(cells):
    return all(cells[k] & 1 == 0 for k in range(9, 15) if cells[k] >= 12)


def instance(known, values, r, c, gens=40):
    P, T, C, cells, active, parent = build(known, values, r, c)
    hist = run4(P, T, C, cells, gens, active)
    return hist, parent


def run(quick=False):
    rng = random.Random(30)
    n = sol = solved = sign_true = sign_false = 0; tmax = 0; kept = 0
    patterns = range(3 ** 9) if not quick else [rng.randrange(3 ** 9) for _ in range(300)]
    for bits in patterns:
        known = [[None] * 3 for _ in range(3)]; b = bits
        for i in range(3):
            for j in range(3):
                known[i][j] = None if b % 3 == 0 else b % 3 - 1; b //= 3
        for rt in range(8):
            for ct in range(8):
                r = [(rt >> i) & 1 for i in range(3)]; c = [(ct >> j) & 1 for j in range(3)]
                values = [[known[i][j] if known[i][j] is not None else 0 for j in range(3)] for i in range(3)]
                hist, parent = instance(known, values, r, c)
                x = read_values(hist[-1]); s = line_ok(x, r, c)
                ok = solvable(known, values, r, c) is not None
                n += 1; sol += ok; solved += s; tmax = max(tmax, len(hist) - 2)
                clean = roots_clean(hist[-1])
                sign_true += (not clean) and (not s); sign_false += (not clean) and s
                kept += all(x[i][j] == values[i][j] for i in range(3) for j in range(3) if known[i][j] is not None)
                assert s == ok and (clean == s), ("MISMATCH", known, values, r, c, x)
    print(f"{'quick' if quick else 'exhaustive'} {n} instances (3^9 patterns x 64 targets incl. inconsistent): solvable {sol}, solved {solved}; "
          f"root residual == unsolved: true {sign_true}, false {sign_false}; max settle {tmax}; knowns kept {kept == n}")
    n2 = 0; t2 = 0
    for _ in range(1000 if quick else 10000):
        known = [[None if rng.random() < 0.5 else rng.randrange(2) for _ in range(3)] for _ in range(3)]
        values = [[rng.randrange(2) for _ in range(3)] for _ in range(3)]
        r = [rng.randrange(2) for _ in range(3)]; c = [rng.randrange(2) for _ in range(3)]
        hist, parent = instance(known, values, r, c)
        x = read_values(hist[-1]); s = line_ok(x, r, c); ok = solvable(known, values, r, c) is not None
        assert s == ok and roots_clean(hist[-1]) == s; n2 += 1; t2 = max(t2, len(hist) - 2)
    print(f"random initialisations {n2}: all consistent, max settle {t2}")
    P, T = tables()
    (OUT / "p4_csp.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t4_csp.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    print("PASS: reviewer's S4 CSP configuration reproduced")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dump":
        from sub4_exp0030_csp import tables
        P, T = tables()
        for s in range(16):
            print(f"P[{s:X}] = " + " ".join(f"{m:04X}" for m in P[s]) + f"   T[{s:X}] = " + "".join(f"{v:X}" for v in T[s]))
        sys.exit(0)
    sys.exit(run(quick=len(sys.argv) > 1 and sys.argv[1] == "quick"))
