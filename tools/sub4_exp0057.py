#!/usr/bin/env python3
"""EXP-0057: acting under uncertainty on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim. Reachability elements 0..n-1 (0-7), passability n..2n-1 (8-F); low three
bits = world A / world B / shared passability, decoded with bit (w - g%3 + 3)%3. C/S per spec:
source 0 reachable (7), others 0; reachability ports 0-2 = neighbours in edge-insertion order,
FREE ports -> zero constant 2n+1 (never None: border state 1 would read as reachable); port 3 ->
own passability element n+i; passability S = 8 + A[i] + 2*B[i], port 0 -> pulse 2n (S=1), ports
1-3 None; shared passability starts 0 and is formed by S4 itself (no host computation).
Scenarios A-D per the reviewer's assignment."""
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

G4 = [(0, 1), (1, 3), (0, 2), (2, 3)]
bits = lambda s: [int(c) for c in s]
SCEN = {
    "A_individual_only": dict(n=4, edges=G4, A=bits("1101"), B=bits("1011"), gens=24, alloc=10,
        final_pass={2: bits("1001")}, final_reach={0: bits("1101"), 1: bits("1011"), 2: bits("1000")},
        target_flags=[1, 1, 0], first={0: 4, 1: 5, 2: None}, stable3=6),
    "B_common_path": dict(n=4, edges=G4, A=bits("1101"), B=bits("1111"), gens=24, alloc=10,
        final_pass=None, final_reach={0: bits("1101"), 1: bits("1111"), 2: bits("1101")},
        target_flags=[1, 1, 1], first={0: 4, 1: 5, 2: 6}, stable3=6),
    "C_one_world_blocked": dict(n=4, edges=G4, A=bits("1111"), B=bits("1001"), gens=24, alloc=10,
        final_pass=None, final_reach={0: bits("1111"), 1: bits("1000"), 2: bits("1000")},
        target_flags=[1, 0, 0], first={0: None, 1: None, 2: None}, stable3=6),
    "D_chain31": dict(n=31, edges=[(i, i + 1) for i in range(30)], A=[1] * 31, B=[1] * 31, gens=102, alloc=64,
        final_pass=None, final_reach={w: [1] * 31 for w in range(3)},
        target_flags=[1, 1, 1], first={0: 88, 1: 89, 2: 90}, stable3=90),
}

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0057"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0)
    log(f"EXP-0057 acting under uncertainty — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}")
    fmt = lambda xs: "".join(map(str, xs))
    for name, sc in SCEN.items():
        n = sc["n"]; G = sc["gens"]
        C, S, alloc = build(n, sc["edges"], sc["A"], sc["B"])
        log(f"=== {name}: n={n}, edges {sc['edges']}, A {fmt(sc['A'])}, B {fmt(sc['B'])}; allocated {alloc} (expected {sc['alloc']}); {G} generations ===")
        assert alloc == sc["alloc"]
        d = export_config(P, T, C, S, out / name)
        reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
        r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        for g in range(1, G + 1):
            s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        dec = [dict() for _ in states]
        for g, st in enumerate(states):
            for w in range(3):
                reach, pas = decode(st, n, g, w); dec[g][w] = (reach, pas)
        # shared passability starts zero and is formed by the FPGA itself
        shared0 = dec[0][2][1]
        log(f"  shared passability at g0: {fmt(shared0)} (all zero: {shared0 == [0]*n})")
        log(f"  shared passability at g1: {fmt(dec[1][2][1])}  (formed by S4; intersection computed on host: FORBIDDEN, not done)")
        for w, nm in ((0, "A"), (1, "B"), (2, "shared")):
            log(f"  reach {nm:6s}: " + " ".join(f"g{g}:{fmt(dec[g][w][0])}" for g in range(G + 1)))
        for w, nm in ((0, "A"), (1, "B"), (2, "shared")):
            log(f"  pass  {nm:6s}: " + " ".join(f"g{g}:{fmt(dec[g][w][1])}" for g in range(G + 1)))
        first = {w: next((g for g in range(G + 1) if dec[g][w][0][n - 1]), None) for w in range(3)}
        flags = [dec[G][w][0][n - 1] for w in range(3)]
        stab3 = next((g for g in range(0, G - 1, 3) if all(states[k + 3] == states[k] for k in range(g, G - 2, 3))), None)
        log(f"  first target reach: A g{first[0]}, B g{first[1]}, shared g{first[2]} (expected {sc['first']}): {'MATCH' if first == sc['first'] else 'DIFFERENT'}")
        log(f"  final target flags {flags} (expected {sc['target_flags']}): {'MATCH' if flags == sc['target_flags'] else 'DIFFERENT'}")
        log(f"  three-phase stable from g{stab3} (expected g{sc['stable3']}): {'MATCH' if stab3 == sc['stable3'] else 'DIFFERENT'}")
        okr = all(dec[G][w][0] == e for w, e in sc["final_reach"].items())
        log(f"  final reachability vs reviewer: {'MATCH' if okr else 'DIFFERENT ' + str({w: fmt(dec[G][w][0]) for w in sc['final_reach']})}")
        if sc["final_pass"]:
            okp = all(dec[G][w][1] == e for w, e in sc["final_pass"].items())
            log(f"  final shared passability {fmt(dec[G][2][1])} (expected {fmt(sc['final_pass'][2])}): {'MATCH' if okp else 'DIFFERENT'}")
        log(f"  unused elements are 0 in all reads: {all(all(x == 0 for x in st[alloc:]) for st in states)}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
