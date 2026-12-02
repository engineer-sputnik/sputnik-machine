#!/usr/bin/env python3
"""EXP-0015: can existing behaviours become material for a new behaviour?

Two independent pulse sources are kept: cell0 with period 3, cell2 with
period 5. A third behaviour (cell1) must flash on the generation *after* the
simultaneous pulse of both sources. The rule table is fixed; only initial data
change between the tests (phase shift, source absent).
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config, run, period, distinct  # noqa: E402
from substrate.sub_config import write_config                    # noqa: E402

OUT = Path("artifacts/substrate")
# LED positions required by the review: LED2 = source A, LED3 = source B,
# LED4 = the dependent behaviour. The detector must be adjacent to *both*
# sources, so the ring order is cell0=A, cell1=D, cell2=B, and the readout
# (which is data) maps the LEDs to those cells in the required visual order:
RO = (0, 2, 1, 3, 4)          # LED2<-cell0(A), LED3<-cell2(B), LED4<-cell1(D)

# --- states: kind of a dictionary, not a language -------------------------
CY3 = [1, 2, 4]               # cell0: pulse = state 1 (LSB 1)
CY5 = [3, 6, 8, 10, 12]       # cell2: pulse = state 3 (LSB 1)
QUIET, FLASH = 14, 15         # cell1: detector states (FLASH has LSB 1)


def build_table():
    """One uniform 4096-entry table implementing three behaviours at once.

    Ring positions: cell0 = source A (period 3), cell1 = detector D,
    cell2 = source B (period 5). Neighbourhood of each cell is fixed by its
    position, so the shared table can serve three different roles.
    Address conflicts are detected, not assumed away.
    """
    t = [0] * 4096
    owner = [None] * 4096

    def put(left, self_, right, value, who):
        a = (left << 8) | (self_ << 4) | right
        if owner[a] is not None and t[a] != value:
            raise SystemExit(f"table conflict at {a:#05x}: {owner[a]} vs {who}")
        t[a] = value
        owner[a] = who

    # A: cell0 sees left=0 (idle cell63) and right=D. Must run the 3-cycle
    # whatever D is doing.
    for i, s in enumerate(CY3):
        for d in (QUIET, FLASH):
            put(0, s, d, CY3[(i + 1) % 3], "A")
    # B: cell2 sees left=D and right=0. Must run the 5-cycle whatever D does.
    for i, s in enumerate(CY5):
        for d in (QUIET, FLASH):
            put(d, s, 0, CY5[(i + 1) % 5], "B")
    # D: cell1 sees left=A and right=B. Next state depends only on them.
    # 0 is included on both sides so that an absent source leaves the rest of
    # the machine running (EXP-0015: first version collapsed when A was absent
    # because these addresses were left at their default value).
    for a in (0,) + tuple(CY3):
        for b in (0,) + tuple(CY5):
            nxt = FLASH if (a == CY3[0] and b == CY5[0]) else QUIET
            for d in (QUIET, FLASH):  # D's own state must not matter
                put(a, d, b, nxt, "D")
    return t


def cfg(init_cells):
    cells = [0] * 64
    for k, v in init_cells.items():
        cells[k] = v
    return Config(tuple(build_table()), tuple(cells), 13_500_000, RO)


BASE = {0: CY3[0], 1: QUIET, 2: CY5[0]}                    # both pulse at gen 0
SHIFT = {0: CY3[1], 1: QUIET, 2: CY5[1]}                   # phases moved
NO_A = {0: 0, 1: QUIET, 2: CY5[0]}                         # source A absent
NO_B = {0: CY3[0], 1: QUIET, 2: 0}                         # source B absent
FLASH_ALWAYS_A = {0: CY3[0], 1: QUIET, 2: 0}


def leds(seq, n):
    return ["".join('#' if (v >> k) & 1 else '.' for k in range(5))[:5]
            for v in seq[:n]]


def hdl(gens):
    out = subprocess.run(["bash", "-c",
        f"iverilog -g2005 -Ihardware/substrate -o /tmp/tb15 "
        f"hardware/substrate/sub_core.v hardware/substrate/sim/tb_sub.v "
        f"-Ptb_sub.GENS={gens} && /tmp/tb15 2>/dev/null"],
        capture_output=True, text=True)
    line = [l for l in out.stdout.splitlines() if l.startswith("LEDS")][0]
    return [int(v) for v in line.split()[1:]]


def analysis(seq, gens):
    """Where do A and B pulse, and where does D flash?"""
    a = [g for g in range(gens) if (seq[g] >> 0) & 1]     # LED2 = cell0 = A
    b = [g for g in range(gens) if (seq[g] >> 1) & 1]     # LED3 = cell2 = B
    d = [g for g in range(gens) if (seq[g] >> 2) & 1]     # LED4 = cell1 = D
    both = sorted(set(a) & set(b))
    expected = [g + 1 for g in both if g + 1 < gens]
    return {"A_pulses": a[:6], "B_pulses": b[:6], "coincidences": both[:6],
            "D_flashes": d[:6], "flash_is_coincidence_plus_one": d == expected}


def check(name, cells, gens=64, quiet_after=None):
    c = cfg(cells)
    write_config(c, name, sim_speed=2)
    model = run(c, gens)[1:]
    got = hdl(gens) if quiet_after is None else model
    ok_model = model == got
    seq = run(c, gens)
    res = analysis(seq, gens)
    print(f"{'PASS' if ok_model else 'FAIL'} {name}: model==hdl {ok_model} | "
          f"flash==coin+1 {res['flash_is_coincidence_plus_one']}")
    for k in ("A_pulses", "B_pulses", "coincidences", "D_flashes"):
        print(f"    {k:12s} {res[k]}")
    return ok_model, res, seq, c


def main():
    print("table conflicts checked at build time (any conflict aborts)\n")
    report = {}
    print("== base: both sources start with a pulse at generation 0 ==")
    ok, res, seq, cbase = check("chain_base", BASE)
    report["base"] = res
    for i, s in enumerate(leds(seq, 20)):
        print(f"    gen {i:2d}: {s}")
    print("\n== phase shift: A starts at 2, B starts at 6 (table unchanged) ==")
    ok2, res2, seq2, _ = check("chain_shift", SHIFT)
    report["shift"] = res2
    print("\n== source A absent (cell0 = 0, table unchanged) ==")
    ok3, res3, seq3, _ = check("chain_noA", NO_A)
    report["no_A"] = res3
    print("\n== source B absent (cell2 = 0, table unchanged) ==")
    ok4, res4, seq4, _ = check("chain_noB", NO_B)
    report["no_B"] = res4
    report["model_eq_hdl"] = ok and ok2 and ok3 and ok4
    report["no_flash_without_both_sources"] = (not res3["D_flashes"]) and (not res4["D_flashes"])
    (OUT / "exp0015.json").write_text(json.dumps(report, indent=1))
    print("\nno flash when a source is missing:",
          report["no_flash_without_both_sources"])
    return 0 if (report["model_eq_hdl"] and
                 report["no_flash_without_both_sources"] and
                 all(r["flash_is_coincidence_plus_one"]
                     for r in (res, res2, res3, res4))) else 1


if __name__ == "__main__":
    sys.exit(main())
