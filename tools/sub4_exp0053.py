#!/usr/bin/env python3
"""EXP-0053: propagation of determinacy on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim. C/S built exactly as specified: per vertex 7 elements (possibilities A,B,C
= state 2 if allowed else 0; determinacy detectors A,B,C = 4; empty-set detector = 6), ports as
described (neighbours in edge-insertion order), then the empty-set detectors merged in groups of
<= 4 (state 8) until one final element remains (9 = contradiction). The observer only loads, runs
12 generations reading the full state, decodes colour sets (A=1,B=2,C=4) and the final element,
and compares with the reviewer's expectations. It never excludes colours, enumerates, or feeds back."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["0000 0000 0000 0000"] * 2 + ["0020 0020 0020 0020"] + ["0000 0000 0000 0000"] +
         ["0004 0001 0001 0000"] * 2 + ["0001 0001 0001 0000"] * 2 + ["0280 0280 0280 0280"] * 2 +
         ["0000 0000 0000 0000"] * 6)
T_TXT = ["0000000000000000", "1111111111111111", "2000000000000000", "3333333333333333",
         "4444444544444444", "4444444544444444", "6666666766666666", "6666666766666666",
         "8999999999999999", "8999999999999999", "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb",
         "cccccccccccccccc", "dddddddddddddddd", "eeeeeeeeeeeeeeee", "ffffffffffffffff"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
SCEN = {
    "A_cascade": dict(n=5, edges=[(0, 1), (0, 2), (1, 2), (1, 3), (2, 3), (2, 4), (3, 4)], masks=[1, 2, 7, 7, 7],
                      sets={0: [1, 2, 7, 7, 7], 1: [1, 2, 7, 7, 7], 2: [1, 2, 4, 5, 7], 3: [1, 2, 4, 5, 7], 4: [1, 2, 4, 1, 3],
                            5: [1, 2, 4, 1, 3], 6: [1, 2, 4, 1, 2], 7: [1, 2, 4, 1, 2]}, stable_from=7, alloc=38, final_state=8, final_9_at=None),
    "B_hidden_contradiction": dict(n=3, edges=[(0, 1), (1, 2), (0, 2)], masks=[3, 3, 3],
                      sets={g: [3, 3, 3] for g in range(13)}, stable_from=0, alloc=22, final_state=8, final_9_at=None),
    "C_contradiction_spread": dict(n=4, edges=[(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)], masks=[1, 2, 7, 7],
                      sets={0: [1, 2, 7, 7], 2: [1, 2, 4, 4], 4: [1, 2, 0, 0]}, stable_from=None, alloc=29, final_state=9, final_9_at=6),
    "D_insufficient_knowledge": dict(n=4, edges=[(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)], masks=[1, 7, 7, 7],
                      sets={2: [1, 6, 6, 6]}, stable_from=2, alloc=29, final_state=8, final_9_at=None),
}

def build(n, edges, masks):
    nbrs = [[] for _ in range(n)]
    for u, v in edges: nbrs[u].append(v); nbrs[v].append(u)          # neighbours in edge-insertion order
    C = [[None] * 4 for _ in range(64)]; S = [1] * 64
    for i in range(n):
        b = 7 * i
        for k in range(3):                                             # possibility of colour k: 2 allowed / 0 excluded
            S[b + k] = 2 if (masks[i] >> k) & 1 else 0
            ports = [7 * j + 3 + k for j in nbrs[i][:4]]              # -> determinacy detectors of colour k at neighbours
            C[b + k] = ports + [None] * (4 - len(ports))
        for k in range(3):                                             # determinacy detector of colour k: 4
            S[b + 3 + k] = 4
            others = [b + m for m in range(3) if m != k]              # the other two colours in A, B, C order
            C[b + 3 + k] = [b + k, others[0], others[1], None]
        S[b + 6] = 6; C[b + 6] = [b, b + 1, b + 2, None]              # empty-set detector: 6 -> 7 (contradiction)
    nxt = 7 * n; prev = [7 * i + 6 for i in range(n)]
    while len(prev) > 1:                                               # merge in groups of <= 4 until one element (8 -> 9)
        lvl = []
        for g in range(0, len(prev), 4):
            grp = prev[g:g + 4]; S[nxt] = 8; C[nxt] = grp + [None] * (4 - len(grp)); lvl.append(nxt); nxt += 1
        prev = lvl
    return C, S, prev[0], nxt

def decode(st, n):
    return [sum(1 << k for k in range(3) if st[7 * i + k] == 2) for i in range(n)]

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0053"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0); G = 12
    log(f"EXP-0053 propagation of determinacy — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  {G} generations per scenario")
    hx = lambda st: "".join(f"{x:x}" for x in st)
    for name, sc in SCEN.items():
        C, S, final, alloc = build(sc["n"], sc["edges"], sc["masks"])
        log(f"=== {name}: n={sc['n']}, edges {sc['edges']}, initial masks {sc['masks']} ===")
        log(f"  allocated {alloc} elements (expected {sc['alloc']}), final element {final} (expected {sc['alloc']-1})")
        assert alloc == sc["alloc"] and final == alloc - 1
        assert all(S[i] == 1 for i in range(alloc, 64)) and all(C[i][p] is None for i in range(alloc, 64) for p in range(4))
        d = export_config(P, T, C, S, out / name)
        reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
        r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        for g in range(1, G + 1):
            s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        sets = [decode(st, sc["n"]) for st in states]; fin = [st[final] for st in states]
        log(f"  loaded (bank {reps[-1][1]['bank']} cfgsum {reps[-1][1]['cfgsum']}); g0 == S: {states[0] == S}")
        log(f"  colour sets per generation: " + " ".join(f"g{g}:{''.join(format(m, 'x') for m in sets[g])}" for g in range(G + 1)))
        log(f"  final element per generation: {fin}")
        stable = next((g for g in range(G) if all(states[k] == states[g] for k in range(g, G + 1))), None)
        log(f"  full state stable from g{stable} (expected from g{sc['stable_from']}): {'MATCH' if stable == sc['stable_from'] else 'DIFFERENT'}")
        ok = all(sets[g] == exp for g, exp in sc["sets"].items())
        log(f"  reviewer's expected sets {sc['sets']}: {'MATCH' if ok else 'DIFFERENT'}")
        f9 = next((g for g, v in enumerate(fin) if v == 9), None)
        log(f"  final element state: {fin[-1]} (expected {sc['final_state']}); first 9 at g{f9} (expected {sc['final_9_at']}): {'MATCH' if fin[-1] == sc['final_state'] and f9 == sc['final_9_at'] else 'DIFFERENT'}")
        log(f"  unused elements are 1 in all reads: {all(all(x == 1 for x in st[alloc:]) for st in states)}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
