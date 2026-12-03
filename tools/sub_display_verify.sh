#!/usr/bin/env bash
# Regression: the display must render every cell's state through the palette,
# with both clock domains active (27 MHz substrate, 126 MHz video).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
M=$(yosys-config --datdir)/gowin/cells_sim.v
iverilog -g2005 -Ihardware/substrate -Ihardware/tangnano9k/video_e2 \
    -o artifacts/substrate/tb_display_grid \
    hardware/substrate/sub_core.v hardware/substrate/uart_rx.v game_slice/uart_tx.v \
    hardware/substrate/sub_video_top.v hardware/substrate/sim/sim_top.v \
    hardware/tangnano9k/video_e2/tmds_enc.v \
    hardware/substrate/sim/tb_display_grid.v "$M"
artifacts/substrate/tb_display_grid 2>/dev/null | grep -E '^(PASS|FAIL|cells checked)' \
    | tee artifacts/substrate/display_check.log
grep -q '^PASS' artifacts/substrate/display_check.log
