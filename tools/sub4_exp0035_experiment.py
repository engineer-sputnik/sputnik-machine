#!/usr/bin/env python3
"""EXP-0035: diagnosis + candidate usefulness in ONE space (no intermediate freezing).
Group hypotheses by the address of the shared candidate prediction p[v]; per group
OR(H) then AND with p[v]; Some[v]=OR over groups; D=AND(Some0,Some1). Structural grouping.
Candidates: passive observe X/Y/Z (if unknown); force X=0 observe Z; force B=0 observe Y.
Then a full active-research cycle against a hidden-state environment."""
import itertools, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import run4
from sub4_exp0031_stability import tables
from sub4_exp0034_diagnosis import gate_thr, evaluate, admissible, C0, C1

ORIG = [("AND", "A", "B"), ("OR", "B", "C"), ("OR", 0, "C")]
NAMES = ["X", "Y", "Z"]


class Space:
    def __init__(self):
        self.P, self.T = tables()
        self.C = [[None] * 4 for _ in range(64)]; self.st = [0] * 64
        self.st[C1] = 2; self.C[C1] = [C1, None, None, None]
        self.n = 2; self.memo = {}
    def elem(self, thr, ports, merge=True):
        key = (thr, tuple(sorted(ports)))
        if merge and key in self.memo: return self.memo[key]
        if self.n >= 64: raise OverflowError("S4 capacity exceeded")
        i = self.n; self.n += 1
        self.st[i] = thr + 1
        self.C[i] = list(ports) + [None] * (4 - len(ports))
        if merge: self.memo[key] = i
        return i
    def tree(self, ids, thr=1):
        ids = list(ids)
        if len(ids) == 1: return ids[0]
        while len(ids) > 4:
            nxt = []
            for k in range(0, len(ids), 4):
                nxt.append(self.elem(thr, ids[k:k + 4]))
            ids = nxt
        return self.elem(thr, ids) if ids else None


def diagnosis(sp, circuit, obs):
    """returns H[h] and gate prediction ids[(h,g,v)] (merged)."""
    H = []; gid = {}
    for h in range(8):
        val = {"A": (h >> 2) & 1, "B": (h >> 1) & 1, "C": h & 1}
        g = {}
        for gi, (op, i1, i2) in enumerate(circuit):
            for v in (0, 1):
                s1 = (C1 if val[i1] == 1 else C0) if i1 in val else g[(i1, 1)]
                s0 = (C1 if val[i1] == 0 else C0) if i1 in val else g[(i1, 0)]
                t1 = (C1 if val[i2] == 1 else C0) if i2 in val else g[(i2, 1)]
                t0 = (C1 if val[i2] == 0 else C0) if i2 in val else g[(i2, 0)]
                g[(gi, v)] = sp.elem(gate_thr(op, v), [s1, t1] if v == 1 else [s0, t0])
                gid[(h, gi, v)] = g[(gi, v)]
        ports = [C1 if obs[gi] is None else g[(gi, obs[gi])] for gi in range(3)]
        i = sp.n; sp.n += 1; sp.st[i] = 4; sp.C[i] = ports + [None]   # H never merged
        H.append(i)
    return H, gid


def candidate_predictions(sp, circuit, force, target):
    """dual prediction elements of `target` under `force` (node->value), merged in same space."""
    pid = {}
    for h in range(8):
        val = {"A": (h >> 2) & 1, "B": (h >> 1) & 1, "C": h & 1}
        val.update(force)
        g = {}
        for gi, (op, i1, i2) in enumerate(circuit):
            if gi in force:                                   # forced gate output -> constants
                g[(gi, 1)] = C1 if force[gi] == 1 else C0
                g[(gi, 0)] = C1 if force[gi] == 0 else C0
                val[gi] = force[gi]
            else:
                for v in (0, 1):
                    s1 = (C1 if val[i1] == 1 else C0) if i1 in val else g[(i1, 1)]
                    s0 = (C1 if val[i1] == 0 else C0) if i1 in val else g[(i1, 0)]
                    t1 = (C1 if val[i2] == 1 else C0) if i2 in val else g[(i2, 1)]
                    t0 = (C1 if val[i2] == 0 else C0) if i2 in val else g[(i2, 0)]
                    g[(gi, v)] = sp.elem(gate_thr(op, v), [s1, t1] if v == 1 else [s0, t0])
            if gi == target:
                for v in (0, 1): pid[(h, v)] = g[(gi, v)]
    return pid


def usefulness(sp, H, pid):
    some = []
    for v in (0, 1):
        groups = {}
        for h in range(8): groups.setdefault(pid[(h, v)], []).append(h)
        terms = []
        for addr, hs in groups.items():
            orH = sp.tree([H[h] for h in hs], 1)
            terms.append(sp.elem(2, [orH, addr]))
        some.append(sp.tree(terms, 1))
    return sp.elem(2, some)


def candidates(obs):
    cs = []
    for g in range(3):
        if obs[g] is None: cs.append(("passive", g, {}, g))
    cs.append(("force", "X=0->Z", {0: 0}, 2))     # force gate0 (X) = 0, observe Z
    cs.append(("force", "B=0->Y", {"B": 0}, 1))   # force B = 0, observe Y
    return cs


def cand_result(circuit, h, force, target):
    val = {"A": (h >> 2) & 1, "B": (h >> 1) & 1, "C": h & 1}; val.update(force)
    out = []
    for gi, (op, i1, i2) in enumerate(circuit):
        if gi in force:
            r = force[gi]
        else:
            x = val[i1] if i1 in val else out[i1]; y = val[i2] if i2 in val else out[i2]
            r = int((x and y) if op == "AND" else (x or y))
        out.append(r); val[gi] = r
    return out[target]


def part_a():
    checks = 0; ok = 0; useful_passive = 0; useful_force = 0; maxn = 0
    for obs in itertools.product((None, 0, 1), repeat=3):
        adm = admissible(ORIG, obs)
        for kind, name, force, target in candidates(obs):
            sp = Space()
            H, gid = diagnosis(sp, ORIG, obs)
            pid = candidate_predictions(sp, ORIG, force, target)
            D = usefulness(sp, H, pid)
            fin = run4(sp.P, sp.T, sp.C, sp.st, 30)[-1]
            machine = fin[D] >= 2
            ref = len({cand_result(ORIG, h, force, target) for h in adm}) > 1
            checks += 1; ok += machine == ref; maxn = max(maxn, sp.n)
            useful_passive += machine and kind == "passive"
            useful_force += machine and kind == "force"
    print(f"candidate checks {ok}/{checks}; useful passive {useful_passive}, useful interventions {useful_force}; "
          f"max elements diagnosis+one candidate {maxn}")
    # all five candidates at once (no observations) -> budget
    sp = Space(); H, gid = diagnosis(sp, ORIG, (None, None, None))
    try:
        for kind, name, force, target in candidates((None, None, None)):
            pid = candidate_predictions(sp, ORIG, force, target)
            usefulness(sp, H, pid)
        print(f"all five candidates simultaneously: {sp.n} elements (fits)")
    except OverflowError:
        print(f"all five candidates simultaneously: exceeds 64 elements at n={sp.n} (does not fit, as reviewer)")
    return ok == checks and useful_passive == 12 and useful_force == 20 and maxn <= 64


def features(h):
    return tuple(cand_result(ORIG, h, f, t) for _, _, f, t in
                 [("passive", g, {}, g) for g in range(3)] +
                 [("force", "X=0->Z", {0: 0}, 2), ("force", "B=0->Y", {"B": 0}, 1)])


def equiv_class(h):
    return {k for k in range(8) if features(k) == features(h)}


def run_cycle(hidden, start_obs):
    obs = {g: start_obs[g] for g in range(3) if start_obs[g] is not None}
    forced = {}; steps = 0; used_intervention = False; log = []
    while steps < 10:
        o = tuple(obs.get(g) for g in range(3))
        adm = {h for h in admissible(ORIG, o) if all((h & 1) == v for v in forced.values())}
        if len(adm) <= 1: break
        chosen = None
        for kind, name, force, target in candidates(o):
            sp = Space(); H, gid = diagnosis(sp, ORIG, o)
            pid = candidate_predictions(sp, ORIG, force, target)
            D = usefulness(sp, H, pid)
            if run4(sp.P, sp.T, sp.C, sp.st, 30)[-1][D] >= 2:
                chosen = (kind, name, force, target); break
        if chosen is None: break
        kind, name, force, target = chosen
        if kind == "passive":
            obs[target] = evaluate(ORIG, hidden)[target]; log.append(f"observe {NAMES[target]}={obs[target]}")
        else:
            used_intervention = True; forced[name] = cand_result(ORIG, hidden, force, target)
            log.append(f"{name} -> {forced[name]}")
        steps += 1
    o = tuple(obs.get(g) for g in range(3))
    adm = {h for h in admissible(ORIG, o) if all((h & 1) == v for v in forced.values())}
    return adm, used_intervention, steps, log


def part_b():
    ok = 0; total = 0; inter = 0; singleton = 0
    for hidden in range(8):
        adm, ui, steps, log = run_cycle(hidden, (None, None, None))
        good = adm == equiv_class(hidden)
        ok += good; total += 1; inter += ui; singleton += len(adm) == 1
        print(f"  hidden {hidden}: final class {sorted(adm)} (identifiability class {sorted(equiv_class(hidden))}), "
              f"intervention={ui}, steps={steps} {'OK' if good else 'FAIL'}")
    # passive-impossible case: X=1 leaves {6,7} differing only in C; intervention resolves
    demo_ok = 0
    for hidden in (6, 7):
        adm, ui, steps, log = run_cycle(hidden, (1, None, None))
        demo_ok += adm == {hidden} and ui
        print(f"  start X=1, hidden {hidden}: {log} -> {sorted(adm)} (intervention needed and used)")
    print(f"active cycle: {ok}/{total} runs reduce to the exact identifiability class; "
          f"{singleton} singletons; interventions used in {inter} runs; passive-impossible demo {demo_ok}/2")
    return ok == total and demo_ok == 2


if __name__ == "__main__":
    a = part_a(); b = part_b()
    print("PASS: one-space diagnosis+usefulness; full active cycle with interventions" if a and b else "FAIL")
    sys.exit(0 if a and b else 1)
