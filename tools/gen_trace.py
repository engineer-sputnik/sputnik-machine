#!/usr/bin/env python3
"""Generate additional deterministic oracle traces with named stimuli.

baseline  = same stimulus as tools/oracle_trace.py (kept for reference)
idlejump  = jump every 40 frames, no horizontal motion (deep gravity test)
leftwall  = run left into the world boundary, jump at 30/60/90 (wall test)

All stop being player-only-comparable when an enemy interferes; the
trace_to_mem converter cuts at that point automatically.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game.oracle import Controls, new_game, snapshot, step  # noqa: E402

STIM = {
    "idlejump": lambda f: Controls(jump=(f % 40 == 0)),
    "leftwall": lambda f: Controls(left=True, jump=f in (30, 60, 90)),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stimulus", choices=sorted(STIM))
    ap.add_argument("--frames", type=int, default=150)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    s = new_game()
    lines = [json.dumps({"input": None, "state": snapshot(s)}, sort_keys=True)]
    for f in range(args.frames):
        c = STIM[args.stimulus](f)
        s = step(s, c)
        lines.append(json.dumps({
            "input": {"left": c.left, "right": c.right, "jump": c.jump},
            "state": snapshot(s)}, sort_keys=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines) + "\n")
    print(f"wrote {args.frames + 1} snapshots: {args.output}")


if __name__ == "__main__":
    main()
