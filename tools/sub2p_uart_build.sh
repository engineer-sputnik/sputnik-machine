#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
rm -f artifacts/substrate/uart2p.fs
yosys -p "read_verilog hardware/substrate/sub2p_core.v hardware/substrate/uart_rx.v game_slice/uart_tx.v hardware/substrate/sub2p_uart_top.v; synth_gowin -top sub2p_uart_top -json artifacts/substrate/uart2p.json" \
    > artifacts/substrate/uart2p_yosys.log 2>&1
nextpnr-himbaechel --json artifacts/substrate/uart2p.json \
    --write artifacts/substrate/uart2p.pnr.json --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C --vopt cst=hardware/substrate/sub_uart.cst \
    --freq 27 --report artifacts/substrate/uart2p_report.json \
    > artifacts/substrate/uart2p_nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/substrate/uart2p.fs artifacts/substrate/uart2p.pnr.json \
    > artifacts/substrate/uart2p_pack.log 2>&1
grep -E "Max frequency" artifacts/substrate/uart2p_nextpnr.log | tail -1
sha256sum artifacts/substrate/uart2p.fs
