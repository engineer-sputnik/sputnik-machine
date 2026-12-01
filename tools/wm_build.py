#!/usr/bin/env python3
"""Build the WM program+map ROM files and verify the reference model against
the independent oracle traces. No hardware, no HDL.

Outputs (artifacts/wm/):
  rom.mem    instruction ROM (9 hex digits per word)
  map.mem    tile map, 15 rows x 48 bits (12 hex digits per row)
  build.json program size, slots used, cycle counts, model-vs-oracle result
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from game.oracle import SOLID_TILES, MAP_WIDTH, MAP_HEIGHT  # noqa: E402
from machine.wm_isa import ABI                               # noqa: E402
from machine.wm_asm import Asm                              # noqa: E402
from machine.wm_model import Machine                         # noqa: E402
from machine.programs import player_slice                    # noqa: E402

OUT = Path("artifacts/wm")
TRACES = [
    ("baseline", Path("artifacts/oracle_trace_120.jsonl")),
    ("idlejump", Path("artifacts/game_slice/trace_idlejump.jsonl")),
    ("leftwall", Path("artifacts/game_slice/trace_leftwall.jsonl")),
]


def map_rows():
    rows = []
    for cy in range(MAP_HEIGHT):
        bits = 0
        for cx in range(MAP_WIDTH):
            if (cx, cy) in SOLID_TILES:
                bits |= 1 << cx
        rows.append(bits)
    return rows


def usable(trace):
    frames = [json.loads(l) for l in trace.read_text().splitlines()]
    out = []
    for f in frames[1:]:
        s = f["state"]
        if s["lives"] != 3 or s["score"] >= 100:
            break
        out.append(f)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    m = Asm(abi=ABI)
    player_slice.build(m)
    rom = m.link()
    if len(rom) > 2048:
        raise SystemExit(f"program too large: {len(rom)} words")
    (OUT / "rom.mem").write_text("\n".join(m.rom_hex()) + "\n")
    rows = map_rows()
    (OUT / "map.mem").write_text(
        "\n".join(f"{r:012x}" for r in rows) + "\n")

    # ABI slots are fixed by machine/wm_isa.py; nothing is generated from the
    # program, so the executor wiring cannot drift when the program changes.
    for name, idx in ABI.items():
        if m.slots.get(name) != idx:
            raise SystemExit(f"ABI violation: {name} at {m.slots.get(name)}")
    s = {k: v for k, v in m.slots.items()}
    report = {"program_words": len(rom), "slots_used": len(s),
              "segments": [], "ok": True}
    max_cycles = 0
    for name, path in TRACES:
        frames = usable(path)
        mach = Machine(rom, rows)
        mach.reset()
        bad = None
        for i, f in enumerate(frames):
            inp = f["input"]
            mach.slots[ABI["in_left"]] = int(inp["left"])
            mach.slots[ABI["in_right"]] = int(inp["right"])
            mach.slots[ABI["in_jump"]] = int(inp["jump"])
            cyc = mach.run_frame()
            max_cycles = max(max_cycles, cyc)
            n_instr = (cyc + 1) // 2      # WM-0 executes 2 clocks per micro-op
            got = {
                "x": mach.slots[s["x"]], "y": mach.slots[s["y"]],
                "vx": mach.slots[s["vx"]], "vy": mach.slots[s["vy"]],
                "ground": mach.slots[s["ground"]], "cam": mach.slots[s["cam"]],
                "dead": mach.slots[s["dead"]],
                "air_jumps": mach.slots[s["airj"]],
            }
            p = f["state"]["player"]
            exp = {"x": p["x"], "y": p["y"], "vx": p["vx"], "vy": p["vy"],
                   "ground": int(p["ground"]),
                   "cam": f["state"]["camera_x"] // 256,
                   "dead": 0, "air_jumps": p["air_jumps"]}
            if got != exp:
                bad = (i + 1, got, exp)
                break
        report["segments"].append(
            {"name": name, "frames": len(frames), "match": bad is None})
        if bad:
            report["ok"] = False
            print(f"FAIL {name} frame {bad[0]}: got={bad[1]} exp={bad[2]}")
    report["max_instructions_per_frame"] = (max_cycles + 1) // 2
    report["max_clocks_per_frame_wm0"] = max_cycles
    (OUT / "build.json").write_text(json.dumps(report, indent=1))
    print(f"program: {report['program_words']} words, "
          f"{report['slots_used']} slots, max {report['max_instructions_per_frame']}"
          f" micro-ops/frame = {max_cycles} clocks/frame in WM-0 "
          f"(budget {450000} clocks)")
    for seg in report["segments"]:
        print(f"  {seg['name']:9s} {seg['frames']:4d} frames "
              f"{'MATCH' if seg['match'] else 'DIVERGED'}")
    print("PASS: reference model matches oracle" if report["ok"] else "FAIL")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
