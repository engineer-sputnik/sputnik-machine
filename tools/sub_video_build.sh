#!/usr/bin/env bash
# Build the universal state display (substrate + palette + proven video path).
set -euo pipefail
# EXP-0018 lesson: a failed build used to leave the previous .fs in place and
# it got flashed three times. Refuse to leave a stale artifact behind.
rm -f artifacts/substrate/video.fs
cd "$(dirname "${BASH_SOURCE[0]}")/.."
V=hardware/tangnano9k/video_e2
mkdir -p artifacts/substrate
yosys -p "read_verilog hardware/substrate/sub_core.v hardware/substrate/uart_rx.v game_slice/uart_tx.v hardware/substrate/sub_video_top.v $V/tmds_enc.v; synth_gowin -top sub_video_top -json artifacts/substrate/video.json" \
    > artifacts/substrate/video_yosys.log 2>&1
nextpnr-himbaechel --json artifacts/substrate/video.json \
    --write artifacts/substrate/video.pnr.json --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C --vopt cst=hardware/substrate/sub_video.cst \
    --sdc hardware/substrate/sub_video.sdc --seed 11 --tmg-ripup \
    --report artifacts/substrate/video_report.json \
    > artifacts/substrate/video_nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/substrate/video.fs artifacts/substrate/video.pnr.json \
    > artifacts/substrate/video_pack.log 2>&1
grep -E "Max frequency" artifacts/substrate/video_nextpnr.log | tail -2
python3 -c "
import json; r=json.load(open('artifacts/substrate/video_report.json'))
print('resources:', {k:v['used'] for k,v in r['utilization'].items() if v['used']})"
sha256sum artifacts/substrate/video.fs
