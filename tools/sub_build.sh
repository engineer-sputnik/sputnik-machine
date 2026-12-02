#!/usr/bin/env bash
# Build the (fixed) substrate bitstream for the current data files.
# Data files must already be written by tools/sub_flash_config.py.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p artifacts/substrate
yosys -p "read_verilog hardware/substrate/sub_core.v hardware/substrate/sub_top.v; synth_gowin -top sub_top -json artifacts/substrate/sub.json" \
    > artifacts/substrate/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/substrate/sub.json \
    --write artifacts/substrate/sub.pnr.json --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C --vopt cst=hardware/substrate/sub.cst \
    --freq 27 --report artifacts/substrate/report.json \
    > artifacts/substrate/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/substrate/sub.fs artifacts/substrate/sub.pnr.json \
    > artifacts/substrate/gowin_pack.log 2>&1
grep -E "Max frequency" artifacts/substrate/nextpnr.log | tail -1
python3 -c "
import json; r=json.load(open('artifacts/substrate/report.json'))
print({k:v['used'] for k,v in r['utilization'].items() if v['used']})"
sha256sum artifacts/substrate/sub.fs
