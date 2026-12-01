#!/usr/bin/env bash
# E1 synthesis flow: yosys -> nextpnr-himbaechel(gowin) -> gowin_pack.
# Produces artifacts/blink.{json,pnr.json,fs} + resource/timing reports.
# Does NOT flash. Run inside `nix develop`.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p artifacts/blink
yosys -p "read_verilog hardware/tangnano9k/blink.v; synth_gowin -top blink -json artifacts/blink/blink.json" \
    > artifacts/blink/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/blink/blink.json \
    --write artifacts/blink/blink.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C \
    --vopt cst=hardware/tangnano9k/tangnano9k.cst \
    --freq 27 \
    --report artifacts/blink/report.json \
    > artifacts/blink/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/blink/blink.fs artifacts/blink/blink.pnr.json \
    > artifacts/blink/gowin_pack.log 2>&1
echo "== yosys cells =="
grep -A20 "Printing statistics" artifacts/blink/yosys.log | tail -20
echo "== nextpnr utilization/timing =="
tail -25 artifacts/blink/nextpnr.log
sha256sum artifacts/blink/blink.fs
