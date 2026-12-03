#!/usr/bin/env python3
"""EXP-0026: recognise equality of two 3x3 binary images inside S3, one P/T.
Representation "facing streams": per image row i (grid row i): A[i][0..2] as a
rail shifting right (cols 0..2), a static counting comparator (col 3),
B[i][2..1..0] + filler as a rail shifting left (cols 4..7). The comparator
reads both neighbours in one generation (2 perception bits = the equality
truth table), counts 3 pairs, then freezes; X (unequal) infects comparators.
Representation "interleaved" (alignment removed by placement) is kept as a
cross-check.  Usage: model | dump | physical"""
import json, random, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub3_model import N, step
OUT = Path("artifacts/substrate")

A0, A1, B0, B1 = 4, 5, 2, 3          # pixel rails: 0-pixel / 1-pixel
M0, M1, M2, EQ = 6, 7, 8, 9          # comparator: equal-so-far, counting; EQ = final EQUAL
X = 10                               # UNEQUAL (stable, infects)


def stream_tables():
    P = [[0] * 4 for _ in range(16)]
    T = [[s] * 16 for s in range(16)]
    P[A0] = [0, 0, 1 << A1, 0]; T[A0][4] = A1          # A rail: copy left = flip if left differs
    P[A1] = [0, 0, 1 << A0, 0]; T[A1][4] = A0
    P[B0] = [0, 0, 0, 1 << B1]; T[B0][8] = B1          # B rail: copy right
    P[B1] = [0, 0, 0, 1 << B0]; T[B1][8] = B0
    for k, m in enumerate((M0, M1, M2, EQ)):
        P[m] = [1 << X, 1 << X, 1 << A0, 1 << B0]       # U,D: X;  L: A==0;  R: B==0
        for mask in range(16):
            if mask & 3:            T[m][mask] = X       # infected from another comparator
            elif k == 3:            T[m][mask] = EQ      # frozen: values ignored
            else:                   T[m][mask] = X if (mask & 12) in (4, 8) else (M0, M1, M2, EQ)[k + 1]
    return P, T


def stream_init(imgA, imgB):
    c = [0] * 64
    for i in range(3):
        r = i * N
        for j in range(3):
            c[r + j] = A1 if imgA[i][j] else A0
            c[r + 6 - j] = B1 if imgB[i][j] else B0   # B mirrored: pixel 2 first (col 4)
        c[r + 3] = M0
        c[r + 7] = B0                                  # filler behind B
    return c


def interleave_tables():
    P = [[0] * 4 for _ in range(16)]
    T = [[s] * 16 for s in range(16)]
    P[A0] = [0, 0, 0, 1 << B0]; T[A0][8] = 8; T[A0][0] = X   # A cell compares with B on its right
    P[A1] = [0, 0, 0, 1 << B1]; T[A1][8] = 8; T[A1][0] = X
    for w in (6, 8):                                    # wire / match: infected by X
        P[w] = [1 << X] * 4; T[w] = [w] + [X] * 15
    return P, T


def interleave_init(imgA, imgB):
    c = [0] * 64
    for i in range(3):
        for j in range(3):
            c[i * N + 2 * j] = A1 if imgA[i][j] else A0
            c[i * N + 2 * j + 1] = B1 if imgB[i][j] else B0
        for j in range(6):
            c[3 * N + j] = 6
    return c


def run(P, T, cells, gens):
    hist = [list(cells)]
    for _ in range(gens):
        cells = step(P, T, cells); hist.append(list(cells))
    return hist


def rnd_image(rng):
    return [[rng.random() < 0.5 for _ in range(3)] for _ in range(3)]


def model():
    rng = random.Random(26)
    # --- facing streams: exhaustive at image-row level (comparators are independent
    #     rows; infection only turns EQ into X), full-grid step, 6 generations
    P, T = stream_tables()
    bad = 0; total = 0
    for ra in range(8):
        for rb in range(8):
            A = [[(ra >> j) & 1 for j in range(3)]] * 3
            B = [[(rb >> j) & 1 for j in range(3)]] * 3
            h = run(P, T, stream_init(A, B), 6)
            got = [h[-1][i * N + 3] for i in range(3)]
            exp = EQ if ra == rb else X
            total += 1
            bad += any(g != exp for g in got)
    print(f"facing streams: row pairs {total}, wrong {bad}")
    # --- image level: self, complement, every single-pixel difference, random
    cases = []
    for v in range(512):
        img = [[(v >> (i * 3 + j)) & 1 for j in range(3)] for i in range(3)]
        cases.append((img, [row[:] for row in img], True))
        cases.append((img, [[1 - b for b in row] for row in img], False))
        for i in range(3):
            for j in range(3):
                m = [row[:] for row in img]; m[i][j] ^= 1
                cases.append((img, m, False))
    for _ in range(3000):
        a, b = rnd_image(rng), rnd_image(rng)
        cases.append((a, b, a == b))
    bad = 0
    for a, b, exp in cases:
        h = run(P, T, stream_init(a, b), 8)
        got = {h[-1][i * N + 3] for i in range(3)}
        stable = h[-1] == h[-2]
        bad += not (got == {EQ if exp else X} and stable)
    print(f"facing streams: image pairs {len(cases)}, wrong {bad}")
    ok1 = bad == 0
    # --- interleaved cross-check
    P2, T2 = interleave_tables()
    bad = 0
    for a, b, exp in cases[:1200]:
        h = run(P2, T2, interleave_init(a, b), 16)
        got = h[-1][0]
        bad += not (got == (8 if exp else X) and h[-1] == h[-2])
    print(f"interleaved: image pairs {min(1200, len(cases))}, wrong {bad}")
    ok2 = bad == 0
    print("PASS: equality recognised with one P/T" if ok1 and ok2 else "FAIL")
    return 0 if ok1 and ok2 else 1


def dump():
    P, T = stream_tables()
    for s in range(16):
        if any(P[s]) or any(v != s for v in T[s]):
            print(f"P[{s:X}] = " + " ".join(f"{m:04X}" for m in P[s]) + f"   T[{s:X}] = " + "".join(f"{v:X}" for v in T[s]))


def physical():
    from sub3_freeze_check import freeze_and_read
    P, T = stream_tables()
    (OUT / "p3_cmp.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t3_cmp.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    img = [[1, 0, 1], [0, 1, 0], [1, 1, 0]]
    diff = [row[:] for row in img]; diff[2][0] ^= 1          # a0 vs b0: the last-compared pair
    ok = True
    for name, b, exp in (("equal", img, EQ), ("one_pixel", diff, X)):
        cells = stream_init(img, b)
        h = run(P, T, cells, 20)
        (OUT / "p3.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
        (OUT / "t3.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
        (OUT / "init3.mem").write_text("\n".join(f"{v:x}" for v in cells) + "\n")
        (OUT / "speed.mem").write_text(f"{8100000:06x}\n")      # 0.3 s per generation
        for stop in (12, 20):
            g, hw = freeze_and_read(stop)
            same = hw == h[stop]
            ok &= same and g == stop
            print(f"{name:10s} stop={stop} gen={g} comparators={[hw[i*N+3] for i in range(3)]} state==model:{same}")
    # restore the reviewed path configuration on disk
    subprocess.run(["python3", "tools/sub3_exp0023.py"], check=True, capture_output=True)
    subprocess.run(["python3", "tools/sub3_prepare.py", str(OUT / "case3_wall.json")], check=True, capture_output=True)
    print("PASS: physical equality recognition" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "model"
    sys.exit(model() if mode == "model" else dump() if mode == "dump" else physical())
