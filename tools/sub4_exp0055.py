#!/usr/bin/env python3
"""EXP-0055: interleaved hypothetical worlds on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim. Element type = high two bits (0-3 possibility, 4-7 determinacy detector,
8-B empty-set detector, C-F merge); the low two bits hold the two worlds, world w on generation g
in bit (g+w)%2 (w=0 main, w=1 hypothetical). One 7-elements-per-vertex structure (ports 0-2 =
neighbours in edge-insertion order, degree <= 3; port 3 reserved for cross-world contradiction),
merge of empty-set detectors in groups of <= 4 (state C) up to one final element. Linked
configuration: port 3 of the assumed-colour possibility element -> final element. The observer
only builds C/S, loads, runs 48 generations reading full states, decodes both worlds and both
contradiction flags and compares with the reviewer's expectations (stability = period 2)."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["00a0 00a0 00a0 c000"] * 4 + ["000a 0005 0005 0000"] * 4 + ["0005 0005 0005 0000"] * 4 + ["aa00 aa00 aa00 aa00"] * 4)
T_TXT = ["0000000000000000", "2000000000000000", "1111111111111111", "3111111111111111",
         "4444444644444444", "4444444644444444", "5555555755555555", "5555555755555555",
         "8888888a88888888", "8888888a88888888", "9999999b99999999", "9999999b99999999",
         "ceeeeeeeeeeeeeeee", "ceeeeeeeeeeeeeeee", "dfffffffffffffff", "dfffffffffffffff"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
TRI = [(0, 1), (0, 2), (1, 2)]; K4 = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
RING8 = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7), (7, 0)]

def build(n, edges, main, hyp, link=None):
    nb = [[] for _ in range(n)]
    for u, v in edges: nb[u].append(v); nb[v].append(u)
    assert all(len(x) <= 3 for x in nb)
    C = [[None] * 4 for _ in range(64)]; S = [1] * 64
    for i in range(n):
        b = 7 * i
        for k in range(3):
            S[b + k] = ((main[i] >> k) & 1) + 2 * ((hyp[i] >> k) & 1)           # bit0 main, bit1 hyp
            C[b + k] = [7 * j + 3 + k for j in nb[i]] + [None] * (3 - len(nb[i])) + [None]   # port 3 reserved
        for k in range(3):
            oth = [b + m for m in range(3) if m != k]
            S[b + 3 + k] = 4; C[b + 3 + k] = [b + k, oth[0], oth[1], None]
        S[b + 6] = 8; C[b + 6] = [b, b + 1, b + 2, None]
    nxt = 7 * n; prev = [7 * i + 6 for i in range(n)]
    while len(prev) > 1:
        lvl = []
        for g in range(0, len(prev), 4):
            grp = prev[g:g + 4]; S[nxt] = 0xC; C[nxt] = grp + [None] * (4 - len(grp)); lvl.append(nxt); nxt += 1
        prev = lvl
    fin = prev[0]
    if link is not None:
        v, k = link; assert C[7 * v + k][3] is None; C[7 * v + k][3] = fin
    return C, S, fin, nxt

def sets(st, n, g, w):
    b = (g + w) % 2
    return [sum(1 << k for k in range(3) if (st[7 * i + k] >> b) & 1) for i in range(n)]
def flags(st_fin, g):
    return [(st_fin >> ((g + w) % 2)) & 1 for w in (0, 1)]

SCEN = {
    "A_new_knowledge": dict(n=3, edges=TRI, main=[3, 5, 5], hyp=[1, 5, 5], link=(0, 0), control=True, alloc=22,
        sets_chk={("hyp", 8): [1, 0, 0], ("main", 13): [2, 5, 5], ("main", 0): [3, 5, 5]}, flag_at={("hyp", 12): 1, ("main", 12): 0}, stable2=16, final_flags=[0, 1]),
    "B_cascade": dict(n=3, edges=TRI, main=[3, 3, 3], hyp=[1, 3, 3], link=(0, 0), control=False, alloc=22,
        sets_chk={("main", 0): [3, 3, 3], ("main", 13): [2, 3, 3], ("main", 17): [2, 1, 1], ("main", 21): [2, 0, 0]}, flag_at={("hyp", 12): 1, ("main", 25): 1}, stable2=28, final_flags=[1, 1], final_sets=([2, 0, 0], [0, 0, 0])),
    "C_K4_hidden": dict(n=4, edges=K4, main=[1, 7, 7, 7], hyp=[1, 2, 7, 7], link=(1, 1), control=False, alloc=29,
        sets_chk={("main", 0): [1, 7, 7, 7], ("main", 3): [1, 6, 6, 6], ("main", 13): [1, 4, 6, 6], ("main", 17): [1, 4, 2, 2], ("main", 21): [1, 4, 0, 0]}, flag_at={("hyp", 12): 1, ("main", 25): 1}, stable2=28, final_flags=[1, 1]),
    "D_boundary": dict(n=4, edges=K4, main=[7, 7, 7, 7], hyp=[1, 7, 7, 7], link=(0, 0), control=False, alloc=29,
        sets_chk={("main", 0): [7, 7, 7, 7], ("main", 48): [7, 7, 7, 7], ("hyp", 4): [1, 6, 6, 6], ("hyp", 48): [1, 6, 6, 6]}, flag_at={("main", 48): 0, ("hyp", 48): 0}, stable2=None, final_flags=[0, 0]),
    "E_two_independent_worlds": dict(n=8, edges=RING8, main=[1, 3, 3, 3, 3, 3, 3, 3], hyp=[1, 3, 3, 3, 3, 3, 3, 1], link=None, control=False, alloc=59,
        sets_chk={("main", 48): [1, 2, 1, 2, 1, 2, 1, 2], ("hyp", 48): [0, 2, 1, 0, 0, 1, 2, 0]}, flag_at={("hyp", 10): 1, ("main", 48): 0}, stable2=18, final_flags=[0, 1]),
}

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0055"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0); G = 48
    log(f"EXP-0055 interleaved hypothetical worlds — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  {G} generations per configuration")
    fmt = lambda ms: " ".join(format(m, "x") for m in ms)
    for name, sc in SCEN.items():
        for mode in (["linked", "control_no_link"] if sc["control"] else ["linked"]):
            link = sc["link"] if mode == "linked" else None
            C, S, fin, alloc = build(sc["n"], sc["edges"], sc["main"], sc["hyp"], link)
            log(f"=== {name} [{mode}]: n={sc['n']}, main {sc['main']}, hyp {sc['hyp']}, allocated {alloc} (expected {sc['alloc']}), final element {fin} (expected {sc['alloc']-1})"
                + (f"; link: port 3 of element {7*link[0]+link[1]} -> {fin}" if link else "; no link") + " ===")
            assert alloc == sc["alloc"] and fin == alloc - 1
            d = export_config(P, T, C, S, out / f"{name}_{mode}")
            reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
            r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, mode=mode, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
            for g in range(1, G + 1):
                s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, mode=mode, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
            n = sc["n"]
            ms = [sets(st, n, g, 0) for g, st in enumerate(states)]; hs = [sets(st, n, g, 1) for g, st in enumerate(states)]
            fl = [flags(st[fin], g) for g, st in enumerate(states)]; fin_raw = [st[fin] for st in states]
            log(f"  main world sets : " + " ".join(f"g{g}:{fmt(ms[g])}" for g in range(G + 1)))
            log(f"  hyp world sets  : " + " ".join(f"g{g}:{fmt(hs[g])}" for g in range(G + 1)))
            log(f"  flags [main,hyp]: " + " ".join(f"g{g}:{fl[g][0]}{fl[g][1]}" for g in range(G + 1)))
            log(f"  final element raw: {''.join(f'{v:x}' for v in fin_raw)}")
            stab2 = next((g for g in range(G - 1) if all(states[k + 2] == states[k] for k in range(g, G - 1))), None)
            log(f"  two-phase stable (state[g+2] == state[g]) from g{stab2}" + (f" (expected from g{sc['stable2']}): {'MATCH' if stab2 == sc['stable2'] else 'DIFFERENT'}" if sc["stable2"] is not None else ""))
            if mode == "linked":
                res = []
                for (world, g), exp in sc["sets_chk"].items():
                    got = (ms if world == "main" else hs)[g]; res.append(f"{world}@g{g}={fmt(got)}{'✓' if got == exp else '✗ exp ' + fmt(exp)}")
                for (world, g), exp in sc["flag_at"].items():
                    got = fl[g][0 if world == "main" else 1]; res.append(f"flag {world}@g{g}={got}{'✓' if got == exp else '✗ exp ' + str(exp)}")
                if sc.get("final_sets"):
                    res.append(f"final sets main={fmt(ms[-1])} hyp={fmt(hs[-1])} {'✓' if (ms[-1], hs[-1]) == tuple(sc['final_sets']) else '✗'}")
                log("  expectations: " + "  ".join(res))
                log(f"  final flags at g{G}: {fl[-1]} (expected {sc['final_flags']}): {'MATCH' if fl[-1] == sc['final_flags'] else 'DIFFERENT'}")
            else:
                log(f"  control: hyp flag at g12 = {fl[12][1]} (expected 1); main world unchanged [3,5,5]: {all(m == [3,5,5] for m in ms)}")
            log(f"  unused elements are 1 in all reads: {all(all(x == 1 for x in st[alloc:]) for st in states)}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
