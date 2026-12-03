"""S2-path: leaving a stable shortest-path structure inside the substrate.

Alphabet justification (reviewer asked to justify any extension):
a path structure must record *provenance* (which neighbour a wave came from),
so 3 states are insufficient. Cell state = 5 bits: mark m (3 bits:
0 free, 1 reached, 2 path, 3 obstacle, 4 source-reached, 5 source-path)
+ parent direction p (2 bits). The source needs its own marks so that its
(meaningless) parent pointer never propagates the path beyond it.
A flat 16^5 neighbourhood table is infeasible, so the substrate reduces the
neighbourhood to four directional feature bits; the rule table is then
2 phases x 32 own states x 16 feature patterns = 1024 entries x 5 bits (data).

Phase 1 (wave from A): free cell becomes reached, parent = first reached
neighbour in fixed order U,D,L,R  -> a shortest-path tree.
Phase 2 (from B): a reached cell becomes path iff some neighbour is path and
that neighbour's parent points back to it; B is seeded as path at the phase
boundary only if it was reached (otherwise no structure appears).
Features: phase 1 f_d = neighbour reached-or-path;
          phase 2 f_d = neighbour is path AND its parent points to me.
"""
from collections import deque

N = 8
U, D, L, R = 0, 1, 2, 3
OPP = {U: D, D: U, L: R, R: L}
FREE, REACHED, PATH, OBST, SRC_REACHED, SRC_PATH = 0, 1, 2, 3, 4, 5


def st(m, p=0):
    return (m << 2) | p


def mark(s):
    return s >> 2


def parent(s):
    return s & 3


def neighbours(cells, i):
    r, c = divmod(i, N)
    return [
        cells[(r - 1) * N + c] if r > 0 else st(OBST),
        cells[(r + 1) * N + c] if r < N - 1 else st(OBST),
        cells[r * N + c - 1] if c > 0 else st(OBST),
        cells[r * N + c + 1] if c < N - 1 else st(OBST),
    ]


def features(cells, i, phase):
    ns = neighbours(cells, i)
    f = 0
    for d in range(4):
        n = ns[d]
        if phase == 0:
            bit = mark(n) in (REACHED, PATH, SRC_REACHED, SRC_PATH)
        else:
            bit = (mark(n) == PATH) and (parent(n) == OPP[d])
        f |= bit << d
    return f


def build_table():
    t = [0] * 1024
    for phase in range(2):
        for own in range(32):
            m, p = mark(own), parent(own)
            for f in range(16):
                if m == OBST:
                    v = own
                elif m in (REACHED, PATH, SRC_REACHED, SRC_PATH):
                    if phase == 1 and m == REACHED and f:
                        v = st(PATH, p)
                    elif phase == 1 and m == SRC_REACHED and f:
                        v = st(SRC_PATH, p)
                    else:
                        v = own
                else:  # free
                    if phase == 0 and f:
                        d = next(d for d in range(4) if (f >> d) & 1)
                        v = st(REACHED, d)
                    else:
                        v = own
                t[phase * 512 + own * 16 + f] = v
    return t


def step(table, cells, phase):
    out = []
    for i in range(N * N):
        f = features(cells, i, phase)
        out.append(table[phase * 512 + cells[i] * 16 + f])
    return out


def bfs(obstacles, a):
    dist = {a: 0}
    q = deque([a])
    while q:
        i = q.popleft()
        r, c = divmod(i, N)
        for j in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            rr, cc = j
            if 0 <= rr < N and 0 <= cc < N:
                k = rr * N + cc
                if k not in obstacles and k not in dist:
                    dist[k] = dist[i] + 1
                    q.append(k)
    return dist


def run(table, a, b, obstacles, t_switch=64, t_stop=140):
    cells = [st(FREE)] * (N * N)
    for i in obstacles:
        cells[i] = st(OBST)
    cells[a] = st(SRC_REACHED, 0)
    hist = []
    for g in range(1, t_stop + 1):
        phase = 0 if g <= t_switch else 1
        cells = step(table, cells, phase)
        hist.append(list(cells))
        if g == t_switch and mark(cells[b]) == REACHED:
            cells[b] = st(PATH, parent(cells[b]))  # seed B only if reached
            hist[-1] = list(cells)
    return cells, hist
