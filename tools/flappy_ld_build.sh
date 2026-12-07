#!/usr/bin/env bash
# EXP-0045 bitstream: Flappy 20 Hz with run-time V loading over UART. Usage: flappy_ld_build.sh [seed]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
SEED="${1:-1}"
rm -f artifacts/flappy_ld/flappy_ld.fs
yosys -p "read_verilog hardware/flappy/flappy_core.v hardware/flappy/flappy_video_top.v hardware/flappy/flappy_vloader.v hardware/flappy/flappy_uart_io.v hardware/flappy/flappy_top_ld.v hardware/substrate/uart_rx.v hardware/tangnano9k/video_e2/tmds_enc.v game_slice/uart_tx.v; synth_gowin -top flappy_top_ld -json artifacts/flappy_ld/flappy_ld.json" > artifacts/flappy_ld/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/flappy_ld/flappy_ld.json --write artifacts/flappy_ld/flappy_ld.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=hardware/flappy/flappy_ld.cst \
    --freq 27 --sdc hardware/flappy/flappy20.sdc --seed "$SEED" --tmg-ripup --report artifacts/flappy_ld/report.json > artifacts/flappy_ld/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/flappy_ld/flappy_ld.fs artifacts/flappy_ld/flappy_ld.pnr.json > artifacts/flappy_ld/pack.log 2>&1
grep -E "Max frequency" artifacts/flappy_ld/nextpnr.log | tail -2
sha256sum artifacts/flappy_ld/flappy_ld.fs
