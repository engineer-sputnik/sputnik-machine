#!/usr/bin/env python3
"""EXP-0028: filling unknowns of a 3x3 binary matrix under row/column parity targets.
Representation "knobs on the cross": 5x5 interleaved block (data at (2i,2j), wires
between). A wire outputs (pair parity XOR target) of its two data neighbours every
generation; a line's middle cell therefore sees the whole-line parity error as
L xor R xor own (rows) / U xor D xor own (columns). Unknown middle cells are knobs:
row knobs (0,1),(2,1),(1,1) flip iff their ROW is wrong; column knobs (1,0),(1,2)
flip iff their COLUMN is wrong; corners never change; known cells never change.
Roles are positional (data), not derived from the known pattern.
Usage: model | dump"""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import N, step
OUT = Path("artifacts/substrate")

INERT, BORDER, K0, K1, UR0, UR1, UC0, UC1, UF0, UF1, W00, W01, W10, W11 = range(14)

ONES = {K1, UR1, UC1, UF1}       # data cells with value 1
OUT1 = {W01, W11}                # wires whose output bit is 1
ROLE = {(0, 1): "R", (1, 1): "R", (2, 1): "R", (1, 0): "C", (1, 2): "C"}


def tables():
    P = [[0] * 4 for _ in range(16)]
    T = [[s] * 16 for s in range(16)]
    for w in (W00, W01, W10, W11):
        P[w] = [sum(1 << s for s in ONES)] * 4          # any direction: data value 1?
        tgt = 1 if w in (W10, W11) else 0
        for m in range(16):
            odd = bin(m).count("1") & 1
            T[w][m] = (W11 if tgt else W01) if odd ^ tgt else (W10 if tgt else W00)
    for r in (UR0, UR1, UC0, UC1):
        P[r] = [0] * 4
    for r in (UR0, UR1):
        P[r][2] = P[r][3] = sum(1 << s for s in OUT1)   # L, R: wire output
    for r in (UC0, UC1):
        P[r][0] = P[r][1] = sum(1 << s for s in OUT1)   # U, D: wire output
    for m in range(16):
        lr = ((m >> 2) & 1) ^ ((m >> 3) & 1)
        ud = (m & 1) ^ ((m >> 1) & 1)
        T[UR0][m] = UR1 if lr else UR0                  # own 0: wrong iff L^R
        T[UR1][m] = UR0 if not lr else UR1              # own 1: wrong iff not L^R
        T[UC0][m] = UC1 if ud else UC0
        T[UC1][m] = UC0 if not ud else UC1
    return P, T


def init(known, values, r, c):
    """known[i][j] in {0,1,None}; values: current 3x3 (for unknowns: start values)"""
    cells = [INERT] * 64
    for i in range(3):
        for j in range(3):
            v = values[i][j]
            role = ROLE.get((i, j))
            if known[i][j] is None:
                cells[(2 * i) * N + 2 * j] = {"R": UR0, "C": UC0}.get(role, UF0) + v
            else:
                cells[(2 * i) * N + 2 * j] = K0 + v
            if j < 2:
                t = r[i] if j == 1 else 0
                cells[(2 * i) * N + 2 * j + 1] = W10 if t else W00
            if i < 2:
                t = c[j] if i == 1 else 0
                cells[(2 * i + 1) * N + 2 * j] = W10 if t else W00
    return cells


def extract(cells):
    return [[cells[(2 * i) * N + 2 * j] & 1 for j in range(3)] for i in range(3)]


def run(P, T, cells, gens=12):
    for _ in range(gens):
        nxt = step(P, T, cells)
        if nxt == cells:
            break
        cells = nxt
    return cells


def line_errors(x, r, c):
    return ([sum(x[i]) & 1 ^ r[i] for i in range(3)], [sum(x[i][j] for i in range(3)) & 1 ^ c[j] for j in range(3)])


def solvable(known, values, r, c):
    """GF(2): is there an assignment of unknowns? returns a solution or None"""
    unk = [(i, j) for i in range(3) for j in range(3) if known[i][j] is None]
    idx = {p: k for k, p in enumerate(unk)}
    rows = []
    for i in range(3):        # row equations
        row = [0] * (len(unk) + 1)
        for j in range(3):
            if (i, j) in idx: row[idx[(i, j)]] = 1
            else: row[-1] ^= values[i][j]
        row[-1] ^= r[i]; rows.append(row)
    for j in range(3):
        row = [0] * (len(unk) + 1)
        for i in range(3):
            if (i, j) in idx: row[idx[(i, j)]] = 1
            else: row[-1] ^= values[i][j]
        row[-1] ^= c[j]; rows.append(row)
    # elimination
    n = len(unk); piv = []
    rr = 0
    for col in range(n):
        p = next((k for k in range(rr, len(rows)) if rows[k][col]), None)
        if p is None: continue
        rows[rr], rows[p] = rows[p], rows[rr]
        for k in range(len(rows)):
            if k != rr and rows[k][col]:
                rows[k] = [a ^ b for a, b in zip(rows[k], rows[rr])]
        piv.append(col); rr += 1
    if any(all(v == 0 for v in row[:n]) and row[-1] for row in rows):
        return None
    sol = [0] * n
    for k, col in enumerate(piv):
        sol[col] = rows[k][-1]
    x = [row[:] for row in values]
    for p, k in idx.items():
        x[p[0]][p[1]] = sol[k]
    return x


def model():
    P, T = tables()
    rng = random.Random(28)
    stats = {"solvable": 0, "solved": 0, "unsolvable": 0, "sign_ok": 0, "knowns": 0}
    by_knobs = {"all knobs unknown": [0, 0], "some knob known": [0, 0]}   # [solvable, solved]
    tmax = 0
    cases = []
    # exhaustive known patterns; for each: 6 random (values, targets) instances
    for bits in range(3 ** 9):
        known = [[None] * 3 for _ in range(3)]
        b = bits
        for i in range(3):
            for j in range(3):
                known[i][j] = None if b % 3 == 0 else b % 3 - 1
                b //= 3
        for _ in range(6):
            values = [[rng.randrange(2) for _ in range(3)] for _ in range(3)]
            r = [rng.randrange(2) for _ in range(3)]; c = [rng.randrange(2) for _ in range(3)]
            if sum(r) % 2 != sum(c) % 2:
                c[0] ^= 1
            cases.append((known, values, r, c))
    for known, values, r, c in cases:
        x0 = [[known[i][j] if known[i][j] is not None else values[i][j] for j in range(3)] for i in range(3)]
        cells = run(P, T, init(known, x0, r, c))
        x = extract(cells)
        re_, ce_ = line_errors(x, r, c)
        solved = not any(re_) and not any(ce_)
        kept = all(x[i][j] == x0[i][j] for i in range(3) for j in range(3) if known[i][j] is not None)
        sol = solvable(known, x0, r, c) is not None
        key = "all knobs unknown" if all(known[i][j] is None for (i, j) in ROLE) else "some knob known"
        by_knobs[key][0] += sol; by_knobs[key][1] += solved
        stats["solvable"] += sol; stats["solved"] += solved and sol; stats["unsolvable"] += not sol
        stats["sign_ok"] += (solved == sol) and kept          # wrong line at rest <=> not solved
        assert kept
    # exhaustive: all knobs unknown; corners fixed at any of 16 value patterns; all 32 consistent targets
    ex = 0; ex_ok = 0; ex_t = 0
    for cv in range(16):
        known = [[None] * 3 for _ in range(3)]
        for (i, j) in ((0, 0), (0, 2), (2, 0), (2, 2)):
            known[i][j] = (cv >> ((i // 2) * 2 + j // 2)) & 1
        for rt in range(8):
            for ct in range(8):
                r = [(rt >> i) & 1 for i in range(3)]; c = [(ct >> j) & 1 for j in range(3)]
                if sum(r) % 2 != sum(c) % 2:
                    continue
                x0 = [[0] * 3 for _ in range(3)]
                for i in range(3):
                    for j in range(3):
                        if known[i][j] is not None: x0[i][j] = known[i][j]
                cells0 = init(known, x0, r, c); cells = cells0; g = 0
                while g < 20:
                    nxt = step(P, T, cells)
                    if nxt == cells: break
                    cells = nxt; g += 1
                re_, ce_ = line_errors(extract(cells), r, c)
                ex += 1; ex_ok += not any(re_) and not any(ce_); ex_t = max(ex_t, g)
    print(f"exhaustive knobs-unknown: {ex} instances (16 corner patterns x 32 targets), solved {ex_ok}, max settle {ex_t} gens")
    n = len(cases)
    print(f"instances {n}: solvable {stats['solvable']}, solved {stats['solved']}, "
          f"unsolvable {stats['unsolvable']}, verdict-consistent {stats['sign_ok']}")
    for k, (s, sv) in by_knobs.items():
        print(f"  {k:19s}: solvable {s:6d}, solved {sv:6d}  ({100*sv/s:.2f}%)")
    (OUT / "p3_csp.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t3_csp.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    print("PASS: knob representation solves every solvable instance with unknown knobs"
          if by_knobs["all knobs unknown"][0] == by_knobs["all knobs unknown"][1] else "FAIL")
    return 0 if by_knobs["all knobs unknown"][0] == by_knobs["all knobs unknown"][1] else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "dump":
        P, T = tables()
        for s in range(16):
            if any(P[s]) or any(v != s for v in T[s]):
                print(f"P[{s:X}] = " + " ".join(f"{m:04X}" for m in P[s]) + f"   T[{s:X}] = " + "".join(f"{v:X}" for v in T[s]))
        sys.exit(0)
    sys.exit(model())
