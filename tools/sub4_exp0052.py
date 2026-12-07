#!/usr/bin/env python3
"""EXP-0052: internal search space on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim. The observer builds C/S exactly as specified (sequential allocation:
element 0 = state 0 all border; elements 1..n = vertex colours, state 2, port 0 chained; three
conflict detectors (7, 9, B) per edge; exactly three merge levels in groups of <= 4 (state D);
one fixation element (state E) linked to the single level-3 element; unused = 1 / border), runs
100 generations on the FPGA, saves the full 64-state reply after every generation and checks the
reviewer's expectations. Nothing is fed back into the machine; no colouring/conflict computation
is used to drive it."""
import sys, time, json, hashlib, itertools
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["0000 0000 0000 0000"] * 2 + ["0022 0000 0000 0000"] * 4 + ["0024 0024 0000 0000"] * 2 +
         ["0008 0008 0000 0000"] * 2 + ["0010 0010 0000 0000"] * 2 + ["2a80 2a80 2a80 2a80"] * 2 +
         ["2000 0000 0000 0000", "0000 0000 0000 0000"])
T_TXT = ["0000000000000000", "1111111111111111", "2323232323232323", "3434343434343434",
         "4545454545454545", "2323232323232323", "6667666766676667", "6667666766676667",
         "8889888988898889", "8889888988898889", "aaabaaabaaabaaab", "aaabaaabaaabaaab",
         "cddddddddddddddd", "cddddddddddddddd", "feeeeeeeeeeeeeee", "ffffffffffffffff"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
A, B_, C_, D_, E_, F_ = 2, 3, 4, 0xD, 0xE, 0xF
colour = lambda v: "A" if v in (2, 5) else "B" if v == 3 else "C" if v == 4 else None

SCEN = {
    "A_triangle": dict(n=3, edges=[(0, 1), (1, 2), (0, 2)], alloc=19, fix=18, combos_by=9, first_proper=5, fix_F_at=10),
    "B_quad": dict(n=4, edges=[(0, 1), (1, 2), (2, 3), (3, 0)], alloc=23, fix=22, combos_by=28, first_proper=11, fix_F_at=16),
    "C_K4": dict(n=4, edges=[(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)], alloc=32, fix=31, combos_by=28, first_proper=None, fix_F_at=None, same=(4, 31)),
    "D_K5": dict(n=5, edges=list(itertools.combinations(range(5), 2)), alloc=48, fix=47, combos_by=83, first_proper=None, fix_F_at=None, same=(5, 86)),
}

def build(n, edges):
    C = [[None] * 4 for _ in range(64)]; S = [1] * 64; k = [0]          # sequential allocation
    def new(state, ports):
        i = k[0]; k[0] += 1; S[i] = state; C[i] = list(ports) + [None] * (4 - len(ports)); return i
    new(0, [None] * 4)                                               # element 0: state 0, all ports border
    v = [new(A, [None]) for _ in range(n)]                           # elements 1..n = colours of vertices 0..n-1, state 2
    C[v[0]][0] = 0; C[v[1]][0] = None                                # port 0: first -> element 0, second -> border
    for i in range(2, n): C[v[i]][0] = v[i - 1]                      # 3..n -> previous element
    det = []
    for (u, w) in edges:                                             # three detectors per edge (7, 9, B), edge order
        for st in (7, 9, 0xB): det.append(new(st, [v[u], v[w]]))
    levels = []; prev = det
    for _ in range(3):                                               # exactly three merge levels, groups of <= 4, state D
        prev = [new(D_, prev[i:i + 4]) for i in range(0, len(prev), 4)]; levels.append(prev)
    assert len(prev) == 1
    fix = new(E_, [prev[0]])                                         # fixation element, port 0 -> the single level-3 element
    return C, S, v, det, levels, fix

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0052"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0); G = 100
    log(f"EXP-0052 internal search space — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  {G} generations per scenario")
    hx = lambda st: "".join(f"{x:x}" for x in st)
    for name, sc in SCEN.items():
        C, S, v, det, levels, fix = build(sc["n"], sc["edges"])
        alloc = max(det + [fix] + [x for l in levels for x in l] + v + [0]) + 1
        log(f"=== {name}: n={sc['n']}, edges {sc['edges']} ===")
        log(f"  allocated elements: {alloc} (expected {sc['alloc']}), fixation index {fix} (expected {sc['fix']}), detectors {len(det)}, merge levels {[len(l) for l in levels]}")
        assert alloc == sc["alloc"] and fix == sc["fix"]
        assert all(S[i] == 1 for i in range(alloc, 64)) and all(C[i][p] is None for i in range(alloc, 64) for p in range(4))
        d = export_config(P, T, C, S, out / name)
        reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
        r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        for g in range(1, G + 1):
            s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        log(f"  loaded (bank {reps[-1][1]['bank']} cfgsum {reps[-1][1]['cfgsum']}); g0 == S: {states[0] == S}")
        n = sc["n"]; combos = []; seen = set(); proper = []; fixF = []
        for g, st in enumerate(states):
            cols = tuple(colour(st[e]) for e in v); seen.add(cols); combos.append(len(seen))
            if all(cols[u] != cols[w] for (u, w) in sc["edges"]): proper.append(g)
            if st[fix] == F_: fixF.append(g)
        total = 3 ** (n - 1)
        all_by = next((g for g, c in enumerate(combos) if c == total), None)
        log(f"  vertex colours per generation: " + " ".join(f"g{g}:{''.join(colour(states[g][e]) or '?' for e in v)}" for g in range(0, G + 1)))
        log(f"  distinct colour combinations visited: {len(seen)} of {total}; all visited first at g{all_by} (expected by g{sc['combos_by']}): {'MATCH' if all_by is not None and all_by <= sc['combos_by'] else 'DIFFERENT'}")
        fp = proper[0] if proper else None
        log(f"  first proper colouring: g{fp} (expected {sc['first_proper']}): {'MATCH' if fp == sc['first_proper'] else 'DIFFERENT'}; proper at generations {proper[:12]}{'...' if len(proper) > 12 else ''}")
        ff = fixF[0] if fixF else None
        log(f"  fixation element -> F first at: g{ff} (expected {sc['fix_F_at']}): {'MATCH' if ff == sc['fix_F_at'] else 'DIFFERENT'}; fixation stays E for all 100 gens: {all(states[g][fix] == E_ for g in range(G + 1))}")
        if sc.get("same"):
            a, b = sc["same"]; log(f"  full states g{a} == g{b}: {states[a] == states[b]} (expected True)")
            cyc = [(i, j) for j in range(1, G + 1) for i in range(j) if states[i] == states[j]]
            log(f"  first repetition of full state: g{cyc[0][0]} == g{cyc[0][1]} (period {cyc[0][1] - cyc[0][0]})" if cyc else "  no repetition within 100 gens")
        log(f"  unused elements are 1 in all reads: {all(all(x == 1 for x in st[alloc:]) for st in states)}")
        log(f"  full trace saved: {js_path.name}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
