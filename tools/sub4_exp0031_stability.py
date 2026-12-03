#!/usr/bin/env python3
"""EXP-0031: stability of interacting objects -- one P/T, many tasks via C and initial states.
P[2..5] = 003C x4 (perceive existing objects 2..5 on every port);
T[2] survives with >=1 existing neighbour, T[3] >=2, T[4] >=3, T[5] =4.
Computation = pruning to the MAXIMAL SELF-SUSTAINING SET: every surviving object has
at least (its requirement) surviving supporters, supporters counted with port
multiplicity (weights), arcs directed by C.  Usage: run"""
import random, sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from substrate.sub4_model import step4, run4, N
OUT = Path("artifacts/substrate")

P_TXT = ["003C 003C 003C 003C"] * 4
T_TXT = ["0222222222222222", "0003033303333333", "0000000400040444", "0000000000000005"]


def tables():
    P = [[0] * 4 for _ in range(16)]; T = [[s] * 16 for s in range(16)]
    for k, row in enumerate(P_TXT):
        P[2 + k] = [int(x, 16) for x in row.split()]
    for k, row in enumerate(T_TXT):
        T[2 + k] = [int(ch, 16) for ch in row]
    return P, T


def reference(req, C, present):
    """iterative pruning: an object survives iff sum over ports of present[C[i][p]] >= req[i]"""
    alive = set(present)
    while True:
        keep = {i for i in alive if sum(1 for p in range(4) if C[i][p] is not None and C[i][p] in alive) >= req[i]}
        if keep == alive:
            return alive
        alive = keep


def run_config(P, T, C, states):
    return run4(P, T, C, states, 200)


def survivors(fin):
    return {i for i in range(64) if fin[i] >= 2}


def random_instance(rng):
    n = rng.randrange(5, 65)
    C = [[None] * 4 for _ in range(64)]
    nodes = rng.sample(range(64), n)
    for i in nodes:
        for p in range(4):
            if rng.random() < 0.5:
                C[i][p] = rng.choice(nodes)
    states = [0] * 64; req = {}
    for i in nodes:
        k = rng.randrange(2, 6); states[i] = k; req[i] = k - 1
    return C, states, req, set(nodes)


def reproduce(trials=2048):
    P, T = tables(); rng = random.Random(31)
    ok = 0; tmax = 0
    for _ in range(trials):
        C, states, req, present = random_instance(rng)
        hist = run_config(P, T, C, states)
        fin = hist[-1]
        ok += survivors(fin) == reference(req, C, present) and step4(P, T, C, fin) == fin
        tmax = max(tmax, len(hist) - 2)
    print(f"reproduction: {ok}/{trials} random instances == reference pruning (fixed point reached), max settle {tmax}")
    (OUT / "p4_stab.mem").write_text("\n".join(f"{m:04x}" for row in P for m in row) + "\n")
    (OUT / "t4_stab.mem").write_text("\n".join(f"{v:x}" for row in T for v in row) + "\n")
    return ok == trials


# ---------------------------------------------------------------- tasks, same P/T
def task_kcore(rng):
    """robust backbone: all nodes need k surviving neighbours -> the k-core"""
    out = []
    for k in (2, 3, 4):
        C = [[None] * 4 for _ in range(64)]; nodes = list(range(rng.randrange(10, 65)))
        for i in nodes:
            for p in range(4):
                if rng.random() < 0.6:
                    C[i][p] = rng.choice(nodes)
        states = [0] * 64
        for i in nodes: states[i] = k + 1
        fin = run_config(*tables(), C, states)[-1]
        alive = set(nodes)
        while True:                               # standard k-core peeling
            keep = {i for i in alive if sum(1 for p in range(4) if C[i][p] in alive) >= k}
            if keep == alive: break
            alive = keep
        out.append(survivors(fin) == alive)
    return out


def task_cascade(rng):
    """cascading failures: heterogeneous thresholds; invulnerable stations = mutually supporting pairs"""
    ok = []
    for _ in range(3):
        C = [[None] * 4 for _ in range(64)]; nodes = list(range(rng.randrange(12, 60)))
        states = [0] * 64; req = {}
        for i in nodes:
            for p in range(4):
                if rng.random() < 0.5: C[i][p] = rng.choice(nodes)
            r = rng.randrange(1, 4); states[i] = r + 1; req[i] = r
        fin = run_config(*tables(), C, states)[-1]
        ok.append(survivors(fin) == reference(req, C, set(nodes)))
    return ok


def task_cycles(rng):
    """closed chains survive, open chains unravel: state 3 on a chain graph -> nodes lying on cycles"""
    ok = []
    for _ in range(5):
        C = [[None] * 4 for _ in range(64)]; states = [0] * 64
        perm = list(range(64)); rng.shuffle(perm)
        # a cycle of length L, a chain of length M, and an isolated 2-cycle
        L = rng.randrange(3, 30); M = rng.randrange(2, 20)
        cyc = perm[:L]; ch = perm[L:L + M]                       # a lollipop: chain attached to the cycle at its end
        for a, b in zip(cyc, cyc[1:] + cyc[:1]):
            C[a][0] = b; C[b][1] = a
        for a, b in zip(ch, ch[1:]):                             # chain (open at both ends)
            C[a][0] = b; C[b][1] = a
        C[ch[-1]][0] = cyc[0]; C[cyc[0]][2] = ch[-1]            # lollipop: chain attached to a free port of the cycle
        for i in cyc + ch: states[i] = 3                          # every node needs both neighbours
        fin = run_config(*tables(), C, states)[-1]
        ok.append(survivors(fin) == set(cyc))                     # cycle survives, the attached chain unravels
    return ok


def task_quota(rng):
    """weighted quota: a coalition survives iff total weight of surviving members >= quota (weights = port multiplicity)"""
    ok = []
    for _ in range(4):
        C = [[None] * 4 for _ in range(64)]; states = [0] * 64
        q = rng.randrange(1, 5); members = perm = rng.sample(range(1, 64), 5)
        w = {m: rng.randrange(1, 4) for m in members}          # weights 1..3
        ports = [m for m in members for _ in range(w[m])][:4]  # coalition has 4 ports
        C[0] = ports + [None] * (4 - len(ports))
        states[0] = q + 1
        # each member itself survives iff >=1 supporter among other members (fragile alliances)
        for m in members:
            C[m] = [x for x in members if x != m][:2] + [None, None]; states[m] = 2
        fin = run_config(*tables(), C, states)[-1]
        alive = reference({m: 1 for m in members}, C, set(members))    # members first (independent of coalition)
        total = sum(w[m] for m in alive if m in ports) if False else sum(1 for p in C[0] if p in alive)
        ok.append((0 in survivors(fin)) == (total >= q) and survivors(fin) - {0} == alive)
    return ok


def task_sandcastle(rng):
    """structural stability of a shape: a block needs 2 supports among {below, left, right};
    the ground is a mutually supporting chain (each ground block needs 1)."""
    ok = []
    for _ in range(3):
        C = [[None] * 4 for _ in range(64)]; states = [0] * 64
        shape = {i for i in range(8, 56) if rng.random() < 0.45}   # rows 1..6; row 7 is ground
        for i in range(64):
            r, c = divmod(i, N)
            if i in shape:
                states[i] = 3                                   # needs 2 of below/left/right
                C[i] = [i - N, i - 1 if c > 0 else None, i + 1 if c < N - 1 else None, None]
            if r == 7:
                states[i] = 2                                   # ground: needs 1 (neighbouring ground)
                C[i] = [i - 1 if c > 0 else None, i + 1 if c < N - 1 else None, None, None]
        req = {i: (2 if i in shape else 1) for i in range(64) if states[i]}
        fin = run_config(*tables(), C, states)[-1]
        ok.append(survivors(fin) == reference(req, C, set(req)))
    return ok


def task_threshold_network(rng):
    """self-sustaining set of tasks under threshold prerequisites (AND / OR / 2-of-3 with feedback)"""
    P, T = tables()
    C = [[None] * 4 for _ in range(64)]; states = [0] * 64
    # 0: external resource (invulnerable pair with 1), 1: partner of 0
    C[0] = [1, None, None, None]; C[1] = [0, None, None, None]; states[0] = states[1] = 2
    # 2 = A and B ; 3 = A or B ; 4 = 2-of-3 of {A,B,C} ; A(5),B(6),C(7) depend on resource and on 2/3/4 (feedback)
    C[2] = [5, 6, None, None]; states[2] = 3                     # AND
    C[3] = [5, 6, None, None]; states[3] = 2                     # OR
    C[4] = [5, 6, 7, None]; states[4] = 3                        # 2 of 3
    C[5] = [0, 2, None, None]; states[5] = 2                     # A: resource or (feedback) AND-node
    C[6] = [0, 3, None, None]; states[6] = 2                     # B
    C[7] = [0, 4, None, None]; states[7] = 2                     # C
    fin = run_config(P, T, C, states)[-1]
    s = survivors(fin)
    expect = reference({i: states[i] - 1 for i in range(8)}, C, set(range(8)))
    return [s == expect]


def main():
    ok = reproduce()
    rng = random.Random(32)
    res = {
        "k-core backbone (k=2,3,4)": task_kcore(rng),
        "cascading failures (heterogeneous thresholds, invulnerable pairs)": task_cascade(rng),
        "closed chains survive, open chains unravel": task_cycles(rng),
        "weighted quota coalition (weights = port multiplicity)": task_quota(rng),
        "structural stability of a shape (sandcastle)": task_sandcastle(rng),
        "threshold task network with feedback (AND/OR/2-of-3)": task_threshold_network(rng),
    }
    allok = ok
    for name, o in res.items():
        allok &= all(o)
        print(f"  {name:62s}: {'PASS' if all(o) else 'FAIL'} ({sum(o)}/{len(o)})")
    print("PASS: one P/T, tasks as (objects with requirements, weighted support arcs, presence)" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
