#!/usr/bin/env bash
# Controllable game slice bitstream. Does NOT flash. Run after sim checks.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
V=hardware/tangnano9k/video_e2
mkdir -p artifacts/game_slice_build
yosys -p "read_verilog -Igame_slice game_slice/player_core.v game_slice/game_scene.v $V/tmds_enc.v $V/top_video_game.v; synth_gowin -top top_video_game -json artifacts/game_slice_build/game.json" \
    > artifacts/game_slice_build/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/game_slice_build/game.json \
    --write artifacts/game_slice_build/game.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C \
    --vopt cst=hardware/tangnano9k/game_slice.cst \
    --freq 126 \
    --seed 23 --tmg-ripup \
    --report artifacts/game_slice_build/report.json \
    > artifacts/game_slice_build/nextpnr.log 2>&1
# NOTE: --jtag_as_gpio repurposes the JTAG port itself (CRC FAIL, JTAG dead
# until power cycle) — NOT the way to use JTAGSEL_N/pin4 as GPIO (EXP-0009).
gowin_pack -d GW1N-9C -o artifacts/game_slice_build/game.fs artifacts/game_slice_build/game.pnr.json \
    > artifacts/game_slice_build/gowin_pack.log 2>&1
echo "== timing =="
grep -E "Max frequency" artifacts/game_slice_build/nextpnr.log
echo "== utilization (nonzero) =="
python3 - <<'PY'
import json
r = json.load(open('artifacts/game_slice_build/report.json'))
for k, v in sorted(r['utilization'].items()):
    if v['used']:
        print(f"{k:16s} {v['used']:6d} / {v['available']}")
for k, v in r.get('fmax', {}).items():
    print('fmax:', k, v)
PY
sha256sum artifacts/game_slice_build/game.fs
