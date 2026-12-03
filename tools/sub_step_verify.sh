#!/usr/bin/env bash
# Regression for the step handshake: each 'G' = exactly one generation.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
iverilog -g2005 -Ihardware/substrate -o artifacts/substrate/tb_step \
    hardware/substrate/sim/tb_step.v hardware/substrate/sub_uart_top.v \
    hardware/substrate/sub_core.v hardware/substrate/uart_rx.v game_slice/uart_tx.v
artifacts/substrate/tb_step 2>/dev/null | grep -E '^(PASS|FAIL)' | tee artifacts/substrate/step_check.log
grep -q '^PASS' artifacts/substrate/step_check.log
