#!/usr/bin/env python3
import subprocess, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2p_model import build_table, run
OUT = Path("artifacts/substrate")
case = json.loads((OUT/"case2p.json").read_text())
table = build_table()
_, hist = run(table, case["a"], case["b"], set(case["obstacles"]),
              case["t_switch"], case["t_stop"])
out = subprocess.run(["bash","-c",
    "iverilog -g2005 -Ihardware/substrate -o /tmp/tb_sub2p "
    "hardware/substrate/sim/tb_sub2p.v hardware/substrate/sub2p_uart_top.v "
    "hardware/substrate/sub2p_core.v hardware/substrate/uart_rx.v "
    "game_slice/uart_tx.v && /tmp/tb_sub2p 2>/dev/null"],
    capture_output=True, text=True)
lines = [l.split() for l in out.stdout.splitlines() if l.startswith("GEN")]
ok = len(lines) == len(hist)
for k, parts in enumerate(lines):
    flat = int(parts[2], 16)
    hw = [(flat >> (5*i)) & 31 for i in range(64)]
    if hw != hist[k]:
        ok = False
        print("FAIL gen", k+1, [(i,a,b) for i,(a,b) in enumerate(zip(hw,hist[k])) if a!=b][:4])
        break
print(("PASS: S2-path HDL matches model over %d generations" % len(lines)) if ok else "FAIL")
sys.exit(0 if ok else 1)
