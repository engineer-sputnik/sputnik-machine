#!/usr/bin/env python3
"""EXP-0051: symmetry breaking on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim; colours: 4-7 = A, 8-B = B, C-F = C; low two bits = activity phase;
unused elements/borders = 1; C = bidirectional graph edges in insertion order. For each scenario
the observer only loads, runs 48 generations reading the full 64-element state after each
(incl. g0), and evaluates: conflicting edges per generation, first proper colouring (if any),
and the repetition of full states (start, period). Trajectories C and D are compared.
No rules are modified, no initial phases are tuned, no randomness is added."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["0000 0000 0000 0000"] * 4 + ["00f0 00f0 00f0 00f0"] * 4 + ["0f00 0f00 0f00 0f00"] * 4 + ["f000 f000 f000 f000"] * 4)
T_TXT = ["0000000000000000", "1111111111111111", "2222222222222222", "3333333333333333",
         "5999999999999999", "6666666666666666", "7777777777777777", "4444444444444444",
         "9ddddddddddddddd", "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", "8888888888888888",
         "d555555555555555", "eeeeeeeeeeeeeeee", "ffffffffffffffff", "cccccccccccccccc"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
SCEN = {
    "A_triangle_same_phases": dict(edges=[(0, 1), (1, 2), (0, 2)], S="444",
        expect=["444", "999", "aaa", "bbb", "888", "ddd", "eee", "fff", "ccc", "555", "666", "777", "444"], note="12-cycle expected"),
    "B_triangle_diff_phases": dict(edges=[(0, 1), (1, 2), (0, 2)], S="456",
        expect=["456", "967", "a74", "b49", "85a", "d6b"], note="all three colours differ at g5"),
    "C_quad": dict(edges=[(0, 1), (1, 2), (2, 3), (3, 0)], S="4567", expect=None, note="no solution on trajectory; g5 == g41, period 36"),
    "D_K4": dict(edges=[(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)], S="4567", expect=None, note="same trajectory as C incl. g5 == g41"),
}
colour = lambda v: v >> 2          # 1 = A (4-7), 2 = B (8-B), 3 = C (C-F)
hx = lambda st: "".join(f"{v:x}" for v in st)

def build(edges, s_txt):
    n = len(s_txt); C = [[None] * 4 for _ in range(64)]
    for u, v in edges:
        C[u][C[u].index(None)] = v; C[v][C[v].index(None)] = u
    S = [1] * 64
    for i, ch in enumerate(s_txt): S[i] = int(ch, 16)
    return C, S, n

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0051"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0)
    G = 48
    log(f"EXP-0051 symmetry breaking — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  {G} generations per scenario")
    traces = {}
    for name, sc in SCEN.items():
        C, S, n = build(sc["edges"], sc["S"])
        d = export_config(P, T, C, S, out / name)
        reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
        act = reps[-1][1]
        r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        for g in range(1, G + 1):
            s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
        traces[name] = states
        log(f"=== {name}: edges {sc['edges']}, S {sc['S']}, loaded (bank {act['bank']} cfgsum {act['cfgsum']}); {sc['note']} ===")
        # evaluation
        conflicts = [sum(1 for (u, v) in sc["edges"] if colour(st[u]) == colour(st[v])) for st in states]
        proper = [g for g, c in enumerate(conflicts) if c == 0]
        first = next(((i, j) for j in range(1, G + 1) for i in range(j) if states[i] == states[j]), None)
        log(f"  active vertices per generation: " + " ".join(f"g{g}:{hx(states[g][:n])}" for g in range(0, G + 1)))
        log(f"  conflicting edges per generation: {conflicts}")
        log(f"  first proper colouring: {'g' + str(proper[0]) if proper else 'not reached in ' + str(G) + ' generations'}" +
            (f"; proper at generations {proper}" if proper else ""))
        if first:
            i, j = first; cyc = [g for g in range(i, G + 1) if states[g] == states[i]]
            log(f"  first repetition of a full state: g{i} == g{j} -> cycle start g{i}, period {j - i}; occurrences of the g{i} state: {cyc}")
        else:
            log("  no repetition of a full state within the horizon")
        log(f"  unused elements are 1 in all reads: {all(all(v == 1 for v in st[n:]) for st in states)}")
        # comparison with the reviewer's expectation
        if sc["expect"]:
            ok = all(hx(states[g][:n]) == e for g, e in enumerate(sc["expect"]))
            log(f"  reviewer's expected trajectory g0..g{len(sc['expect'])-1}: {'MATCH' if ok else 'DIFFERENT'}")
        else:
            ok = (states[5] == states[41]) and not proper
            log(f"  reviewer's expectation (no proper colouring, g5 == g41): {'MATCH' if ok else 'DIFFERENT'}")
    same = all(traces["C_quad"][g] == traces["D_K4"][g] for g in range(G + 1))
    diff = [g for g in range(G + 1) if traces["C_quad"][g] != traces["D_K4"][g]]
    log(f"=== C (4-cycle) vs D (K4): full 64-element trajectories identical over g0..g{G}: {same}" + (f"; differ at {diff}" if diff else "") + " ===")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
