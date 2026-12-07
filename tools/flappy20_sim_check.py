#!/usr/bin/env python3
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, TableModel, press_policy, world, admissible
from machine.flappy.tables import W_entry, pack_W
# variant W: W[0].next=156
Wv = [W_entry(q) for q in range(480)]
Wv[0] = (156, Wv[0][1], Wv[0][2], Wv[0][3])
tm = TableModel(); tm.W = Wv
# independent variant model cross-check
def world_v(q):
    nxt, kind, event = world(q)
    if q == 0: nxt = 156
    return nxt, kind, event
def step_v(s, b):
    e = 1 if (s["held"]==0 and b==1) else 0
    vn = 2 if e else min(16, s["v"]+1)
    z = s["y"]+vn-8; yn = max(0,min(228,z)); boundary = z<=0 or z>=228 or vn>16
    qn = world_v(s["q"])[0]; _,kind,event = world_v(qn)
    coll = boundary or not admissible(kind,yn)
    if s["dead"]: ns = dict(INIT) if e else dict(s)
    else:
        inc = 1 if (event and not coll) else 0
        ns = dict(q=qn,y=yn,v=vn,score=(s["score"]+inc)&0xFFFF,dead=1 if coll else 0)
    ns["held"]=b; return ns
s=dict(INIT); bs=[]; exp=[]
for t in range(3000):
    b=press_policy(s); bs.append(b); s=tm.step(s,b); exp.append(dict(s))
# cross-check table vs independent variant
si=dict(INIT); okx=True
for b in bs:
    si=step_v(si,b)
Path('artifacts/flappy20/stim_btn.txt').write_text("\n".join(map(str,bs))+"\n")
si=dict(INIT)
for k,b in enumerate(bs):
    si=step_v(si,b)
    okx &= si==exp[k]
out=subprocess.run(["bash","-c","iverilog -g2005 -o /tmp/tb_f20 hardware/flappy/sim/tb_flappy20.v hardware/flappy/flappy_core.v && /tmp/tb_f20 2>/dev/null"],capture_output=True,text=True)
lines=[l.split() for l in out.stdout.splitlines() if l.startswith("T ")]
ok=len(lines)==3000
for k,parts in enumerate(lines):
    d={p.split("=")[0]:int(p.split("=")[1]) for p in parts[2:]}
    got=dict(q=d["q"],y=d["y"],v=d["v"],score=d["score"],dead=d["dead"],held=d["held"])
    if got!=exp[k]:
        ok=False; print("FAIL tick",k+1,got,exp[k]); break
print(f"variant table==independent(W0=156): {okx}; final score {exp[-1]['score']}")
print(("PASS: variant HDL == variant model over %d ticks"%len(lines)) if ok and okx else "FAIL")
sys.exit(0 if ok and okx else 1)
