#!/usr/bin/env bash
# E2 model+simulation checks (no hardware):
# 1) independent Python TMDS reference -> vectors
# 2) RTL TMDS encoder vs vectors (iverilog)
# 3) raster geometry self-check (iverilog)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
V=hardware/tangnano9k/video_e2
mkdir -p artifacts/video_e2
python3 tools/tmds_ref.py 4096 > artifacts/video_e2/tmds_vectors.txt
iverilog -g2005 -o artifacts/video_e2/tb_tmds $V/tmds_enc.v $V/sim/tb_tmds_enc.v
iverilog -g2005 -o artifacts/video_e2/tb_raster $V/video_timing.v $V/sim/tb_video_timing.v
artifacts/video_e2/tb_tmds | tee artifacts/video_e2/sim_tmds.log
artifacts/video_e2/tb_raster | tee artifacts/video_e2/sim_raster.log
grep -q '^PASS' artifacts/video_e2/sim_tmds.log
grep -q '^PASS' artifacts/video_e2/sim_raster.log
echo "sim_video_e2: ALL PASS"
