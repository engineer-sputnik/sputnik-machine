#!/usr/bin/env bash
# Controlled LUT-source experiments for wm_core (A of the review).
# Each variant is a minimal local edit of the same file; all are synthesized
# with identical settings. Reports LUT4/DFF/BSRAM/RAM16SDP4.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
OUT=experiments/wm_variants
mkdir -p $OUT /tmp/wmv
probe () {
    local name=$1 file=$2
    yosys -p "read_verilog -Iartifacts/wm $file /tmp/top_wm_probe.v; synth_gowin -top top_wm_probe -json /tmp/wmv/$name.json" \
        > $OUT/$name.yosys.log 2>&1
    nextpnr-himbaechel --json /tmp/wmv/$name.json --write /tmp/wmv/$name.pnr.json \
        --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C \
        --vopt cst=/tmp/probe.cst --freq 27 --report /tmp/wmv/$name.report.json \
        > $OUT/$name.nextpnr.log 2>&1
    python3 - "$name" <<'PY'
import json, sys
n = sys.argv[1]
r = json.load(open(f"/tmp/wmv/{n}.report.json"))
u = r["utilization"]
f = r["fmax"]
c = next(iter(f.values()))["achieved"]
print(f"{n:14s} LUT4={u['LUT4']['used']:5d} DFF={u['DFF']['used']:5d} "
      f"BSRAM={u['BSRAM']['used']:2d} LUTRAM={u.get('RAM16SDP4',{}).get('used',0):3d} "
      f"fmax={c:6.2f}")
PY
}
SRC=hardware/wm/wm_core.v
cp $SRC /tmp/wmv/v0_noreset.v
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/wmv/v0_noreset.v'); t = p.read_text()
t = t.replace("            for (si = 0; si < 64; si = si + 1) slots[si] <= 20'd0;\n", "")
p.write_text(t)
PY
cp $SRC /tmp/wmv/v1_nomap.v
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/wmv/v1_nomap.v'); t = p.read_text()
t = t.replace("wire map_bit = map_in_range ? map[mrow][mcol] : 1'b0;",
              "wire map_bit = 1'b0;")
p.write_text(t)
PY
cp $SRC /tmp/wmv/v2_oneread.v
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/wmv/v2_oneread.v'); t = p.read_text()
t = t.replace("wire signed [19:0] vb = slots[imm[5:0]];",
              "wire signed [19:0] vb = slots[srca];")
p.write_text(t)
PY
cp $SRC /tmp/wmv/v3_narrow.v
python3 - <<'PY'
import pathlib
p = pathlib.Path('/tmp/wmv/v3_narrow.v'); t = p.read_text()
# 12-bit slots: measures slot-width scaling (semantics broken, cost only)
t = t.replace("reg [19:0] slots [0:63];", "reg [11:0] slots [0:63];")
p.write_text(t)
PY
probe WM0_full      $SRC
probe WM0_noreset   /tmp/wmv/v0_noreset.v
probe WM0_nomap     /tmp/wmv/v1_nomap.v
probe WM0_oneread   /tmp/wmv/v2_oneread.v
probe WM0_narrow    /tmp/wmv/v3_narrow.v
