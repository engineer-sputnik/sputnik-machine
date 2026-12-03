"""S4: topology as data. 64 elements x 4 bits, four interaction ports.
C[element][port] = neighbour index or None (border, perceived as state 1).
P[own][port][neighbour] = 1-bit perception (same as S3), T[own][mask] = new state.
The S3 grid is the special case C_grid below (ports U, D, L, R = 0..3 as in S3)."""
N = 8
BORDER = 1


def C_grid():
    C = [[None] * 4 for _ in range(64)]
    for i in range(64):
        r, c = divmod(i, N)
        C[i] = [i - N if r > 0 else None, i + N if r < N - 1 else None,
                i - 1 if c > 0 else None, i + 1 if c < N - 1 else None]
    return C


def step4(P, T, C, cells, active=None):
    out = list(cells)
    for i in (range(64) if active is None else active):
        s = cells[i]; m = 0
        for p in range(4):
            j = C[i][p]
            n = BORDER if j is None else cells[j]
            m |= ((P[s][p] >> n) & 1) << p
        out[i] = T[s][m]
    return out


def run4(P, T, C, cells, gens=80, active=None):
    hist = [list(cells)]
    for _ in range(gens):
        nxt = step4(P, T, C, hist[-1], active)
        hist.append(nxt)
        if nxt == hist[-2]:
            break
    return hist
