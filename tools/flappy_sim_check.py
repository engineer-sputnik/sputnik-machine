#!/usr/bin/env python3
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, TableModel, press_policy
tm = TableModel(); s = dict(INIT); exp = []
for t in range(3000):
    b = press_policy(s); s = tm.step(s, b); exp.append(s)
out = subprocess.run(["bash","-c",
    "iverilog -g2005 -o /tmp/tb_flappy hardware/flappy/sim/tb_flappy.v hardware/flappy/flappy_core.v "
    "&& /tmp/tb_flappy 2>/dev/null"], capture_output=True, text=True)
lines = [l.split() for l in out.stdout.splitlines() if l.startswith("T ")]
ok = len(lines) == 3000
for k, parts in enumerate(lines):
    d = {p.split("=")[0]: int(p.split("=")[1]) for p in parts[2:]}
    e = exp[k]
    got = dict(q=d["q"], y=d["y"], v=d["v"], score=d["score"], dead=d["dead"], held=d["held"])
    if got != e:
        ok = False
        print("FAIL tick", k+1, "got", got, "exp", e); break
print(("PASS: HDL table network == contract model over %d ticks" % len(lines)) if ok else "FAIL")
sys.exit(0 if ok else 1)
