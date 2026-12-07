#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 -m unittest discover -s verification -v
python3 tools/oracle_trace.py --frames 120 --output artifacts/oracle_trace_120.jsonl
python3 - <<'PY'
import json
from pathlib import Path
path = Path('artifacts/oracle_trace_120.jsonl')
frames = [json.loads(line) for line in path.read_text().splitlines()]
assert len(frames) == 121
assert frames[0]['state']['frame'] == 0
assert frames[-1]['state']['frame'] == 120
print('trace: 121 deterministic snapshots validated')
PY
bash tools/sim_video_e2.sh
bash tools/sim_game_slice.sh
bash tools/sim_game_scene.sh
bash tools/wm_verify.sh
bash tools/sub_verify.sh
bash tools/sub_step_verify.sh
python3 tools/sub2_sim_check.py
python3 tools/sub2p_sim_check.py
python3 tools/sub3_sim_check.py
python3 tools/sub3_exp0024_sort_transfer.py | grep -q "left : 160 runs | free-medium transport ok=56/56"
python3 tools/sub3_exp0026_compare.py model | grep -q "PASS: equality recognised"
python3 tools/sub3_exp0025_compose.py model | grep -q "PASS: path then marker"
python3 tools/sub3_exp0027_popcount.py model | grep -q "PASS: equal popcount"
python3 tools/sub3_exp0028_parity_csp.py | grep -q "PASS: knob representation"
python3 tools/sub3_exp0029_forest_abstract.py | grep -q "PASS: constraint-object forest"
python3 tools/sub4_exp0030_csp.py quick | grep -q "PASS: reviewer"
python3 tools/sub4_exp0030_geometry.py | tail -1 | grep -q "PASS: configurable geometry"
python3 tools/sub3_exp0029_forest_knobs.py | grep -q "19.5% of solvable"
python3 tools/sub4_exp0031_stability.py | grep -q "PASS: one P/T"
python3 tools/sub4_exp0032_possibilities.py | grep -q "PASS: possibilities"
python3 tools/sub4_exp0033_conditional.py | grep -q "PASS: conditional copies exact"
python3 tools/sub4_exp0034_diagnosis.py | grep -q "PASS: shared diagnosis"
python3 tools/sub4_exp0035_experiment.py | grep -q "PASS: one-space diagnosis"
python3 tools/sub4_exp0035b_factcycle.py | grep -q "PASS: fact-conditioned"
python3 tools/sub4_exp0036_unknown.py | grep -q "PASS: active identification"
python3 tools/sub4_exp0037_factorized.py | grep -q "PASS: split choice"
python3 tools/sub4_exp0038_memory.py | grep -q "PASS: memory-system"
python3 tools/sub4_exp0039_sequence.py | grep -q "PASS: delayed sequence"
python3 tools/sub4_exp0040_gain_loss.py | grep -q "PASS: Gain/Loss"
python3 tools/sub4_exp0041_decision_sets.py | grep -q "PASS: admissible decision"
python3 tools/flappy_exp0043.py | grep -q "PASS: table network"
python3 tools/flappy_sim_check.py | grep -q "PASS: HDL table network"
python3 tools/flappy20_sim_check.py | grep -q "PASS: variant HDL"
python3 tools/flappy_gf_check.py | grep -q "PASS: Gravity Flip"
python3 tools/flappy_ld_check.py | grep -q "PASS: EXP-0045 loader"
python3 tools/flappy_gfi_check.py | grep -q "PASS: Gravity Flip Inertia"
python3 tools/sub4_sim_check.py | grep -q "PASS: EXP-0046 S4 bench"
