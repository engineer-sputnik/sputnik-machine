#!/usr/bin/env python3
"""EXP-0054: knowledge acquisition through an assumption, on the frozen S4 bench.
P = EXP-0053's P with only the state-2 row changed (0020 -> 0220: a possibility element now reacts
to 5 (neighbour determinacy) AND 9 (detected contradiction)); T byte-identical. Two independent
copies of the EXP-0053 structure for the same graph (main from element 0, hypothetical right after
it, internal links re-addressed); the hypothetical copy gets the same colour sets except one vertex
replaced by one of its allowed colours. One directed link: first free port of the main possibility
element of the assumed colour -> the hypothetical final contradiction element. The observer only
builds C/S, loads, runs 24 generations reading full states, decodes both structures and compares
with the reviewer's expectations. Controls: A, B, D without the link."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["0000 0000 0000 0000"] * 2 + ["0220 0220 0220 0220"] + ["0000 0000 0000 0000"] +
         ["0004 0001 0001 0000"] * 2 + ["0001 0001 0001 0000"] * 2 + ["0280 0280 0280 0280"] * 2 +
         ["0000 0000 0000 0000"] * 6)
T_TXT = ["0000000000000000", "1111111111111111", "2000000000000000", "3333333333333333",
         "4444444544444444", "4444444544444444", "6666666766666666", "6666666766666666",
         "8999999999999999", "8999999999999999", "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb",
         "cccccccccccccccc", "dddddddddddddddd", "eeeeeeeeeeeeeeee", "ffffffffffffffff"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
TRI = [(0, 1), (0, 2), (1, 2)]; K4 = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]

def build(n, edges, main_masks, hyp_masks, assume, link=True):
    C = [[None] * 4 for _ in range(64)]; S = [1] * 64
    def collect(masks, base):   # one EXP-0053 structure at element offset base; returns its final element
        nb = [[] for _ in range(n)]
        for u, v in edges: nb[u].append(v); nb[v].append(u)
        for i in range(n):
            b = 7 * i
            for k in range(3):
                S[base + b + k] = 2 if (masks[i] >> k) & 1 else 0
                ports = [base + 7 * j + 3 + k for j in nb[i][:4]]; C[base + b + k] = ports + [None] * (4 - len(ports))
            for k in range(3):
                oth = [base + b + m for m in range(3) if m != k]; S[base + b + 3 + k] = 4; C[base + b + 3 + k] = [base + b + k, oth[0], oth[1], None]
            S[base + b + 6] = 6; C[base + b + 6] = [base + b, base + b + 1, base + b + 2, None]
        nxt = 7 * n; prev = [base + 7 * i + 6 for i in range(n)]
        while len(prev) > 1:
            lvl = []
            for g in range(0, len(prev), 4):
                grp = prev[g:g + 4]; S[base + nxt] = 8; C[base + nxt] = grp + [None] * (4 - len(grp)); lvl.append(base + nxt); nxt += 1
            prev = lvl
        return prev[0], nxt                      # final element, number of elements used
    fm, size = collect(main_masks, 0); fh, size_h = collect(hyp_masks, size); size2 = size + size_h
    v, k = assume
    link_port = None
    if link:
        elem = 7 * v + k; link_port = C[elem].index(None); C[elem][link_port] = fh
    return C, S, fm, fh, size, size2, link_port

SCEN = {
    "A_new_knowledge": dict(n=3, edges=TRI, main=[3, 5, 5], hyp=[1, 5, 5], assume=(0, 0), control=True,
        main_sets={0: [3, 5, 5], 6: [3, 5, 5], 7: [2, 5, 5]}, hyp_sets={4: [1, 0, 0]}, hyp_9_at=6, main_9_at=None, stable=8),
    "B_cascade": dict(n=3, edges=TRI, main=[3, 3, 3], hyp=[1, 3, 3], assume=(0, 0), control=True,
        main_sets={0: [3, 3, 3], 6: [3, 3, 3], 7: [2, 3, 3], 9: [2, 1, 1], 11: [2, 0, 0]}, hyp_sets=None, hyp_9_at=6, main_9_at=13, stable=None),
    "C_admissible_assumption": dict(n=3, edges=TRI, main=[3, 5, 5], hyp=[2, 5, 5], assume=(0, 1), control=False,
        main_sets={0: [3, 5, 5], 24: [3, 5, 5]}, hyp_sets=None, hyp_9_at=None, main_9_at=None, stable=None),
    "D_K4_hidden": dict(n=4, edges=K4, main=[1, 7, 7, 7], hyp=[1, 2, 7, 7], assume=(1, 1), control=True,
        main_sets={0: [1, 7, 7, 7], 2: [1, 6, 6, 6], 7: [1, 4, 6, 6], 9: [1, 4, 2, 2], 11: [1, 4, 0, 0]}, hyp_sets=None, hyp_9_at=6, main_9_at=13, stable=None),
    "E_boundary": dict(n=4, edges=K4, main=[7, 7, 7, 7], hyp=[1, 7, 7, 7], assume=(0, 0), control=False,
        main_sets={0: [7, 7, 7, 7], 24: [7, 7, 7, 7]}, hyp_sets=None, hyp_final_set=[1, 6, 6, 6], hyp_9_at=None, main_9_at=None, stable=None),
}

def decode(st, n, base):
    return [sum(1 << k for k in range(3) if st[base + 7 * i + k] == 2) for i in range(n)]

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0054"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0); G = 24
    log(f"EXP-0054 knowledge through assumption — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]} (EXP-0053 with state-2 row 0220)  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]} (unchanged)  {G} generations")
    fmt = lambda ms: " ".join(format(m, "x") for m in ms)
    for name, sc in SCEN.items():
        for mode in (["linked", "control_no_link"] if sc["control"] else ["linked"]):
            C, S, fm, fh, size, size2, lp = build(sc["n"], sc["edges"], sc["main"], sc["hyp"], sc["assume"], link=(mode == "linked"))
            alloc = size2
            log(f"=== {name} [{mode}]: main {sc['main']}, hypothesis vertex {sc['assume'][0]} colour {'ABC'[sc['assume'][1]]} -> hyp {sc['hyp']}; main elements 0..{size-1} (final {fm}), hyp {size}..{alloc-1} (final {fh})"
                + (f"; link: element {7*sc['assume'][0]+sc['assume'][1]} port {lp} -> {fh}" if lp is not None else "; no link") + " ===")
            d = export_config(P, T, C, S, out / f"{name}_{mode}")
            reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
            r, _ = s4.read(); states = [r["data"]]; rec(dict(scenario=name, mode=mode, gen=0, bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
            for g in range(1, G + 1):
                s4.step(1); r, _ = s4.read(); states.append(r["data"]); rec(dict(scenario=name, mode=mode, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
            n = sc["n"]
            ms = [decode(st, n, 0) for st in states]; hs = [decode(st, n, size) for st in states]
            fmain = [st[fm] for st in states]; fhyp = [st[fh] for st in states]
            log(f"  main sets      : " + " ".join(f"g{g}:{fmt(ms[g])}" for g in range(G + 1)))
            log(f"  hyp sets       : " + " ".join(f"g{g}:{fmt(hs[g])}" for g in range(G + 1)))
            log(f"  final main {fm}: {fmain}")
            log(f"  final hyp  {fh}: {fhyp}")
            stable = next((g for g in range(G) if all(states[k] == states[g] for k in range(g, G + 1))), None)
            h9 = next((g for g, v in enumerate(fhyp) if v == 9), None); m9 = next((g for g, v in enumerate(fmain) if v == 9), None)
            log(f"  full state stable from g{stable}; hyp contradiction (9) first at g{h9}; main contradiction (9) first at g{m9}")
            if mode == "linked":
                okm = all(ms[g] == e for g, e in sc["main_sets"].items()); okh = all(hs[g] == e for g, e in (sc["hyp_sets"] or {}).items())
                okh2 = all(hs[-1] == e for e in [sc["hyp_final_set"]]) if sc.get("hyp_final_set") else True
                ok9 = (h9 == sc["hyp_9_at"]) and (m9 == sc["main_9_at"])
                oks = (stable == sc["stable"]) if sc["stable"] is not None else True
                log(f"  reviewer's expectations: main sets {'MATCH' if okm else 'DIFFERENT'}; hyp sets {'MATCH' if okh and okh2 else 'DIFFERENT'}; contradictions at expected generations {'MATCH' if ok9 else 'DIFFERENT'}; stability {'MATCH' if oks else 'DIFFERENT'}")
                log(f"  both finals 8 at the end: {fmain[-1] == 8 and fhyp[-1] == 8}")
            else:
                log(f"  control: hyp contradiction still arises (g{h9}); main sets unchanged from g0: {all(ms[g] == ms[0] for g in range(G + 1))}; main final stays 8: {all(v == 8 for v in fmain)}")
            log(f"  unused elements are 1 in all reads: {all(all(x == 1 for x in st[alloc:]) for st in states)}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
