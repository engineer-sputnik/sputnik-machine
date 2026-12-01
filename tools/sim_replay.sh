#!/usr/bin/env bash
# Simulate the full replay chain and compare packets against the oracle.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 tools/gen_replay_rom.py
iverilog -g2005 -Igame_slice -o artifacts/game_slice/tb_replay \
    game_slice/player_core.v game_slice/game_scene.v game_slice/uart_tx.v \
    game_slice/replay_ctrl.v game_slice/sim/tb_replay.v
artifacts/game_slice/tb_replay | tee artifacts/game_slice/sim_replay_tb.log
python3 - <<'PY'
import json, sys
sys.path.insert(0, 'tools')
from replay_check import parse
from pathlib import Path
expected = [json.loads(l) for l in
            Path('artifacts/game_slice/replay_expected.jsonl').read_text().splitlines()]
raw = bytes(int(l, 16) for l in
            Path('artifacts/game_slice/replay_sim_packets.txt').read_text().split())
assert len(raw) >= 17*len(expected), f"only {len(raw)} bytes"
got = 0
i = 0
while got < len(expected) and i+17 <= len(raw):
    if raw[i] != 0xA5:
        i += 1
        continue
    m = parse(raw[i:i+17]); i += 17
    e = expected[got]
    diffs = {k: (m.get(k), e[k]) for k in
             ('seg','frame','x','y','vx','vy','ground','cam') if m.get(k) != e[k]}
    if diffs:
        print(f"FAIL: sim divergence at packet {got}: {diffs}")
        sys.exit(1)
    got += 1
assert got == len(expected), f"only {got} packets"
print(f"PASS: {got} simulated replay packets match oracle")
PY
