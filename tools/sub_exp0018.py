#!/usr/bin/env python3
"""EXP-0018: reviewer's binary addition configuration + display configurations.

Part 1 reconstructs the binary ripple-carry adder from the review text and
verifies it on all 256 operand pairs.

Part 2 builds the configuration set used on the new state display.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config, step                     # noqa: E402

OUT = Path("artifacts/substrate")
NCELL = 64
# reviewer's alphabet and compact table
ALPHA = [0, 4, 5, 6, 7]
ROWS = ["04554", "04554", "04554", "04554", "05775"]


def adder_table():
    """Rows: left neighbour. Columns: own state. Right neighbour irrelevant."""
    t = [0] * 4096
    for r, left in enumerate(ALPHA):
        for c, self_ in enumerate(ALPHA):
            for right in range(16):        # same result for every right state
                t[(left << 8) | (self_ << 4) | right] = int(ROWS[r][c])
    return t


def adder_config(a, b):
    cells = [0] * NCELL
    for i in range(4):
        cells[i] = 4 | ((a >> i) & 1) | (((b >> i) & 1) << 1)
    cells[4] = 4
    return Config(tuple(adder_table()), tuple(cells), 4_500_000,
                  (0, 1, 2, 3, 4))


def verify_adder():
    print("== part 1: reviewer's binary adder ==")
    ok = 0
    worst = 0
    weight_ok = True
    for a in range(16):
        for b in range(16):
            cfg = adder_config(a, b)
            cells = list(cfg.init)
            for g in range(1, 40):
                cells = step(cfg, cells)
                # weighted invariant: sum over cells of (bit0 + bit1) * 2^i
                w = sum((((cells[i] & 1) + ((cells[i] >> 1) & 1)) << i)
                        for i in range(5))
                if w != a + b:
                    weight_ok = False
                res = sum((cells[i] & 1) << i for i in range(5))
                if res == a + b and g <= 8:
                    # stability
                    snap = list(cells)
                    stable = True
                    for _ in range(8):
                        cells = step(cfg, cells)
                        if [cells[i] & 1 for i in range(5)] != \
                           [snap[i] & 1 for i in range(5)]:
                            stable = False
                            break
                    if stable:
                        ok += 1
                        worst = max(worst, g)
                    break
    print(f"   256 operand pairs: {ok}/256 correct, slowest {worst} generations")
    print(f"   weighted invariant (bit0+bit1)*2^i == a+b on every step: {weight_ok}")
    return ok == 256 and weight_ok


def identity_config():
    """Static pattern: each cell keeps its value; used to check the display."""
    t = [0] * 4096
    for a in range(4096):
        t[a] = (a >> 4) & 0xF
    cells = [i & 0xF for i in range(NCELL)]     # predictable gradient
    return Config(tuple(t), tuple(cells), 13_500_000, (0, 1, 2, 3, 4))


def main():
    ok = verify_adder()
    cfgs = {}
    cells = [0]*NCELL
    for i in range(4):
        cells[i] = 4 | (0b1011 >> i & 1) | (((0b0110 >> i) & 1) << 1)
    cells[4] = 4
    cfgs["adder_demo"] = {"name": "adder_demo", "family": "table",
                          "table": adder_table(), "init": cells,
                          "speed": 13_500_000, "readout": [0, 1, 2, 3, 4],
                          "note": "EXP-0018 reviewer's binary adder, A=0b1011 B=0b0110"}
    idc = identity_config()
    cfgs["display_gradient"] = {"name": "display_gradient", "family": "table",
                                "table": list(idc.rule), "init": list(idc.init),
                                "speed": 27_000_000, "readout": [0, 1, 2, 3, 4],
                                "note": "static gradient state = cell index & 15, "
                                        "for checking the display mapping"}
    for k, v in cfgs.items():
        (OUT / f"config_{k}.json").write_text(json.dumps(v) + "\n")
    print("configs written:", ", ".join(cfgs))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
