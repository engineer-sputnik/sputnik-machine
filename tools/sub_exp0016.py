#!/usr/bin/env python3
"""EXP-0016: sorting eight bits inside S1 with one rule configuration.

State encoding of a cell (4 bits):
  b0  the element (0/1)
  b1  index parity, static: 0 for even positions, 1 for odd
  b2  active: 1 inside the work window, 0 elsewhere (idle stays 0)
  b3  step parity, identical in every active cell, flips every generation

The rule is my own local decision rule, written out below; the global
behaviour (sorting) is not written anywhere. A cell acts as the left member
of a pair when its index parity equals the step parity, otherwise as the
right member; one element per cell is exchanged per generation, so pairs act
in alternation (odd-even transposition) without any global phase counter.
"""
import itertools
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config, step                     # noqa: E402
from substrate.sub_config import write_config                    # noqa: E402

OUT = Path("artifacts/substrate")
NCELL = 64


def st(el, par, act, stepb):
    return (el & 1) | ((par & 1) << 1) | ((act & 1) << 2) | ((stepb & 1) << 3)


IDLE = 0


def build_table():
    """Local decision rule -> 4096-entry table (unlisted addresses map to 0)."""
    t = [0] * 4096
    for s_el, s_par, s_step in itertools.product((0, 1), (0, 1), (0, 1)):
        S = st(s_el, s_par, 1, s_step)
        for l_state in [IDLE] + [st(e, p, 1, t_) for e in (0, 1)
                                 for p in (0, 1) for t_ in (0, 1)]:
            for r_state in [IDLE] + [st(e, p, 1, t_) for e in (0, 1)
                                     for p in (0, 1) for t_ in (0, 1)]:
                l_el, r_el = l_state & 1, r_state & 1
                l_act, r_act = (l_state >> 2) & 1, (r_state >> 2) & 1
                if s_par == s_step:
                    # I am the left member: pull a 1 from the right
                    el = 1 if (r_act and s_el == 0 and r_el == 1) else s_el
                else:
                    # I am the right member: hand my 1 to the left
                    el = 0 if (l_act and l_el == 0 and s_el == 1) else s_el
                t[(l_state << 8) | (S << 4) | r_state] = st(el, s_par, 1,
                                                            s_step ^ 1)
    return t


def make_config(bits, window=8, start=0):
    cells = [IDLE] * NCELL
    for i in range(window):
        cells[start + i] = st(bits[i] if i < len(bits) else 0, i & 1, 1, 0)
    return Config(tuple(build_table()), tuple(cells), 4_500_000,
                  (0, 1, 2, 3, 4))


def elements(cells, window=8, start=0):
    return [cells[start + i] & 1 for i in range(window)]


def sorted_ok(bits):
    k = sum(bits)
    return bits == [1] * k + [0] * (len(bits) - k)


def run_case(bits, window=8, start=0, extra=32):
    cfg = make_config(bits, window, start)
    cells = list(cfg.init)
    settled = None
    for gen in range(1, 200):
        cells = step(cfg, cells)
        cur = elements(cells, window, start)
        if settled is None and sorted_ok(cur):
            settled = gen
            snapshot = cur
            # stability: state must not change for `extra` further generations
            for _ in range(extra):
                cells = step(cfg, cells)
                if elements(cells, window, start) != snapshot:
                    settled = None
                    break
            return {"sorted": settled is not None, "gen": settled,
                    "result": elements(cells, window, start),
                    "count_ok": sum(cur) == sum(bits)}
    return {"sorted": False, "gen": None, "result": elements(cells, window, start),
            "count_ok": False}


def hdl_check(bits, window=8):
    make_config(bits, window)
    write_config(make_config(bits, window), "sort_probe", sim_speed=2)
    gens = 24
    out = subprocess.run(["bash", "-c",
        f"iverilog -g2005 -Ihardware/substrate -o /tmp/tb16 "
        f"hardware/substrate/sub_core.v hardware/substrate/sim/tb_sub.v "
        f"-Ptb_sub.GENS={gens} && /tmp/tb16 2>/dev/null"],
        capture_output=True, text=True)
    line = [l for l in out.stdout.splitlines() if l.startswith("LEDS")][0]
    hw = [int(v) for v in line.split()[1:]]
    cfg = make_config(bits, window)
    cells = list(cfg.init)
    model = []
    for _ in range(gens):
        cells = step(cfg, cells)
        model.append(cfg.leds(cells))
    return hw == model


def main():
    print("== all 256 inputs, window 8 ==")
    ok = 0
    worst = 0
    fails = []
    for k in range(256):
        bits = [(k >> i) & 1 for i in range(8)]
        r = run_case(bits)
        if r["sorted"] and r["count_ok"]:
            ok += 1
            worst = max(worst, r["gen"])
        else:
            fails.append((bits, r))
    print(f"sorted and stable: {ok}/256; slowest {worst} generations")
    if fails:
        for f in fails[:3]:
            print("  FAIL", f)

    print("\n== model vs HDL, sample of inputs ==")
    sample = [0b00000000, 0b11111111, 0b01010101, 0b10101010,
              0b11000011, 0b00001111, 0b10000001, 0b01111110]
    okh = all(hdl_check([(s >> i) & 1 for i in range(8)]) for s in sample)
    print(f"model==hdl on {len(sample)} sampled inputs: {okh}")

    print("\n== transfer: same table, other window lengths (full-width inputs) ==")
    import random
    rng = random.Random(5)
    transfer = {}
    for w in (4, 6, 8, 10, 12, 16):
        if w <= 8:
            pats = [[(k >> i) & 1 for i in range(w)] for k in range(1 << w)]
        else:
            pats = [[rng.randrange(2) for _ in range(w)] for _ in range(64)]
        good, slow = 0, 0
        for bits in pats:
            r = run_case(bits, window=w)
            if r["sorted"] and r["count_ok"]:
                good += 1
                slow = max(slow, r["gen"] or 0)
        transfer[w] = {"ok": good, "total": len(pats), "slowest": slow}
        print(f"  window {w:2d}: {good}/{len(pats)} sorted, slowest {slow} generations")

    print("\n== window not starting at cell 0 (same table) ==")
    off_ok = 0
    for k in range(0, 256, 7):
        bits = [(k >> i) & 1 for i in range(8)]
        r = run_case(bits, window=8, start=1)
        off_ok += 1 if (r["sorted"] and r["count_ok"]) else 0
    total_off = len(range(0, 256, 7))
    print(f"  start=1: {off_ok}/{total_off} sorted")
    transfer["start_offset"] = {"ok": off_ok, "total": total_off}

    report = {"all256": {"ok": ok, "slowest": worst},
              "model_eq_hdl": okh, "transfer": transfer}
    (OUT / "exp0016.json").write_text(json.dumps(report, indent=1))
    return 0 if ok == 256 and okh and all(v["ok"] == v["total"]
                                          for v in transfer.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
