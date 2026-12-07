"""Independent contract model (direct computation, NOT the implementation tables)
and a table-driven model mirroring the HDL wiring, for cross-checking."""
from .tables import (E_table, V_table, M_table, W_table, A_table, K_table, I_table,
                     obstacles_at, KIND_GAP, GAPS)

INIT = dict(q=0, y=120, v=8, score=0, dead=0, held=0)


def world(q):
    vis = obstacles_at(q)
    kind = 0
    for (x0, x1, gap, k) in vis:
        if x0 < 92 and x1 > 80:
            kind = {72: 1, 104: 2, 88: 3}[gap]
    event = 1 if q in (228, 324, 420) else 0
    nxt = 192 if q == 479 else q + 1
    return nxt, kind, event


def admissible(kind, yn):
    if not (0 < yn < 228):
        return False
    if kind == 0:
        return True
    g = KIND_GAP[kind]
    return yn >= g and yn + 12 <= g + 72


def step_independent(s, b):
    """contract logic computed directly (no implementation tables)."""
    e = 1 if (s["held"] == 0 and b == 1) else 0
    vn = 2 if e else min(16, s["v"] + 1)
    z = s["y"] + vn - 8
    yn = max(0, min(228, z))
    boundary = z <= 0 or z >= 228 or vn > 16
    qn = world(s["q"])[0]
    _, kind, event = world(qn)               # row = W[qn] (next state's world)
    collision = boundary or not admissible(kind, yn)
    if s["dead"]:
        if e:
            ns = dict(INIT)
        else:
            ns = dict(s)
    else:
        inc = 1 if (event and not collision) else 0
        ns = dict(q=qn, y=yn, v=vn, score=(s["score"] + inc) & 0xFFFF, dead=1 if collision else 0)
    ns["held"] = b
    return ns


class TableModel:
    def __init__(self):
        self.E = E_table(); self.V = V_table(); self.M = M_table()
        self.W = W_table(); self.A = A_table(); self.K = K_table(); self.I = I_table()

    def step(self, s, b):
        e = self.E[2 * s["held"] + b]
        qn = self.W[s["q"]][0]
        row = self.W[qn]
        kind, event = row[1], row[2]
        vn = self.V[2 * s["v"] + e]
        m = self.M[32 * s["y"] + vn]
        yn, boundary = m & 0xFF, (m >> 8) & 1
        collision = boundary | (1 - self.A[256 * kind + yn])
        mode = self.K[8 * s["dead"] + 4 * e + 2 * collision + event]
        lo = s["score"] & 0xFF; hi = (s["score"] >> 8) & 0xFF
        r0 = self.I[2 * lo + ((mode >> 3) & 1)]
        r1 = self.I[2 * hi + ((r0 >> 8) & 1)]
        nscore = ((r1 & 0xFF) << 8) | (r0 & 0xFF)
        cand = dict(q=qn, y=yn, v=vn, score=nscore, dead=(mode >> 2) & 1)
        sel = mode & 3
        if sel == 0:
            ns = dict(cand)
        elif sel == 1:
            ns = dict(s)
        else:
            ns = dict(INIT)
        ns["held"] = b
        return ns


def press_policy(s):
    target = GAPS[s["score"] % 3] + 30
    if s["held"] == 0 and s["y"] >= target + 8 and (s["v"] >= 8 or s["y"] >= target + 18):
        return 1
    return 0
