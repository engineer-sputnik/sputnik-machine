#!/usr/bin/env bash
# Main research bench: S1 + UART, single 27 MHz domain, no video.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
rm -f artifacts/substrate/uart.fs
mkdir -p artifacts/substrate
yosys -p "read_verilog hardware/substrate/sub_core.v hardware/substrate/uart_rx.v game_slice/uart_tx.v hardware/substrate/sub_uart_top.v; synth_gowin -top sub_uart_top -json artifacts/substrate/uart.json" \
    > artifacts/substrate/uart_yosys.log 2>&1
nextpnr-himbaechel --json artifacts/substrate/uart.json \
    --write artifacts/substrate/uart.pnr.json --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C --vopt cst=hardware/substrate/sub_uart.cst \
    --freq 27 --report artifacts/substrate/uart_report.json \
    > artifacts/substrate/uart_nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/substrate/uart.fs artifacts/substrate/uart.pnr.json \
    > artifacts/substrate/uart_pack.log 2>&1
grep -E "Max frequency" artifacts/substrate/uart_nextpnr.log | tail -1
python3 -c "
import json; r=json.load(open('artifacts/substrate/uart_report.json'))
print('resources:', {k:v['used'] for k,v in r['utilization'].items() if v['used']})"
sha256sum artifacts/substrate/uart.fs
