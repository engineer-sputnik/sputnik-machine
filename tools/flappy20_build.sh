#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
rm -f artifacts/flappy20/flappy20.fs
yosys -p "read_verilog hardware/flappy/flappy_core.v hardware/flappy/flappy_video_top.v hardware/flappy/flappy_top20.v hardware/tangnano9k/video_e2/tmds_enc.v game_slice/uart_tx.v; synth_gowin -top flappy_top20 -json artifacts/flappy20/flappy20.json" > artifacts/flappy20/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/flappy20/flappy20.json --write artifacts/flappy20/flappy20.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=hardware/flappy/flappy.cst \
    --freq 27 --sdc hardware/flappy/flappy20.sdc --seed 41 --tmg-ripup --report artifacts/flappy20/report.json > artifacts/flappy20/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/flappy20/flappy20.fs artifacts/flappy20/flappy20.pnr.json > artifacts/flappy20/pack.log 2>&1
grep -E "Max frequency" artifacts/flappy20/nextpnr.log | tail -2
sha256sum artifacts/flappy20/flappy20.fs
