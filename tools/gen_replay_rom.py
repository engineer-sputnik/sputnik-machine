#!/usr/bin/env python3
"""Concatenate the three oracle-trace stimuli into the FPGA replay ROM.

Segments: baseline(67) + idlejump(150) + leftwall(150) = 367 entries.
Cuts at first enemy interference exactly like tools/trace_to_mem.py.
Also writes replay_expected.jsonl for the host-side comparator.
"""
import json
from pathlib import Path

TRACES = [
    ("baseline", Path("artifacts/oracle_trace_120.jsonl")),
    ("idlejump", Path("artifacts/game_slice/trace_idlejump.jsonl")),
    ("leftwall", Path("artifacts/game_slice/trace_leftwall.jsonl")),
]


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
    rom, expected = [], []
    for seg, (name, path) in enumerate(TRACES):
        for i, f in enumerate(usable(path)):
            inp = f["input"]
            ctl = (int(inp["left"]) | (int(inp["right"]) << 1)
                   | (int(inp["jump"]) << 2))
            rom.append(f"{ctl:x}")
            p = f["state"]["player"]
            expected.append({
                "seg": seg, "frame": i, "name": name,
                "x": p["x"], "y": p["y"], "vx": p["vx"], "vy": p["vy"],
                "ground": int(p["ground"]),
                "cam": f["state"]["camera_x"] // 256,
            })
    out = Path("artifacts/game_slice")
    out.mkdir(parents=True, exist_ok=True)
    (out / "replay_rom.mem").write_text("\n".join(rom) + "\n")
    (out / "replay_expected.jsonl").write_text(
        "\n".join(json.dumps(e) for e in expected) + "\n")
    print(f"ROM: {len(rom)} entries; segments "
          f"{[sum(1 for e in expected if e['seg']==s) for s in range(3)]}")


if __name__ == "__main__":
    main()
