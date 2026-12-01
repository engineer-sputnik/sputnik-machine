#!/usr/bin/env bash
# E2 video test bitstream: yosys -> nextpnr-himbaechel(gowin) -> gowin_pack.
# Does NOT flash. Run inside `nix develop` after tools/sim_video_e2.sh.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
V=hardware/tangnano9k/video_e2
mkdir -p artifacts/video_e2
yosys -p "read_verilog $V/tmds_enc.v $V/video_timing.v $V/top_video_test.v; synth_gowin -top top_video_test -json artifacts/video_e2/video_test.json" \
    > artifacts/video_e2/yosys.log 2>&1
nextpnr-himbaechel --json artifacts/video_e2/video_test.json \
    --write artifacts/video_e2/video_test.pnr.json \
    --device GW1NR-LV9QN88PC6/I5 \
    --vopt family=GW1N-9C \
    --vopt cst=$V/video_test.cst \
    --freq 27 \
    --report artifacts/video_e2/report.json \
    > artifacts/video_e2/nextpnr.log 2>&1
gowin_pack -d GW1N-9C -o artifacts/video_e2/video_test.fs artifacts/video_e2/video_test.pnr.json \
    > artifacts/video_e2/gowin_pack.log 2>&1
echo "== nextpnr timing =="
grep -E "Max frequency" artifacts/video_e2/nextpnr.log
echo "== utilization (nonzero) =="
python3 - <<'PY'
import json
r = json.load(open('artifacts/video_e2/report.json'))
for k, v in sorted(r['utilization'].items()):
    if v['used']:
        print(f"{k:16s} {v['used']:6d} / {v['available']}")
for k, v in r.get('fmax', {}).items():
    print('fmax:', k, v)
PY
sha256sum artifacts/video_e2/video_test.fs
