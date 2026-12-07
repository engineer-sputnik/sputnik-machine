#!/usr/bin/env bash
# EXP-0046: S4 research bench bitstream (UART only). Usage: s4_build.sh [seed]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
SEED="${1:-1}"
rm -f artifacts/s4/s4.fs
yosys -p "read_verilog hardware/s4/s4_core.v hardware/s4/s4_loader.v hardware/s4/s4_uart_io.v hardware/s4/s4_top.v hardware/substrate/uart_rx.v game_slice/uart_tx.v; synth_gowin -top s4_top -json artifacts/s4/s4.json" > artifacts/s4/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/s4/s4.json --write artifacts/s4/s4.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=hardware/s4/s4.cst \
    --freq 27 --sdc hardware/s4/s4.sdc --seed "$SEED" --tmg-ripup --report artifacts/s4/report.json > artifacts/s4/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/s4/s4.fs artifacts/s4/s4.pnr.json > artifacts/s4/pack.log 2>&1
grep -E "Max frequency" artifacts/s4/nextpnr.log | tail -2
sha256sum artifacts/s4/s4.fs
