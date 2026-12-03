#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
rm -f artifacts/substrate/uart3.fs
yosys -p "read_verilog hardware/substrate/sub3_core.v hardware/substrate/uart_rx.v game_slice/uart_tx.v hardware/substrate/sub3_uart_top.v; synth_gowin -top sub3_uart_top -json artifacts/substrate/uart3.json" \
    > artifacts/substrate/uart3_yosys.log 2>&1
nextpnr-himbaechel --json artifacts/substrate/uart3.json \
    --write artifacts/substrate/uart3.pnr.json --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C --vopt cst=hardware/substrate/sub_uart.cst \
    --freq 27 --report artifacts/substrate/uart3_report.json \
    > artifacts/substrate/uart3_nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/substrate/uart3.fs artifacts/substrate/uart3.pnr.json \
    > artifacts/substrate/uart3_pack.log 2>&1
grep -E "Max frequency" artifacts/substrate/uart3_nextpnr.log | tail -1
sha256sum artifacts/substrate/uart3.fs
