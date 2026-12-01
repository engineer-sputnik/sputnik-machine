#!/usr/bin/env python3
"""Convert an oracle JSONL trace into $readmemh vectors for the slice TB.

Emits:
  stim.mem   one line per applied frame: input hex (bit0 left,1 right,2 jump)
  expect.mem one line per applied frame: x y vx vy ground camera_px (hex,
             two's complement for negatives, 20/20/16/16/1/16 bits)
Stops before the first frame with lives != initial or score >= 100
(enemy interference outside the player-only slice).
"""
import argparse
import json
from pathlib import Path


def hexs(v, bits):
    return f"{v & ((1 << bits) - 1):0{(bits + 3) // 4}x}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace", type=Path)
    ap.add_argument("outdir", type=Path)
    ap.add_argument("--max-frames", type=int, default=100000)
    args = ap.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    frames = [json.loads(l) for l in args.trace.read_text().splitlines()]
    stim, expect = [], []
    for f in frames[1:]:
        s = f["state"]
        if s["lives"] != 3 or s["score"] >= 100:
            break
        inp = f["input"]
        ctl = (int(inp["left"]) | (int(inp["right"]) << 1)
               | (int(inp["jump"]) << 2))
        p = s["player"]
        stim.append(f"{ctl:x}")
        # dead is a slice-level notion; inside the compared window (before
        # any death) it must stay 0 — checked rather than assumed.
        dead = 1 if p["y"] > 15 * 16 * 256 else 0
        expect.append(" ".join([
            hexs(p["x"], 20), hexs(p["y"], 20),
            hexs(p["vx"], 16), hexs(p["vy"], 16),
            f"{int(p['ground']):x}", hexs(s["camera_x"] // 256, 16),
            f"{dead:x}", f"{p['air_jumps']:x}",
        ]))
        if len(stim) >= args.max_frames:
            break
    (args.outdir / "stim.mem").write_text("\n".join(stim) + "\n")
    (args.outdir / "expect.mem").write_text("\n".join(expect) + "\n")
    print(f"{len(stim)} frames -> {args.outdir}/stim.mem, expect.mem")


if __name__ == "__main__":
    main()
