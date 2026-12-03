"""S2: two-dimensional 8x8 substrate, 3 states, 4 direct neighbours.

States: 0 = free unreached, 1 = reached, 2 = obstacle.
Rule table: 243 entries (3^5) indexed by (self, up, down, left, right),
each entry 2 bits. Outside the grid counts as obstacle (no wrap).
The executor is universal for any 3-state 4-neighbour rule; a concrete
behaviour (e.g. wavefront propagation) is one particular table = data.
"""
from collections import deque

N = 8
FREE, REACHED, OBST = 0, 1, 2
NS = 3
TABLE_LEN = NS ** 5


def idx(self_, up, down, left, right):
    return (((self_ * 3 + up) * 3 + down) * 3 + left) * 3 + right


def wavefront_table():
    """Propagation: obstacle stays, reached stays, free becomes reached iff
    any of the four neighbours is reached. This is data, not HDL."""
    t = [0] * TABLE_LEN
    for s in range(NS):
        for up in range(NS):
            for down in range(NS):
                for left in range(NS):
                    for right in range(NS):
                        if s == OBST:
                            v = OBST
                        elif s == REACHED:
                            v = REACHED
                        else:
                            v = REACHED if 1 in (up, down, left, right) else FREE
                        t[idx(s, up, down, left, right)] = v
    return t


def neighbours(cells, i):
    r, c = divmod(i, N)
    up = cells[(r - 1) * N + c] if r > 0 else OBST
    down = cells[(r + 1) * N + c] if r < N - 1 else OBST
    left = cells[r * N + c - 1] if c > 0 else OBST
    right = cells[r * N + c + 1] if c < N - 1 else OBST
    return up, down, left, right


def step(table, cells):
    out = []
    for i in range(N * N):
        up, down, left, right = neighbours(cells, i)
        out.append(table[idx(cells[i], up, down, left, right)])
    return out


def bfs_distances(obstacles, source):
    """Independent oracle: shortest path lengths through free space."""
    dist = {source: 0}
    q = deque([source])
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


def make_init(obstacles, source):
    cells = [FREE] * (N * N)
    for i in obstacles:
        cells[i] = OBST
    cells[source] = REACHED
    return cells
