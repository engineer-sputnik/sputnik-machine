#!/usr/bin/env python3
"""EXP-0029 (abstract): constraint-object representation. Nodes = 6 lines; unknown
cells = allowed connections; structural preparation = spanning forest (pattern only).
Dynamics (synchronous, CA-like): every non-root node owns one tree edge and flips
it iff its own constraint is violated; errors flow to the root and vanish there.
Measured: completeness, contradiction sign, convergence. Then the S3 requirement
'line parity readable at any connection cell' is analysed separately."""
import random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sub3_exp0029_forest_knobs import forest_roles, components
from sub3_exp0028_parity_csp import solvable


def parities(x):
    return [sum(x[i]) & 1 for i in range(3)], [sum(x[i][j] for i in range(3)) & 1 for j in range(3)]


def dynamics(known, x, r, c, role, maxg=60):
    knobs = [((i, j), role[i][j]) for i in range(3) for j in range(3) if role[i][j]]
    for g in range(1, maxg + 1):
        pr, pc = parities(x)
        wrong_r = [pr[i] != r[i] for i in range(3)]; wrong_c = [pc[j] != c[j] for j in range(3)]
        flip = [(i, j) for (i, j), r_ in knobs if (wrong_r[i] if r_ == "R" else wrong_c[j])]
        if not flip:
            return x, g - 1
        for (i, j) in flip:
            x[i][j] ^= 1
    return x, maxg


def main():
    rng = random.Random(30)
    n = sol = solved = sign_true = sign_false = 0; tmax = 0; cross = 0
    for bits in range(3 ** 9):
        known = [[None] * 3 for _ in range(3)]
        b = bits
        for i in range(3):
            for j in range(3):
                known[i][j] = None if b % 3 == 0 else b % 3 - 1; b //= 3
        if all(known[i][j] is None for (i, j) in ((0, 1), (1, 1), (2, 1), (1, 0), (1, 2))):
            cross += 1
        role = forest_roles(known)
        for _ in range(4):
            x = [[rng.randrange(2) if known[i][j] is None else known[i][j] for j in range(3)] for i in range(3)]
            r = [rng.randrange(2) for _ in range(3)]; c = [rng.randrange(2) for _ in range(3)]
            if sum(r) % 2 != sum(c) % 2: c[0] ^= 1
            y, g = dynamics(known, [row[:] for row in x], r, c, role)
            pr, pc = parities(y); s = pr == r and pc == c
            ok = solvable(known, x, r, c) is not None
            n += 1; sol += ok; solved += s; sign_true += (not s) and (not ok); sign_false += (not s) and ok
            tmax = max(tmax, g)
            assert all(y[i][j] == x[i][j] for i in range(3) for j in range(3) if known[i][j] is not None)
            assert s == ok, ("MISMATCH", known, x, r, c, y, role)
    print(f"abstract forest: instances {n}, solvable {sol}, solved {solved}; "
          f"sign == unsolvable: true {sign_true}, false {sign_false}; max settle {tmax} gens")
    print(f"known patterns: {3**9}; cross-unknown patterns (EXP-0028 class): {cross} ({100*cross/3**9:.2f}%)")
    print("PASS: constraint-object forest is complete with an exact contradiction sign")
    return 0


if __name__ == "__main__":
    sys.exit(main())
