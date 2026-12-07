#!/usr/bin/env bash
# EXP-0044 Gravity Flip bitstream (same substrate, only V.mem differs). Usage: flappy_gf_build.sh [seed]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
SEED="${1:-1}"
rm -f artifacts/flappy_gf/flappy_gf.fs
yosys -p "read_verilog hardware/flappy/flappy_core.v hardware/flappy/flappy_video_top.v hardware/flappy/flappy_top_gf.v hardware/tangnano9k/video_e2/tmds_enc.v game_slice/uart_tx.v; synth_gowin -top flappy_top_gf -json artifacts/flappy_gf/flappy_gf.json" > artifacts/flappy_gf/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/flappy_gf/flappy_gf.json --write artifacts/flappy_gf/flappy_gf.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=hardware/flappy/flappy.cst \
    --freq 27 --sdc hardware/flappy/flappy20.sdc --seed "$SEED" --tmg-ripup --report artifacts/flappy_gf/report.json > artifacts/flappy_gf/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/flappy_gf/flappy_gf.fs artifacts/flappy_gf/flappy_gf.pnr.json > artifacts/flappy_gf/pack.log 2>&1
grep -E "Max frequency" artifacts/flappy_gf/nextpnr.log | tail -2
sha256sum artifacts/flappy_gf/flappy_gf.fs
