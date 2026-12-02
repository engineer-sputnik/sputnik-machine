#!/usr/bin/env python3
"""EXP-0017: the reviewer's 18-entry sorting table, and 4+4-bit addition.

Part 1 reconstructs the reviewer's compact configuration from its written
form and verifies it independently.

Part 2 uses my own choice of representation for addition: operands are unary
blocks, so the sum is the length of the single block the substrate produces.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config, step                     # noqa: E402

OUT = Path("artifacts/substrate")
NCELL = 64
INACTIVE, ZERO, ONE = 0, 2, 3

# Reviewer's compact table, verbatim:
#   000223333
#   000223222
#   000223333
# Rows: left neighbour in order 0, 2, 3. Columns: self in order 0, 2, 3,
# right in order 0, 2, 3. All other addresses stay 0.
REVIEWER_ROWS = ["000223333", "000223222", "000223333"]
ALPHABET = [INACTIVE, ZERO, ONE]


def reviewer_table():
    t = [0] * 4096
    for row, left in enumerate(ALPHABET):
        for i in range(9):
            self_, right = ALPHABET[i // 3], ALPHABET[i % 3]
            t[(left << 8) | (self_ << 4) | right] = int(REVIEWER_ROWS[row][i])
    return t


def sorted_ok(bits):
    k = sum(bits)
    return bits == [1] * k + [0] * (len(bits) - k)


def run_bits(cfg, window, start=0, gens=200):
    cells = list(cfg.init)
    for g in range(1, gens + 1):
        cells = step(cfg, cells)
        cur = [1 if cells[start + i] == ONE else 0 for i in range(window)]
        if sorted_ok(cur):
            before = list(cur)
            ok = True
            for _ in range(24):
                cells = step(cfg, cells)
                if [1 if cells[start + i] == ONE else 0
                        for i in range(window)] != before:
                    ok = False
                    break
            if ok:
                return g, before
    return None, None


def sort_config(bits, window, start=0):
    cells = [INACTIVE] * NCELL
    for i in range(window):
        cells[start + i] = ONE if bits[i] else ZERO
    return Config(tuple(reviewer_table()), tuple(cells), 4_500_000,
                  (0, 1, 2, 3, 4))


def verify_reviewer():
    print("== part 1: reviewer's 18-entry table, reconstructed from its text ==")
    print("   nonzero addresses:",
          sum(1 for v in reviewer_table() if v))
    ok = 0
    worst = 0
    for k in range(256):
        bits = [(k >> i) & 1 for i in range(8)]
        g, _ = run_bits(sort_config(bits, 8), 8)
        if g:
            ok += 1
            worst = max(worst, g)
    print(f"   256 inputs: {ok}/256 sorted, slowest {worst} generations")
    extra = 0
    total_extra = 0
    for w in (1, 3, 7, 16, 31, 63):
        pats = [[(k >> i) & 1 for i in range(w)] for k in range(min(1 << w, 65))]
        good = 0
        for bits in pats:
            g, _ = run_bits(sort_config(bits, w), w)
            good += 1 if g else 0
        extra += good
        total_extra += len(pats)
        print(f"   length {w:2d}: {good}/{len(pats)} sorted")
    print(f"   extra tests: {extra}/{total_extra}")
    return ok == 256, {"reviewer_256": ok, "reviewer_extra": [extra, total_extra]}


# ---------------- part 2: addition with a unary representation --------------
WIN = 40              # cells 0..39 active; operands in 0..15 and 16..31


def add_config(a, b):
    """Operands as unary blocks; the substrate's sorting merges them."""
    cells = [INACTIVE] * NCELL
    for i in range(WIN):
        cells[i] = ZERO
    for i in range(a):
        cells[i] = ONE
    for i in range(b):
        cells[16 + i] = ONE
    return Config(tuple(reviewer_table()), tuple(cells), 4_500_000,
                  (0, 1, 2, 3, 4))


def verify_addition():
    print("\n== part 2: 4+4 bit addition, unary representation ==")
    ok = 0
    worst = 0
    count_ok = 0
    for a in range(16):
        for b in range(16):
            cfg = add_config(a, b)
            cells = list(cfg.init)
            settled = None
            for g in range(1, 200):
                cells = step(cfg, cells)
                bits = [1 if cells[i] == ONE else 0 for i in range(WIN)]
                if sum(bits) != a + b:
                    count_ok -= 1        # count must never change
                if sorted_ok(bits):
                    if settled is None:
                        settled = g
                    before = bits
                    stable = True
                    for _ in range(16):
                        cells = step(cfg, cells)
                        if [1 if cells[i] == ONE else 0
                                for i in range(WIN)] != before:
                            stable = False
                            break
                    if stable and sum(bits) == a + b:
                        ok += 1
                        worst = max(worst, settled)
                    break
    print(f"   all 256 operand pairs: {ok}/256 correct sums, "
          f"slowest {worst} generations")
    print(f"   count preserved at every step: {count_ok == 0}")
    return ok == 256 and count_ok == 0


def main():
    ok_sort, rep = verify_reviewer()
    ok_add = verify_addition()
    # store the reviewer's configuration for reuse
    cfg = {"name": "sort8_reviewer", "family": "table",
           "table": reviewer_table(), "init": [ZERO if i < 8 else INACTIVE
                                               for i in range(NCELL)],
           "speed": 13_500_000, "readout": [0, 1, 2, 3, 4],
           "note": "reviewer's 18-entry sorting table (alphabet 0/2/3), "
                   "reconstructed verbatim from the review text; used for "
                   "EXP-0017 addition in unary representation"}
    (OUT / "config_reviewer.json").write_text(json.dumps(cfg) + "\n")
    (OUT / "exp0017.json").write_text(json.dumps(
        {"sorting": rep, "addition_256": ok_add}, indent=1))
    return 0 if (ok_sort and ok_add) else 1


if __name__ == "__main__":
    sys.exit(main())
