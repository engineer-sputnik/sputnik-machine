#!/usr/bin/env python3
"""Generate deterministic JSONL frames for comparison with a hardware engine.

Run from repository root: python3 tools/oracle_trace.py --frames 120 --output artifacts/oracle_trace_120.jsonl
"""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game.oracle import Controls, new_game, snapshot, step  # noqa: E402


def controls_at(frame: int) -> Controls:
    # Fixed stimulus, not a demonstration of winning the game.
    return Controls(
        left=70 <= frame < 110,
        right=frame < 70 or 110 <= frame < 180,
        jump=frame in (12, 68, 128),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=120)
    parser.add_argument("--output", type=Path, default=Path("artifacts/oracle_trace_120.jsonl"))
    args = parser.parse_args()
    if not (1 <= args.frames <= 100000):
        parser.error("--frames must be between 1 and 100000")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    s = new_game()
    with args.output.open("w", encoding="utf-8") as fp:
        fp.write(json.dumps({"input": None, "state": snapshot(s)}, sort_keys=True) + "\n")
        for frame in range(args.frames):
            controls = controls_at(frame)
            s = step(s, controls)
            fp.write(json.dumps({
                "input": {"left": controls.left, "right": controls.right,
                          "jump": controls.jump},
                "state": snapshot(s),
            }, sort_keys=True) + "\n")
    print(f"wrote {args.frames + 1} snapshots: {args.output}")


if __name__ == "__main__":
    main()
