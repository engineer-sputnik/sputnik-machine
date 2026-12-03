#!/usr/bin/env python3
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2_model import wavefront_table, step, make_init
OUT = Path("artifacts/substrate")
table = [int(l, 16) for l in (OUT/"rules2.mem").read_text().split()]
cells = [int(l, 16) for l in (OUT/"init2.mem").read_text().split()]
out = subprocess.run(["bash", "-c",
    "iverilog -g2005 -Ihardware/substrate -o /tmp/tb_sub2 "
    "hardware/substrate/sim/tb_sub2.v hardware/substrate/sub2_uart_top.v "
    "hardware/substrate/sub2_core.v hardware/substrate/uart_rx.v "
    "game_slice/uart_tx.v && /tmp/tb_sub2 2>/dev/null"],
    capture_output=True, text=True)
lines = [l.split() for l in out.stdout.splitlines() if l.startswith("GEN")]
ok = True
for k, parts in enumerate(lines):
    gen = int(parts[1]); flat = int(parts[2], 16)
    hw = [(flat >> (2*i)) & 3 for i in range(64)]
    cells = step(table, cells)
    if hw != cells:
        ok = False
        print(f"FAIL gen {gen}: first diff",
              [(i, a, b) for i, (a, b) in enumerate(zip(hw, cells)) if a != b][:4])
        break
print(("PASS: S2 HDL matches model over %d generations" % len(lines)) if ok else "FAIL")
sys.exit(0 if ok and len(lines) >= 15 else 1)
