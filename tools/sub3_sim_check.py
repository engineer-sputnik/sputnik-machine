#!/usr/bin/env python3
import subprocess, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import tables, step
OUT = Path("artifacts/substrate")
case = json.loads((OUT/"case3.json").read_text())
(OUT / "stop.mem").write_text("0000\n")   # sim runs free; freezes are physical
P, T = tables()
cells = [int(l,16) for l in (OUT/"init3.mem").read_text().split()]
hist = []
for _ in range(150):
    cells = step(P, T, cells)
    hist.append(list(cells))
out = subprocess.run(["bash","-c",
    "iverilog -g2005 -Ihardware/substrate -o /tmp/tb_sub3 "
    "hardware/substrate/sim/tb_sub3.v hardware/substrate/sub3_uart_top.v "
    "hardware/substrate/sub3_core.v hardware/substrate/uart_rx.v "
    "game_slice/uart_tx.v && /tmp/tb_sub3 2>/dev/null"],
    capture_output=True, text=True)
lines = [l.split() for l in out.stdout.splitlines() if l.startswith("GEN")]
ok = len(lines) == 150
for k, parts in enumerate(lines):
    flat = int(parts[2], 16)
    hw = [(flat >> (4*i)) & 15 for i in range(64)]
    if hw != hist[k]:
        ok = False
        print("FAIL gen", k+1, [(i,a,b) for i,(a,b) in enumerate(zip(hw,hist[k])) if a!=b][:4])
        break
print(("PASS: S3 HDL matches model over %d generations" % len(lines)) if ok else "FAIL")
sys.exit(0 if ok else 1)
