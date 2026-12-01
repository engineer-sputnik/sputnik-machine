#!/usr/bin/env bash
# EXP-0010 replay bitstream. Does NOT flash.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
V=hardware/tangnano9k/video_e2
mkdir -p artifacts/replay_build
python3 tools/gen_replay_rom.py
yosys -p "read_verilog -Igame_slice game_slice/player_core.v game_slice/game_scene.v game_slice/uart_tx.v game_slice/replay_ctrl.v $V/tmds_enc.v $V/top_replay.v; synth_gowin -top top_replay -json artifacts/replay_build/replay.json" \
    > artifacts/replay_build/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/replay_build/replay.json \
    --write artifacts/replay_build/replay.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C \
    --vopt cst=hardware/tangnano9k/replay.cst \
    --sdc hardware/tangnano9k/replay.sdc \
    --seed 23 --tmg-ripup \
    --report artifacts/replay_build/report.json \
    > artifacts/replay_build/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/replay_build/replay.fs artifacts/replay_build/replay.pnr.json \
    > artifacts/replay_build/gowin_pack.log 2>&1
grep -E "Max frequency" artifacts/replay_build/nextpnr.log | tail -2
python3 - <<'PY'
import json
r = json.load(open('artifacts/replay_build/report.json'))
for k, v in sorted(r['utilization'].items()):
    if v['used']:
        print(f"{k:16s} {v['used']:6d} / {v['available']}")
PY
sha256sum artifacts/replay_build/replay.fs
