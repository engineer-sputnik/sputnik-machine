#!/usr/bin/env python3
"""EXP-0057: acting under uncertainty on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim. Reachability elements 0..n-1 (0-7), passability n..2n-1 (8-F); low three
bits = world A / world B / shared passability, decoded with bit (w - g%3 + 3)%3. C/S per spec:
source 0 reachable (7), others 0; reachability ports 0-2 = neighbours in edge-insertion order,
FREE ports -> zero constant 2n+1 (never None: border state 1 would read as reachable); port 3 ->
own passability element n+i; passability S = 8 + A[i] + 2*B[i], port 0 -> pulse 2n (S=1), ports
1-3 None; shared passability starts 0 and is formed by S4 itself (no host computation).
SCENARIOS ARE PENDING: the assignment text was cut at scenario A."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["00aa 00aa 00aa aa00"] * 8 + ["0002 0000 0000 0000"] * 8)
T_TXT = ["0000000004444444", "0000000044444444", "1111111115555555", "1111111155555555",
         "2222222226666666", "2222222266666666", "3333333337777777", "3333333377777777",
         "8888888888888888", "cccccccccccccccc", "9999999999999999", "dfdfdfdfdfdfdfdf",
         "a8a8a8a8a8a8a8a8", "ecececececececec", "b9b9b9b9b9b9b9b9", "ffffffffffffffff"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
assert len(T) == 16 and all(len(r) == 16 for r in T)

def build(n, edges, A, B):
    """A[i], B[i] in {0,1}; source 0 and target n-1 passable in both worlds (checked)."""
    assert A[0] == B[0] == A[n-1] == B[n-1] == 1
    nb = [[] for _ in range(n)]
    for u, v in edges: nb[u].append(v); nb[v].append(u)
    assert all(len(x) <= 3 for x in nb)
    C = [[None] * 4 for _ in range(64)]; S = [0] * 64
    pulse, zero = 2 * n, 2 * n + 1
    S[pulse] = 1; S[zero] = 0                                  # all ports None
    for i in range(n):
        S[i] = 7 if i == 0 else 0
        ports = nb[i][:3]
        C[i] = ports + [zero] * (3 - len(ports)) + [n + i]     # free ports -> zero constant, port 3 -> passability
        S[n + i] = 8 + A[i] + 2 * B[i]
        C[n + i] = [pulse, None, None, None]
    return C, S, 2 * n + 2

def decode(st, n, g, w):
    b = (w - g % 3 + 3) % 3
    reach = [1 if (st[i] >> b) & 1 else 0 for i in range(n)]           # 0-7: nonzero = reached
    passab = [1 if (st[n + i] >> b) & 1 else 0 for i in range(n)]      # 8-F: bit = passable
    return reach, passab

SCEN = {}   # pending: assignment cut at scenario A

def main():
    if not SCEN:
        print("EXP-0057: scenarios pending (assignment text incomplete) — nothing sent to the machine.")
        print(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}")
        # sanity: build a trivial 4-vertex line to check the exporter only (no FPGA traffic)
        C, S, alloc = build(4, [(0,1),(1,2),(2,3)], [1,1,1,1], [1,1,1,1])
        export_config(P, T, C, S, ROOT / "artifacts" / "s4" / "exp0057" / "_builder_sanity")
        print(f"builder sanity: alloc {alloc}, S[0]={S[0]}, passability S[4..7]={S[4:8]}, pulse S[8]={S[8]}, zero S[9]={S[9]}, C[0]={C[0]}")
        return
    raise SystemExit("scenario runner to be completed once the assignment is received")

if __name__ == "__main__":
    main()
