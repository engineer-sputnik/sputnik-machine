#!/usr/bin/env bash
# Directed semantics test: every opcode, jumps, NOP, HALT, in model and in both
# HDL executors (WM-0 and WM-1). Compares the complete slot file after HALT.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p artifacts/wm
python3 - <<'PY'
import sys, json
from pathlib import Path
sys.path.insert(0, '.')
from machine.wm_asm import Asm
from machine.wm_isa import ABI
from machine.wm_model import Machine
from machine.programs import sem_test
OUT = Path('artifacts/wm')
m = Asm(abi=ABI); sem_test.build(m)
rom = m.link()
(OUT / 'sem_rom.mem').write_text("\n".join(m.rom_hex()) + "\n")
rows = [int(l, 16) for l in (OUT / 'map.mem').read_text().split()]
mach = Machine(rom, rows); mach.reset()
mach.slots[ABI['cold']] = 1
mach.slots[ABI['in_left']] = 0
mach.slots[ABI['in_right']] = 1
mach.slots[ABI['in_jump']] = 0
mach.run_frame()
(OUT / 'sem_model.txt').write_text(" ".join(str(v) for v in mach.slots) + "\n")
print(f"model: {len(m.slots)} slots, program {len(rom)} words")
PY
iverilog -g2005 -Ihardware/wm -o artifacts/wm/tb_sem0 \
    hardware/wm/wm_core.v hardware/wm/sim/tb_wm_sem.v
iverilog -g2005 -Ihardware/wm -o artifacts/wm/tb_sem1 \
    hardware/wm/wm_core_v1.v hardware/wm/sim/tb_wm_sem_v1.v
artifacts/wm/tb_sem0 2>/dev/null | grep '^SLOTS' | sed 's/^SLOTS //' > artifacts/wm/sem_wm0.txt
artifacts/wm/tb_sem1 2>/dev/null | grep '^SLOTS' | sed 's/^SLOTS //' > artifacts/wm/sem_wm1.txt
python3 - <<'PY'
from pathlib import Path
def load(p):
    return [int(x) for x in Path(p).read_text().split()]
model = load('artifacts/wm/sem_model.txt')
ok = True
for name in ('wm0', 'wm1'):
    hw = load(f'artifacts/wm/sem_{name}.txt')
    if len(hw) != len(model):
        print(f"FAIL {name}: slot count {len(hw)} != {len(model)}"); ok = False; continue
    diff = [(i, a, b) for i, (a, b) in enumerate(zip(hw, model)) if a != b]
    if diff:
        print(f"FAIL {name}: {len(diff)} slot(s) differ, first: {diff[:5]}")
        ok = False
    else:
        print(f"PASS {name}: all {len(model)} slots match the reference model")
raise SystemExit(0 if ok else 1)
PY
