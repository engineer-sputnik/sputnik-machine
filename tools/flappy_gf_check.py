#!/usr/bin/env python3
"""EXP-0044 Gravity Flip: table model (V = Sputnik's data) vs independent direct
computation, and HDL (iverilog) vs model, on the same button stimulus."""
import subprocess, sys, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, TableModel, step_independent, world, admissible
from machine.flappy.tables import V_GRAVITY_FLIP, write_variant, GAPS

D = "artifacts/flappy_gf"
write_variant(D, V_GRAVITY_FLIP)

def vn_gf(v, e):
    """Gravity Flip physics computed directly (not from the table)."""
    if e: return 12 if v < 8 else 4
    return max(2, v - 1) if v < 8 else min(14, v + 1)

def world_v(q):
    """Flappy 20 Hz world (W[0].next = 156), computed directly."""
    nxt, kind, event = world(q)
    return (156 if q == 0 else nxt), kind, event

def step_gf(s, b):
    e = 1 if (s["held"] == 0 and b == 1) else 0
    vn = vn_gf(s["v"], e)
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

def policy_gf(s):
    """Model-only demonstration policy: flip to hover around the upcoming gap centre."""
    c = GAPS[s["score"] % 3] + 30
    if s["held"] == 1: return 0
    falling = s["v"] >= 8
    if falling and s["y"] + 12 + (s["v"] - 8) * 3 >= c + 30: return 1
    if (not falling) and s["y"] - (8 - s["v"]) * 3 <= c - 30: return 1
    return 0

def run(policy, n, seed=None):
    rng = random.Random(seed) if seed is not None else None
    tm = TableModel(); tm.V = list(V_GRAVITY_FLIP)
    tm.W[0] = (156, tm.W[0][1], tm.W[0][2], tm.W[0][3])   # 20 Hz variant world
    s = dict(INIT); si = dict(INIT); bs = []; exp = []; ok = True
    for t in range(n):
        b = rng.randint(0, 1) if rng else policy(s)
        bs.append(b)
        s = tm.step(s, b); si = step_gf(si, b)
        ok &= (s == si)
        exp.append(dict(s))
    return ok, bs, exp

# 1) table model == direct computation: GF policy and random stimuli
ok1, bs1, exp1 = run(policy_gf, 3000)
ok2, _, _ = run(None, 3000, seed=7)
ok3, _, _ = run(None, 3000, seed=123)
print(f"GF table model == direct computation: policy {ok1}, random(7) {ok2}, random(123) {ok3}")
print(f"GF model with hover policy: final score {exp1[-1]['score']}, dead {exp1[-1]['dead']}")
# 2) HDL == model on the policy stimulus
Path(D, "stim_btn.txt").write_text("\n".join(map(str, bs1)) + "\n")
subprocess.run(["bash", "-c", "iverilog -g2012 -DFLAPPY_DIR='\"artifacts/flappy_gf\"' -o /tmp/tb_gf hardware/flappy/sim/tb_flappy_generic.v hardware/flappy/flappy_core.v"], capture_output=True, text=True)
out = subprocess.run(["/tmp/tb_gf"], capture_output=True, text=True).stdout
lines = [l.split() for l in out.splitlines() if l.startswith("T ")]
okh = len(lines) == 3000
for k, parts in enumerate(lines):
    d = {p.split("=")[0]: int(p.split("=")[1]) for p in parts[2:]}
    got = dict(q=d["q"], y=d["y"], v=d["v"], score=d["score"], dead=d["dead"], held=d["held"])
    if got != exp1[k]:
        okh = False; print("FAIL tick", k + 1, got, exp1[k]); break
print(("PASS: GF HDL == GF model over %d ticks" % len(lines)) if okh else "FAIL: HDL")
print("PASS: Gravity Flip" if (ok1 and ok2 and ok3 and okh) else "FAIL: Gravity Flip")
sys.exit(0 if (ok1 and ok2 and ok3 and okh) else 1)
