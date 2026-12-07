#!/usr/bin/env python3
"""EXP-0047: wave of contradiction — reviewer's P/T (verbatim) for bipartiteness of the reachable
component of an undirected graph (degree <= 4). Four physical configurations A-D are loaded
into the already-flashed S4 bench (same bitstream, same transport); the full 64-state reply is
recorded after every generation. Configurations are never modified: any discrepancy with the
reviewer's expected traces (or with the software model) is reported, not fixed."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config, cfgsum, STATUS
from substrate.sub4_model import step4

P_TXT = ["0000 0000 0000 0000"] * 2 + ["0304 0304 0304 0304", "0308 0308 0308 0308", "030c 030c 030c 030c", "030c 030c 030c 030c"] + ["0000 0000 0000 0000"] * 10
T_TXT = ["0000000000000000", "1111111111111111", "2888888888888888", "3999999999999999", "5333333333333333",
         "4222222222222222", "6666666666666666", "7777777777777777", "8888888888888888", "9999999999999999",
         "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", "cccccccccccccccc", "dddddddddddddddd", "eeeeeeeeeeeeeeee", "ffffffffffffffff"]
P = [[int(x, 16) for x in row.split()] for row in P_TXT]
T = [[int(ch, 16) for ch in row] for row in T_TXT]

GRAPHS = {   # name: (edges in insertion order, vertices, reviewer's expected states of the vertices per generation)
    "A_even_cycle_4": ([(0, 1), (1, 2), (2, 3), (3, 0)], [0, 1, 2, 3], ["2444", "2353", "2323"]),
    "B_odd_cycle_3": ([(0, 1), (1, 2), (2, 0)], [0, 1, 2], ["244", "233", "299", "899"]),
    "C_two_components_5": ([(0, 1), (2, 3), (3, 4), (4, 2)], [0, 1, 2, 3, 4], ["24444", "23555", "23444", "23555"]),
    "D_odd_cycle_long_path_7": ([(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 4)], [0, 1, 2, 3, 4, 5, 6],
                                ["2444444", "2355555", "2324444", "2323555", "2323244", "2323233", "2323299", "2323899",
                                 "2329899", "2389899", "2989899", "8989899"]),
}
GENS = {"A_even_cycle_4": 8, "B_odd_cycle_3": 8, "C_two_components_5": 10, "D_odd_cycle_long_path_7": 16}

def build(name):
    edges, verts, expect = GRAPHS[name]
    C = [[None] * 4 for _ in range(64)]
    for u, v in edges:                       # neighbours in ports in edge-insertion order, both directions
        C[u][C[u].index(None)] = v
        C[v][C[v].index(None)] = u
    S = [1] * 64                             # unused = 1 (inactive)
    for v in verts: S[v] = 4                 # graph vertices = 4
    S[0] = 2                                 # source = 2
    return C, S, expect, verts

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0047"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG, JS = [], []
    def log(s=""):
        print(s, flush=True); LOG.append(s)
    def rec(d):
        JS.append(d); js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0)
    log(f"EXP-0047 physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (flashed in EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256((' '.join(P_TXT)).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256((' '.join(T_TXT)).encode()).hexdigest()[:16]} (verbatim)")
    mismatches = 0
    for name, (edges, verts, expect) in GRAPHS.items():
        C, S, expect, verts = build(name)
        d = export_config(P, T, C, S, out / name)
        cs = cfgsum(dict(S=bytes(S), C=bytes((0x80 if C[e][p] is None else C[e][p]) for e in range(64) for p in range(4)),
                         P=b"".join(bytes([P[o][p] & 0xFF, P[o][p] >> 8]) for o in range(16) for p in range(4)), T=bytes(T[o][m] for o in range(16) for m in range(16))))
        log(f"--- {name}: edges {edges}, vertices {verts}, files {d.relative_to(ROOT)} (cfgsum {cs}) ---")
        t0 = time.time(); reps = s4.load(d); dt = time.time() - t0
        for nm, r, _ in reps:
            rec(dict(config=name, step=f"load_{nm}", status=r["status"], bank=r["bank"], cfgsum=r["cfgsum"], gen=r["gen"], t=time.time()))
        act = reps[-1][1]
        statuses = " ".join(f"{nm}={r['status']}" for nm, r, _ in reps)
        log(f"load S,C,P,T + activate: {statuses}; bank {act['bank']} cfgsum {act['cfgsum']} ({'==' if act['cfgsum']==cs else '!='} expected {cs}); {1000*dt:.1f} ms")
        # generation 0 and every following generation: full 64-state reply recorded
        r, _ = s4.read(); rec(dict(config=name, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"], t=time.time()))
        log(f"g{r['gen']:2d}: {''.join(f'{v:x}' for v in r['data'])}")
        model = list(S); prev = r["data"]; bad = 0
        for g in range(1, GENS[name] + 1):
            r, _ = s4.step(1); rd, _ = s4.read()
            rec(dict(config=name, gen=rd["gen"], bank=rd["bank"], cfgsum=rd["cfgsum"], states=rd["data"], step_status=r["status"], t=time.time()))
            st = rd["data"]; model = step4(P, T, C, model)
            active = "".join(f"{st[v]:x}" for v in verts)
            exp = expect[g] if g < len(expect) else (expect[-1] if name != "C_two_components_5" else None)
            ok_exp = (exp is None) or (active == exp)
            ok_model = st == model
            same = st == prev; prev = st
            if not (ok_exp and ok_model): mismatches += 1; bad += 1
            log(f"g{rd['gen']:2d}: {''.join(f'{v:x}' for v in st)}  active={active}  expected={exp or '-'}  {'ok' if ok_exp else 'MISMATCH vs reviewer'}  {'model==fpga' if ok_model else 'MODEL MISMATCH'}{'  (stable)' if same else ''}")
        log(f"{name}: {'PASS' if bad == 0 else f'{bad} DISCREPANCIES'} (reviewer expected trace + software model, {GENS[name]} generations read)")
    log(f"END {time.strftime('%H:%M:%S')}  discrepancies (reviewer expected or software model): {mismatches}")
    log_path.write_text("\n".join(LOG) + "\n")
    print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
