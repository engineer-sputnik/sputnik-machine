#!/usr/bin/env python3
"""EXP-0027: equal number of 1-pixels in two 3x3 images, one P/T, model only.
Representation "annihilation": ones of A (PA) slide right along their row,
ones of B (PB) slide left; the sink column K (col 3) cancels PA/PB pairs,
absorbs unpaired ones as typed holds (KA/KB) that walk down the column and
cancel with opposite holds/particles. Output = cell (2,3): K equal, KA/KB unequal.
Usage: model | dump | exhaustive"""
import random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import N, step
OUT = Path("artifacts/substrate")

XD, XC, M, PA, PB, K, KO, KMA, KMB, KA, KB, X, WA, WB, WA2, WB2 = range(16)
PER = {  # state -> perception sets per direction U, D, L, R (sets of neighbour states)
    M:   [set(), set(), {PA}, {PB}],
    PA:  [set(), set(), set(), {M, PB, K, XC}],          # move / annihilate / absorbed / cancelled by XC
    PB:  [set(), set(), {M, PA, K, XD}, set()],
    K:   [{KA, KB}, set(), {PA}, {PB}],                 # particles first (pair -> nothing, one -> hold), else probe above
    KO:  [{KA}, set(), set(), set()],                   # one-step type probe; acceptance is conditional
    KMA: [{KA, X}, set(), set(), set()],
    KMB: [{KB, X}, set(), set(), set()],
    KA:  [{KB}, {KMA, WB}, set(), {PB}],                # announce up / confirm or leave (X) / cancel PB (XD)
    KB:  [{KA}, {KMB, WA}, {PA}, set()],
    WA:  [{KB}, set(), set(), set()],                   # target still there -> wait (WA2); gone -> revert
    WA2: [{X}, set(), set(), set()],                    # confirmed -> die; else keep waiting
    WB:  [{KA}, set(), set(), set()],
    WB2: [{X}, set(), set(), set()],
}


def tables():
    P = [[0] * 4 for _ in range(16)]
    T = [[s] * 16 for s in range(16)]
    for s, sets in PER.items():
        P[s] = [sum(1 << n for n in snd) for snd in sets]
    T[M] = [PA if m == 4 else PB if m == 8 else M for m in range(16)]
    T[PA] = [M if m & 8 else PA for m in range(16)]
    T[PB] = [M if m & 4 else PB for m in range(16)]
    T[K] = [K if (m & 12) == 12 else KA if (m & 4) else KB if (m & 8) else KO if (m & 1) else K for m in range(16)]
    T[KO] = [KMA if m & 1 else KMB for m in range(16)]
    T[KMA] = [KA if m & 1 else K for m in range(16)]
    T[KMB] = [KB if m & 1 else K for m in range(16)]
    T[KA] = [X if (m & 2) else XD if (m & 8) else WA if (m & 1) else KA for m in range(16)]
    T[KB] = [X if (m & 2) else XC if (m & 4) else WB if (m & 1) else KB for m in range(16)]
    T[WA] = [WA2 if m & 1 else KA for m in range(16)]
    T[WA2] = [K if m & 1 else WA for m in range(16)]
    T[WB] = [WB2 if m & 1 else KB for m in range(16)]
    T[WB2] = [K if m & 1 else WB for m in range(16)]
    for s in (X, XC, XD):
        T[s] = [K] * 16
    return P, T


def init(a, b):
    c = [M] * 64                      # inert medium elsewhere
    for i in range(3):
        r = i * N
        for j in range(3):
            c[r + j] = PA if a[i][j] else M
            c[r + 4 + j] = PB if b[i][j] else M
        c[r + 3] = K
    return c


def run(P, T, cells, gens=80):
    hist = [list(cells)]
    for _ in range(gens):
        cells = step(P, T, cells); hist.append(list(cells))
    return hist


def verdict(hist):
    last = hist[-1]
    settled = next((g for g in range(len(hist) - 1, 0, -1) if hist[g - 1] != last), 0)
    return last[2 * N + 3], settled, all(h == last for h in hist[-10:])


def img(bits):
    return [[(bits >> (i * 3 + j)) & 1 for j in range(3)] for i in range(3)]


def check(a, b, P, T):
    ka = sum(map(sum, a)); kb = sum(map(sum, b))
    v, t, stable = verdict(run(P, T, init(a, b)))
    exp = K if ka == kb else (KA if ka > kb else KB)
    return v == exp and stable, t


def model():
    P, T = tables()
    rng = random.Random(27)
    cases = []
    for x in range(512):
        a = img(x)
        cases.append((a, [r[:] for r in a]))
        cases.append((a, img(511 ^ x)))
        for i in range(3):
            for j in range(3):
                m = [r[:] for r in a]; m[i][j] ^= 1; cases.append((a, m))
    # same popcount, different arrangements: exhaustive within each popcount class (sampled)
    byk = {}
    for x in range(512):
        byk.setdefault(bin(x).count("1"), []).append(x)
    for k, xs in byk.items():
        for _ in range(300):
            cases.append((img(rng.choice(xs)), img(rng.choice(xs))))
    for _ in range(4000):
        cases.append((img(rng.randrange(512)), img(rng.randrange(512))))
    bad = 0; tmax = 0
    for a, b in cases:
        ok, t = check(a, b, P, T)
        bad += not ok; tmax = max(tmax, t)
        if not ok and bad <= 3:
            print("FAIL", a, b, verdict(run(P, T, init(a, b))))
    print(f"popcount equality: {len(cases)} pairs, wrong {bad}, max settle {tmax} gens")
    (OUT / "p3_pop.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t3_pop.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    print("PASS: equal popcount recognised with one P/T" if not bad else "FAIL")
    return 0 if not bad else 1


def exhaustive():
    """all 512 x 512 image pairs; only rows 0..2 (24 cells) are active, same P/T semantics.
    Outside left/right/top = border (1); below row 2 = medium (as in the full grid)."""
    P, T = tables()
    nb = []
    for i in range(24):
        r, c = divmod(i, N)
        nb.append([i - N if r > 0 else -1, i + N if r < 2 else -2, i - 1 if c > 0 else -1, i + 1 if c < N - 1 else -1])
    outs = {-1: 1, -2: M}
    def st(cells):
        out = cells[:]
        for i in range(24):
            s = cells[i]
            m = 0
            for d in range(4):
                j = nb[i][d]
                n = outs[j] if j < 0 else cells[j]
                m |= ((P[s][d] >> n) & 1) << d
            out[i] = T[s][m]
        return out
    base = [M] * 24
    for i in range(3):
        base[i * N + 3] = K
    bad = 0; tmax = 0; n = 0
    for x in range(512):
        ca = base[:]
        for i in range(3):
            for j in range(3):
                if (x >> (i * 3 + j)) & 1:
                    ca[i * N + j] = PA
        pcx = bin(x).count("1")
        for y in range(512):
            cells = ca[:]
            for i in range(3):
                for j in range(3):
                    if (y >> (i * 3 + j)) & 1:
                        cells[i * N + 4 + j] = PB
            pcy = bin(y).count("1")
            exp = K if pcx == pcy else (KA if pcx > pcy else KB)
            t = 0
            while t < 60:
                nxt = st(cells)
                if nxt == cells:
                    break
                cells = nxt; t += 1
            n += 1; tmax = max(tmax, t)
            if cells[2 * N + 3] != exp or t >= 60:
                bad += 1
                if bad <= 3: print("FAIL", x, y, cells[2 * N + 3], exp)
    print(f"exhaustive: {n} pairs, wrong {bad}, max settle {tmax}")
    return 0 if not bad else 1


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "model"
    if mode == "dump":
        P, T = tables()
        for s in range(16):
            if any(P[s]) or any(v != s for v in T[s]):
                print(f"P[{s:X}] = " + " ".join(f"{m:04X}" for m in P[s]) + f"   T[{s:X}] = " + "".join(f"{v:X}" for v in T[s]))
        sys.exit(0)
    sys.exit(model() if mode == "model" else exhaustive())
