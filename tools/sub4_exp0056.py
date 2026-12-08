#!/usr/bin/env python3
"""EXP-0056: reasoning by alternatives on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim. Element type = high bit (0-7 persisted possibility, 8-F detector); the low
three bits hold three worlds; world w on generation g is read from bit (w - g%3 + 3) % 3 (worlds
0,1,2 = assumptions A,B,C for the chosen vertex). C/S built exactly as specified: 7n elements,
constant 7 at 7n; possibilities 7i+k (7 / 0 for ordinary vertices, 1<<k / 0 for the chosen one),
ports 0-2 -> determinacy detectors of neighbours (degree <= 3), port 3 -> final viability element;
determinacy detectors 8 (port 0 own possibility, ports 1,2 the other colours, port 3 repeats port 2);
empty-set detector 8 (port 0 constant, ports 1-3 the three possibilities); merge groups of <= 3
(state 7), inverting detectors (8; port 0 constant, ports 1-3 the same group element), final
element (7) whose three low bits are world viability (0 = refuted) feeding port 3 of every
possibility. The observer only builds/loads/reads/decodes/compares; stability by period 3."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["aa00 aa00 aa00 0055"] * 8 + ["00aa 0055 0055 0055"] * 8)
T_TXT = ["0000000000000000", "4000000000000000", "1111111111111111", "5111111111111111",
         "2222222222222222", "6222222222222222", "3333333333333333", "7333333333333333",
         "888888888888888c", "888888888888888c", "999999999999999d", "999999999999999d",
         "aaaaaaaaaaaaaaae", "aaaaaaaaaaaaaaae", "bbbbbbbbbbbbbbbf", "bbbbbbbbbbbbbbbf"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
TRI = [(0, 1), (0, 2), (1, 2)]; K4 = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
RING8 = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 0)]

def build(n, edges, masks, chosen):
    nb = [[] for _ in range(n)]
    for u, v in edges: nb[u].append(v); nb[v].append(u)
    assert all(len(x) <= 3 for x in nb)
    C = [[None] * 4 for _ in range(64)]; S = [0] * 64            # unused = 0, ports = None
    const = 7 * n; S[const] = 7                                   # constant 7, all border
    empties = [7 * i + 6 for i in range(n)]
    groups = [empties[g:g + 3] for g in range(0, len(empties), 3)]
    nxt = const + 1
    if len(groups) == 1:
        fin = nxt; S[fin] = 7; C[fin] = groups[0] + [None] * (3 - len(groups[0])) + [None]; nxt += 1
    else:
        gel = []
        for grp in groups:
            gel.append(nxt); S[nxt] = 7; C[nxt] = grp + [None] * (3 - len(grp)) + [None]; nxt += 1
        inv = []
        for e in gel:
            inv.append(nxt); S[nxt] = 8; C[nxt] = [const, e, e, e]; nxt += 1
        fin = nxt; S[fin] = 7; C[fin] = inv[:3] + [None] * (3 - len(inv)) + [None]; nxt += 1
    for i in range(n):
        b = 7 * i
        for k in range(3):
            allowed = (masks[i] >> k) & 1
            S[b + k] = (7 if allowed else 0) if i != chosen else ((1 << k) if allowed else 0)
            C[b + k] = [7 * j + 3 + k for j in nb[i]] + [None] * (3 - len(nb[i])) + [fin]
        for k in range(3):
            oth = [b + m for m in range(3) if m != k]
            S[b + 3 + k] = 8; C[b + 3 + k] = [b + k, oth[0], oth[1], oth[1]]
        S[b + 6] = 8; C[b + 6] = [const, b, b + 1, b + 2]
    return C, S, fin, nxt

def wbit(g, w): return (w - g % 3 + 3) % 3
def sets(st, n, g, w):
    b = wbit(g, w)
    return [sum(1 << k for k in range(3) if (st[7 * i + k] >> b) & 1) for i in range(n)]
def viability(st_fin, g):
    return [(st_fin >> wbit(g, w)) & 1 for w in (0, 1, 2)]
def union(sets_by_w, via):
    return [sum(1 << k for k in range(3) if any(via[w] and (sets_by_w[w][i] >> k) & 1 for w in range(3))) for i in range(len(sets_by_w[0]))]

SCEN = {
    "A_determinacy": dict(n=3, edges=TRI, masks=[3, 5, 5], chosen=0, alloc=23, fin=22, stable3=24,
        via={0: [1, 1, 1], 6: [1, 1, 0], 16: [0, 1, 0]}, final_sets=[[0, 0, 0], [2, 5, 5], [0, 0, 0]], final_union=[2, 5, 5]),
    "B_all_excluded": dict(n=3, edges=TRI, masks=[3, 3, 3], chosen=0, alloc=23, fin=22, stable3=24,
        via={0: [1, 1, 1], 6: [1, 1, 0], 16: [0, 1, 0], 17: [0, 0, 0]}, final_sets=[[0, 0, 0]] * 3, final_union=[0, 0, 0]),
    "C_K4_unsatisfiable": dict(n=4, edges=K4, masks=[1, 7, 7, 7], chosen=1, alloc=34, fin=33, stable3=30,
        via={0: [1, 1, 1], 16: [0, 1, 1], 23: [0, 0, 1], 24: [0, 0, 0]}, final_sets=[[0, 0, 0, 0]] * 3, final_union=[0, 0, 0, 0]),
    "D_boundary": dict(n=4, edges=K4, masks=[7, 7, 7, 7], chosen=0, alloc=34, fin=33, stable3=6,
        via={0: [1, 1, 1], 60: [1, 1, 1]}, final_sets=[[1, 6, 6, 6], [2, 5, 5, 5], [4, 3, 3, 3]], final_union=[7, 7, 7, 7]),
    "E_two_alternatives": dict(n=8, edges=RING8, masks=[3] * 8, chosen=0, alloc=64, fin=63, stable3=27,
        via={12: [1, 1, 0], 60: [1, 1, 0]}, final_sets=[[1, 2, 1, 2, 1, 2, 1, 2], [2, 1, 2, 1, 2, 1, 2, 1], [0] * 8], final_union=[3] * 8),
}

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0056"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0); G = 60
    log(f"EXP-0056 reasoning by alternatives — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  {G} generations per configuration")
    fmt = lambda ms: " ".join(format(m, "x") for m in ms)
    for name, sc in SCEN.items():
        C, S, fin, alloc = build(sc["n"], sc["edges"], sc["masks"], sc["chosen"])
        log(f"=== {name}: n={sc['n']}, masks {sc['masks']}, chosen vertex {sc['chosen']}: allocated {alloc} (expected {sc['alloc']}), final element {fin} (expected {sc['fin']}) ===")
        assert alloc == sc["alloc"] and fin == sc["fin"]
        d = export_config(P, T, C, S, out / name)
        reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
        r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        for g in range(1, G + 1):
            s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        n = sc["n"]
        sw = [[sets(st, n, g, w) for w in range(3)] for g, st in enumerate(states)]
        via = [viability(st[fin], g) for g, st in enumerate(states)]
        uni = [union(sw[g], via[g]) for g in range(G + 1)]
        log(f"  world A sets: " + " ".join(f"g{g}:{fmt(sw[g][0])}" for g in range(G + 1)))
        log(f"  world B sets: " + " ".join(f"g{g}:{fmt(sw[g][1])}" for g in range(G + 1)))
        log(f"  world C sets: " + " ".join(f"g{g}:{fmt(sw[g][2])}" for g in range(G + 1)))
        log(f"  viability   : " + " ".join(f"g{g}:{''.join(map(str, via[g]))}" for g in range(G + 1)))
        log(f"  union       : " + " ".join(f"g{g}:{fmt(uni[g])}" for g in range(G + 1)))
        stab3 = next((g for g in range(0, G - 1, 3) if all(states[k + 3] == states[k] for k in range(g, G - 2, 3))), None)
        log(f"  three-phase stable (state[g+3]==state[g], g multiple of 3) from g{stab3} (expected by g{sc['stable3']}): {'MATCH' if stab3 is not None and stab3 <= sc['stable3'] else 'DIFFERENT'}")
        res = []
        for g, exp in sc["via"].items():
            res.append(f"viability@g{g}={''.join(map(str, via[g]))}{'✓' if via[g] == exp else '✗ exp ' + ''.join(map(str, exp))}")
        ok_sets = all(sw[-1][w] == e for w, e in enumerate(sc["final_sets"])); ok_uni = uni[-1] == sc["final_union"]
        res.append(f"final sets {'✓' if ok_sets else '✗ ' + str([fmt(x) for x in sw[-1]])}")
        res.append(f"final union {fmt(uni[-1])} {'✓' if ok_uni else '✗ exp ' + fmt(sc['final_union'])}")
        log("  expectations: " + "  ".join(res))
        log(f"  unused elements are 0 in all reads: {all(all(x == 0 for x in st[alloc:]) for st in states)}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
