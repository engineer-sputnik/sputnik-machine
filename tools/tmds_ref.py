#!/usr/bin/env python3
"""Independent TMDS 8b/10b reference model.

Deliberately structured differently from the RTL: it builds the candidate
10-bit symbol per DVI branch rules and updates running disparity by directly
counting ones/zeros of the emitted symbol (no algebraic shortcut).
Generates vectors for the HDL testbench: each line = de ctrl d expected_q (hex).
"""
import random
import sys


def encode_byte(d: int, cnt: int):
    bits = [(d >> i) & 1 for i in range(8)]
    n1 = sum(bits)
    xnor = n1 > 4 or (n1 == 4 and bits[0] == 0)
    qm = [bits[0]]
    for i in range(1, 8):
        x = qm[i - 1] ^ bits[i]
        qm.append(1 - x if xnor else x)
    qm8 = 0 if xnor else 1
    n1q = sum(qm)
    n0q = 8 - n1q
    # build symbol MSB-first: [q9, q8, q7..q0], same orientation as RTL literal
    qm_msb = list(reversed(qm))  # qm[7], ..., qm[0]
    if cnt == 0 or n1q == n0q:
        data = qm_msb if qm8 else [1 - b for b in qm_msb]
        out = [1 - qm8, qm8] + data
    elif (cnt > 0 and n1q > n0q) or (cnt < 0 and n0q > n1q):
        out = [1, qm8] + [1 - b for b in qm_msb]
    else:
        out = [0, qm8] + qm_msb
    q = sum(b << (9 - i) for i, b in enumerate(out))
    cnt += sum(out) - (10 - sum(out))
    return q, cnt


# control symbols, MSB-first literals identical to RTL
CTRL = {0: 0b1101010100, 1: 0b0010101011, 2: 0b0101010100, 3: 0b1010101011}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4096
    rng = random.Random(0x5EED)
    cnt = 0
    lines = []
    cases = [(1, 0, d) for d in range(256)]  # exhaustive bytes first
    cases += [(1, 0, rng.randrange(256)) for _ in range(n - 256 - 64)]
    cases += [(0, c, rng.randrange(256)) for c in range(4) for _ in range(16)]
    for de, c, d in cases:
        if de:
            q, cnt = encode_byte(d, cnt)
        else:
            q = CTRL[c]
        lines.append(f"{de:x} {c:x} {d:02x} {q:03x}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
