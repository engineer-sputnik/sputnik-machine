#!/usr/bin/env python3
"""EXP-0043 verification: table model == independent contract model; C1-C9 scenarios;
reviewer press-policy trajectory; world wrap 479->192. Writes data tables."""
import random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, step_independent, TableModel, press_policy, world
from machine.flappy.tables import write_all


def traj(model, n, policy=None, inputs=None):
    s = dict(INIT); hist = [dict(s)]
    for t in range(n):
        b = policy(s) if policy else (inputs[t] if inputs else 0)
        s = model.step(s, b) if isinstance(model, TableModel) else step_independent(s, b)
        hist.append(dict(s))
    return hist


def main():
    write_all()
    tm = TableModel()
    # 1) press-policy trajectory 3000 ticks: table == independent
    h_t = traj(tm, 3000, policy=press_policy)
    h_i = traj(None, 3000, policy=press_policy)
    ok_traj = h_t == h_i
    passes = sum(1 for s in h_i[1:] if s["score"] > 0) 
    scores = [s["score"] for s in h_i]
    obstacles_passed = max(scores)
    print(f"press-policy 3000 ticks: table==independent {ok_traj}; final score {scores[-1]}; "
          f"max score {obstacles_passed}; dead at end {h_i[-1]['dead']}")
    # 2) random inputs 20000 steps
    rng = random.Random(43)
    s_t = dict(INIT); s_i = dict(INIT); ok_rand = True
    for _ in range(20000):
        b = rng.randrange(2)
        s_t = tm.step(s_t, b); s_i = step_independent(s_i, b)
        ok_rand &= s_t == s_i
    print(f"random 20000 steps: table==independent {ok_rand}")
    # 3) C1-C9 scenarios (independent model)
    C = {}
    s = dict(INIT); h = traj(None, 60, inputs=[0]*60)
    C["C1 fall"] = all(h[i+1]["y"] >= h[i]["y"] for i in range(20)) and h[-1]["dead"] == 1
    s = dict(INIT); h = traj(None, 10, inputs=[0]*5+[1]+[0]*4)
    C["C2 flap"] = h[6]["v"] < 8 and h[7]["y"] < h[6]["y"]
    # C3 obstacle motion via world x
    from machine.flappy.tables import obstacles_at
    o1 = obstacles_at(150); o2 = obstacles_at(151)
    C["C3 obstacle moves left"] = bool(o1) and bool(o2) and o2[0][0] < o1[0][0]
    # C4 collision -> dead, frozen
    s = dict(INIT); h = traj(None, 200, inputs=[0]*200)
    di = next(i for i,s in enumerate(h) if s["dead"])
    C["C4 collision dead+frozen"] = h[di]["dead"]==1 and h[di+1]["y"]==h[di]["y"] and h[di+1]["q"]==h[di]["q"]
    # C5 single scoring on pass
    s = dict(INIT); h = traj(None, 3000, policy=press_policy)
    incs = [h[i+1]["score"]-h[i]["score"] for i in range(len(h)-1)]
    C["C5 score +1 once"] = all(d in (0,1) for d in incs)
    # C6 restart
    s = dict(INIT); h = traj(None, 200, inputs=[0]*200)
    di = next(i for i,s in enumerate(h) if s["dead"])
    inp = [0]*di + [1] + [0]*5
    h2 = traj(None, di+6, inputs=inp)
    C["C6 restart"] = h2[di+1]["q"]==0 and h2[di+1]["y"]==120 and h2[di+1]["score"]==0 and h2[di+1]["dead"]==0
    # C7 determinism
    C["C7 determinism"] = traj(None,3000,policy=press_policy)==traj(None,3000,policy=press_policy)
    # C8 no spontaneous flap
    s=dict(INIT); h=traj(None,30,inputs=[0]*30)
    C["C8 no spontaneous"] = all(h[i]["v"]>=8 or h[i]["dead"] for i in range(1,len(h)))
    # C9 world wrap
    C["C9 wrap 479->192"] = world(479)[0]==192
    # hold button: e only on edge
    s=dict(INIT); h=traj(None,6,inputs=[1,1,1,1,1,1])
    C["hold no repeat"] = h[1]["v"]==2 and h[2]["v"]==3   # first flap v=2, then gravity (held=1)
    for k,v in C.items():
        print(f"  {k:24s}: {'PASS' if v else 'FAIL'}")
    ok = ok_traj and ok_rand and all(C.values())
    print("PASS: table network == contract; C1-C9 verified" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
