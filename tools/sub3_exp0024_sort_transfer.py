#!/usr/bin/env python3
"""EXP-0024: evidence of transferring S1 particle motion to S3.
Reviewer's configurations (left / up) are reproduced in the S3 model; the
observed transport property and the behaviour at obstacles are recorded."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import N, step
OUT = Path("artifacts/substrate")


def base():
    return [[0] * 4 for _ in range(16)], [[s] * 16 for s in range(16)]


def left(transcribed_D=False):
    """correct horizontal mask: P[3][L]=0004 (confirmed by reviewer).
    transcribed_D=True reproduces the earlier mis-transcription (kept as record)."""
    P, T = base()
    P[2] = [0, 0, 0, 0x0008]
    P[3] = [0, 0x0004 if transcribed_D else 0, 0 if transcribed_D else 0x0004, 0]
    T[2] = [2] + [3] * 15
    T[3] = [3] + [2] * 15
    return P, T


def up():
    P, T = base()
    P[2] = [0, 0x0008, 0, 0]
    P[3] = [0x0004, 0, 0, 0]
    T[2] = [2] + [3] * 15
    T[3] = [3] + [2] * 15
    return P, T


def field(p3, ones=()):
    cells = [2] * 64
    for i in ones:
        cells[i] = 1
    cells[p3] = 3
    return cells


def ones(cells):
    return [i for i, v in enumerate(cells) if v == 3]


def scenario(P, T, p3, ones_=()):
    """returns (clean_moves_before_stopping_or_dup, final_count_of_3, final positions)"""
    cells = field(p3, ones_)
    moves, prev = 0, p3
    for _ in range(20):
        cells = step(P, T, cells)
        q = ones(cells)
        if len(q) != 1:
            return moves, len(q), q
        if q[0] == prev:
            return moves, 1, q
        moves += 1; prev = q[0]
    return moves, 1, [prev]


def main():
    res = {}
    for name, tab, dr, dc in (("left", left, 0, -1), ("up", up, -1, 0)):
        P, T = tab()
        clean = dup = stop = vanish = 0; total = 0
        for r in range(N):
            for c in range(N):
                if not (0 <= r + dr < N and 0 <= c + dc < N):
                    continue
                p3 = r * N + c
                ahead = (r + dr) * N + (c + dc)
                # (1) free medium: particle moves until the border
                m, k, q = scenario(P, T, p3)
                total += 1
                exp = r if dc == 0 else c          # cells to the border
                clean += (k == 1 and m == exp and q[0] == (p3 - exp * (N if dc == 0 else 1)))
                # (2) obstacle directly ahead: no 3 may appear beyond it
                m, k, q = scenario(P, T, p3, [ahead])
                total += 1
                beyond = all(i >= ahead for i in q)       # movement = decreasing index
                stop += (k == 1 and beyond and q[0] == p3)
                dup += (k > 1 and beyond); vanish += (k == 0)
                # (3) obstacle two cells ahead
                two = (r + 2 * dr) * N + (c + 2 * dc)
                if 0 <= r + 2 * dr < N and 0 <= c + 2 * dc < N:
                    m, k, q = scenario(P, T, p3, [two])
                    total += 1
                    beyond = all(i >= two for i in q)
                    stop += (k == 1 and beyond); dup += (k > 1 and beyond); vanish += (k == 0)
        res[name] = (total, clean, stop, dup, vanish)
        (OUT / f"p3_sort_{name}.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
        (OUT / f"t3_sort_{name}.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
        print(f"{name:5s}: {total} runs | free-medium transport ok={clean}/56 | "
              f"obstacle: stops as one particle={stop}, duplicates (never beyond)={dup}, vanishes={vanish}")
    P, T = left(transcribed_D=True)
    clean = 0
    for r in range(N):
        for c in range(1, N):
            m, k, q = scenario(P, T, r * N + c)
            clean += (k == 1 and m == c and q[0] == r * N)
    print(f"(record) mis-transcribed P[3][D]=0004: free-medium transport ok={clean}/56")
    return 0


if __name__ == "__main__":
    sys.exit(main())
