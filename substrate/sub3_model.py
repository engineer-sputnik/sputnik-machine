"""S3: reviewer's organisation. 64 cells x 4 bits, 4 direct neighbours.
P[own][dir][neighbour] = 1-bit perception (4 x 16-bit masks per own state).
T[own][mask] = new 4-bit state. All interaction organisation is data.
No phases, no timers, no special A/B operations. Border = state 1.
"""
from collections import deque

N = 8
W = [0xFF0C] * 4
R = [0x2000, 0x1000, 0x8000, 0x4000]
Z = [0x0000] * 4
PATTERN = [W, Z, R, Z, W, Z, Z, Z, R, R, R, R, Z, Z, Z, Z]
T_ROWS = [
    "0898A898B898A898",
    "1111111111111111",
    "2333333333333333",
    "3333333333333333",
    "4CDCECDCFCDCECDC",
    "5555555555555555",
    "6666666666666666",
    "7777777777777777",
    "8CCCCCCCCCCCCCCC",
    "9DDDDDDDDDDDDDDD",
    "AEEEEEEEEEEEEEEE",
    "BFFFFFFFFFFFFFFF",
    "CCCCCCCCCCCCCCCC",
    "DDDDDDDDDDDDDDDD",
    "EEEEEEEEEEEEEEEE",
    "FFFFFFFFFFFFFFFF",
]


def tables():
    P = [list(m) for m in PATTERN]
    T = [[int(ch, 16) for ch in row] for row in T_ROWS]
    return P, T


def neighbours(cells, i):
    r, c = divmod(i, N)
    return [
        cells[(r - 1) * N + c] if r > 0 else 1,
        cells[(r + 1) * N + c] if r < N - 1 else 1,
        cells[r * N + c - 1] if c > 0 else 1,
        cells[r * N + c + 1] if c < N - 1 else 1,
    ]


def step(P, T, cells):
    out = []
    for i in range(N * N):
        own = cells[i]
        ns = neighbours(cells, i)
        mask = 0
        for d in range(4):
            mask |= ((P[own][d] >> ns[d]) & 1) << d
        out.append(T[own][mask])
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


def make_init(a, b, obstacles):
    cells = [0] * 64
    for i in obstacles:
        cells[i] = 1
    cells[a] = 2
    cells[b] = 4
    return cells


def path_dir(state):
    """direction stored in path states C..F (and reached 8..B)."""
    return state - 0xC if state >= 0xC else state - 8
