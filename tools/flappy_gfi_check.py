#!/usr/bin/env python3
"""EXP-0045: Gravity Flip Inertia — reviewer's V table as data. Table model vs direct
computation; reviewer's policy (3000 ticks, 31 obstacles, no collision); HDL == model."""
import subprocess, sys, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, TableModel, world, admissible
from machine.flappy.tables import V_GRAVITY_FLIP_INERTIA as VGFI, write_variant, GAPS

D = "artifacts/flappy_gfi"
write_variant(D, VGFI)

def vn_gfi(v, e):
    """Direct computation: gravity +-1/tick toward +-8 (cap 16/0); a press flips only when
    |vy|>=6 or vy==0 and sets vy to -+1; otherwise the press is ignored."""
    base = max(0, v - 1) if v < 8 else min(16, v + 1)
    if e and (v <= 2 or v == 8 or v >= 14):
        return 9 if v <= 2 else 7
    return base

def world_v(q):
    nxt, kind, event = world(q)
    return (156 if q == 0 else nxt), kind, event

def step_gfi(s, b):
    e = 1 if (s["held"] == 0 and b == 1) else 0
    vn = vn_gfi(s["v"], e)
    z = s["y"] + vn - 8
    yn = max(0, min(228, z)); boundary = z <= 0 or z >= 228 or vn > 16
    qn = world_v(s["q"])[0]; _, kind, event = world_v(qn)
    coll = boundary or not admissible(kind, yn)
    if s["dead"]:
        ns = dict(INIT) if e else dict(s)
    else:
        inc = 1 if (event and not coll) else 0
        ns = dict(q=qn, y=yn, v=vn, score=(s["score"] + inc) & 0xFFFF, dead=1 if coll else 0)
    ns["held"] = b
    return ns

def policy_reviewer(s):
    target = GAPS[s["score"] % 3] + 22
    if s["held"] == 1 or abs(s["v"] - 8) < 6: return 0
    if s["v"] >= 8: return 1 if s["y"] >= target else 0
    return 1 if s["y"] <= target else 0

def run(policy, n, seed=None):
    rng = random.Random(seed) if seed is not None else None
    tm = TableModel(); tm.V = list(VGFI)
    tm.W[0] = (156, tm.W[0][1], tm.W[0][2], tm.W[0][3])
    s = dict(INIT); si = dict(INIT); bs = []; exp = []; ok = True
    for t in range(n):
        b = rng.randint(0, 1) if rng else policy(s)
        bs.append(b); s = tm.step(s, b); si = step_gfi(si, b); ok &= (s == si); exp.append(dict(s))
    return ok, bs, exp

ok1, bs1, exp1 = run(policy_reviewer, 3000)
ok2, _, _ = run(None, 3000, seed=5)
ok3, _, _ = run(None, 3000, seed=99)
# switch spacing of the reviewer's policy: presses per surviving run and min ticks between effective flips
presses = [i for i, b in enumerate(bs1) if b == 1 and exp1[i-1]["held"] == 0 and exp1[i-1]["dead"] == 0] if len(bs1) else []
gaps = [b - a for a, b in zip(presses, presses[1:])]
print(f"GFI table == direct computation: reviewer policy {ok1}, random(5) {ok2}, random(99) {ok3}")
print(f"reviewer policy: final score {exp1[-1]['score']}, dead {exp1[-1]['dead']}, presses {len(presses)}, min ticks between presses {min(gaps) if gaps else None}")
Path(D, "stim_btn.txt").write_text("\n".join(map(str, bs1)) + "\n")
subprocess.run(["bash", "-c", "iverilog -g2012 -DFLAPPY_DIR='\"artifacts/flappy_gfi\"' -o /tmp/tb_gfi hardware/flappy/sim/tb_flappy_generic.v hardware/flappy/flappy_core.v"], capture_output=True, text=True)
out = subprocess.run(["/tmp/tb_gfi"], capture_output=True, text=True).stdout
lines = [l.split() for l in out.splitlines() if l.startswith("T ")]
okh = len(lines) == 3000
for k, parts in enumerate(lines):
    d = {p.split("=")[0]: int(p.split("=")[1]) for p in parts[2:]}
    got = dict(q=d["q"], y=d["y"], v=d["v"], score=d["score"], dead=d["dead"], held=d["held"])
    if got != exp1[k]: okh = False; print("FAIL tick", k + 1, got, exp1[k]); break
print(("PASS: GFI HDL == GFI model over %d ticks" % len(lines)) if okh else "FAIL: HDL")
ok = ok1 and ok2 and ok3 and okh and exp1[-1]["score"] == 31 and exp1[-1]["dead"] == 0
print("PASS: Gravity Flip Inertia" if ok else "FAIL: Gravity Flip Inertia")
sys.exit(0 if ok else 1)
