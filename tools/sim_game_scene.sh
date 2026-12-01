#!/usr/bin/env bash
# Integrated scene checks: logic-through-input-path vs oracle + render pixels.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p artifacts/game_slice
iverilog -g2005 -Igame_slice -o artifacts/game_slice/tb_logic \
    game_slice/player_core.v game_slice/game_scene.v game_slice/sim/tb_game_logic.v
iverilog -g2005 -Igame_slice -o artifacts/game_slice/tb_render \
    game_slice/player_core.v game_slice/game_scene.v game_slice/sim/tb_render.v
for t in baseline idlejump leftwall; do
    case $t in
        baseline) trace=artifacts/oracle_trace_120.jsonl ;;
        *) trace=artifacts/game_slice/trace_$t.jsonl
           [ -f "$trace" ] || python3 tools/gen_trace.py $t --frames 150 --output $trace ;;
    esac
    python3 tools/trace_to_mem.py $trace artifacts/game_slice
    artifacts/game_slice/tb_logic | tee artifacts/game_slice/sim_logic_$t.log
    grep -q '^PASS' artifacts/game_slice/sim_logic_$t.log
done
artifacts/game_slice/tb_render | tee artifacts/game_slice/sim_render.log
grep -q '^PASS' artifacts/game_slice/sim_render.log
echo "sim_game_scene: ALL PASS"
