#!/usr/bin/env bash
# WM verification, three stimuli, no hardware:
#   0. regenerate all oracle traces (stale traces silently validate old
#      behaviour — learned the hard way, EXP-0011)
#   1. build program+map, verify the reference model against the oracle
#   2. verify the HDL executor against the same oracle vectors (per segment)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 tools/gen_trace.py idlejump --frames 150 \
    --output artifacts/game_slice/trace_idlejump.jsonl >/dev/null
python3 tools/gen_trace.py leftwall --frames 150 \
    --output artifacts/game_slice/trace_leftwall.jsonl >/dev/null
python3 tools/wm_build.py
mkdir -p artifacts/wm
iverilog -g2005 -Iartifacts/wm -o artifacts/wm/tb_wm_core \
    hardware/wm/wm_core.v hardware/wm/sim/tb_wm_core.v
for t in baseline idlejump leftwall; do
    case $t in
        baseline) trace=artifacts/oracle_trace_120.jsonl ;;
        *) trace=artifacts/game_slice/trace_$t.jsonl ;;
    esac
    python3 tools/trace_to_mem.py $trace artifacts/game_slice
    artifacts/wm/tb_wm_core 2>/dev/null | grep -E '^(PASS|FAIL)' | tee artifacts/wm/sim_hdl_$t.log
    grep -q '^PASS' artifacts/wm/sim_hdl_$t.log
done
echo "wm: ALL PASS"
