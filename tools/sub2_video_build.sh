#!/usr/bin/env bash
# Demonstration only: S2 propagation on the HDMI display. Research bench stays
# the uart-only build.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
rm -f artifacts/substrate/video2.fs
yosys -p "read_verilog hardware/substrate/sub2_core.v hardware/substrate/sub2_video_top.v hardware/tangnano9k/video_e2/tmds_enc.v; synth_gowin -top sub2_video_top -json artifacts/substrate/video2.json" \
    > artifacts/substrate/video2_yosys.log 2>&1
nextpnr-himbaechel --json artifacts/substrate/video2.json \
    --write artifacts/substrate/video2.pnr.json --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C --vopt cst=hardware/substrate/sub_video.cst \
    --sdc hardware/substrate/sub_video.sdc --seed 9 --tmg-ripup \
    --report artifacts/substrate/video2_report.json \
    > artifacts/substrate/video2_nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/substrate/video2.fs artifacts/substrate/video2.pnr.json \
    > artifacts/substrate/video2_pack.log 2>&1
grep -E "Max frequency" artifacts/substrate/video2_nextpnr.log | tail -2
sha256sum artifacts/substrate/video2.fs
