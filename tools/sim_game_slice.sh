#!/usr/bin/env bash
# E2 gameplay slice: oracle trace -> vectors -> RTL simulation comparison.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p artifacts/game_slice
iverilog -g2005 -Igame_slice -o artifacts/game_slice/tb_player \
    game_slice/player_core.v game_slice/sim/tb_player_core.v
for t in baseline idlejump leftwall; do
    case $t in
        baseline) trace=artifacts/oracle_trace_120.jsonl ;;
        *) python3 tools/gen_trace.py $t --frames 150 \
               --output artifacts/game_slice/trace_$t.jsonl
           trace=artifacts/game_slice/trace_$t.jsonl ;;
    esac
    python3 tools/trace_to_mem.py $trace artifacts/game_slice
    artifacts/game_slice/tb_player | tee artifacts/game_slice/sim_player_$t.log
    grep -q '^PASS' artifacts/game_slice/sim_player_$t.log
done
echo "sim_game_slice: ALL PASS"
