#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
rm -f artifacts/flappy/flappy.fs
yosys -p "read_verilog hardware/flappy/flappy_core.v hardware/flappy/flappy_video_top.v hardware/tangnano9k/video_e2/tmds_enc.v game_slice/uart_tx.v; synth_gowin -top flappy_video_top -json artifacts/flappy/flappy.json" > artifacts/flappy/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/flappy/flappy.json --write artifacts/flappy/flappy.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=hardware/flappy/flappy.cst \
    --freq 27 --sdc hardware/flappy/flappy.sdc --seed 3 --tmg-ripup --report artifacts/flappy/report.json > artifacts/flappy/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/flappy/flappy.fs artifacts/flappy/flappy.pnr.json > artifacts/flappy/pack.log 2>&1
grep -E "Max frequency" artifacts/flappy/nextpnr.log | tail -2
sha256sum artifacts/flappy/flappy.fs
