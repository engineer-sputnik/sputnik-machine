#!/usr/bin/env python3
"""EXP-0049: admissible past on the frozen S4 bench (same bitstream/transport; P/T/C/S of EXP-0048).
Per scenario: forward N generations physically; the ACTUAL read FPGA state is damaged in one bit
(i = 2*element + low-bit index); 129 candidates = {no correction} U {invert one of the 128 state
bits}; each candidate is direction-flipped (4-7 -> 8-B), loaded as S (P/T/C unchanged) and run N
generations backwards on the FPGA; admissible past = all 64 elements in {8, A}. This script only
enumerates candidates, moves data, reads results and checks admissibility. It never selects a
single candidate and compares with the known initial state only AFTER the results."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config
from substrate.sub4_model import C_grid

P_TXT = (["0000 0000 0000 0000"] * 4 + ["0cc0 0cc0 0cc0 0cc0"] * 4 + ["0aa0 0aa0 0aa0 0aa0"] * 4 + ["0000 0000 0000 0000"] * 4)
T_TXT = ["0000000000000000", "1111111111111111", "2222222222222222", "3333333333333333",
         "4666666466646444", "6444444644464666", "5777777577757555", "7555555755575777",
         "8999999899989888", "abbbbbbabbbabaaa", "9888888988898999", "baaaaaabaaababbb",
         "cccccccccccccccc", "dddddddddddddddd", "eeeeeeeeeeeeeeee", "ffffffffffffffff"]
S_TXT = ["44444444", "44444444", "44444444", "44466444", "44464444", "44444444", "44444444", "44444444"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
C = C_grid()
S0 = [int(c, 16) for row in S_TXT for c in row]
FLIP = {4: 8, 5: 9, 6: 10, 7: 11}
flip = lambda st: [FLIP.get(v, v) for v in st]
bit = lambda st, i: (st[i // 2] >> (i % 2)) & 1
def invert(st, i):
    st = list(st); st[i // 2] ^= (1 << (i % 2)); return st
admissible = lambda st: all(v in (8, 10) for v in st)
hx = lambda st: "".join(f"{v:x}" for v in st)
SCENARIOS = {"A": (2, 2, [2]), "B": (4, 2, [2, 16]), "C": (8, 1, [1, 127])}   # name: (N, damaged bit i, reviewer's expected admissible)

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0049"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0)
    log(f"EXP-0049 admissible past — physical results  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P/T/C/S of EXP-0048 unchanged: P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}, T {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}, C_grid(), S {hashlib.sha256(' '.join(S_TXT).encode()).hexdigest()[:16]}")
    cand_dir = out / "candidate"      # one staging directory, rewritten per candidate (S.mem only differs)
    results = {}
    for name, (n, dmg, expected) in SCENARIOS.items():
        log(f"=== scenario {name}: N={n}, damaged bit i={dmg} (element {dmg//2}, low-bit {dmg%2}) ===")
        d_fwd = export_config(P, T, C, S0, out / f"{name}_forward")
        reps = s4.load(d_fwd); act = reps[-1][1]
        log(f"forward: load statuses {' '.join(str(r['status']) for _, r, _ in reps)}, bank {act['bank']} cfgsum {act['cfgsum']}")
        r, _ = s4.read(); F = [r["data"]]
        for g in range(1, n + 1):
            s4.step(1); rd, _ = s4.read(); F.append(rd["gen"] and rd["data"])
        log(f"forward g0: {hx(F[0])}")
        for g in range(1, n + 1): log(f"forward g{g}: {hx(F[g])}")
        observed = F[n]                                       # the ACTUAL read FPGA state after N generations
        damaged = invert(observed, dmg)                       # damage exactly one bit of the observed state
        rec(dict(scenario=name, forward=F, damaged_bit=dmg, observed=observed, damaged_state=damaged))
        log(f"observed FPGA state after {n} (read): {hx(observed)}")
        log(f"damaged (bit {dmg} inverted):     {hx(damaged)}   differs at element {dmg//2}: {observed[dmg//2]:x} -> {damaged[dmg//2]:x}")
        adm = []; past_of = {}; t0 = time.time()
        for cand in [None] + list(range(128)):
            st = damaged if cand is None else invert(damaged, cand)
            S_rev = flip(st)
            export_config(P, T, C, S_rev, cand_dir)
            reps = s4.load(cand_dir)
            assert all(r["status"] == 0 for _, r, _ in reps), reps
            r0, _ = s4.read()
            assert r0["data"] == S_rev
            s4.step(n); rf, _ = s4.read()
            ok = admissible(rf["data"])
            rec(dict(scenario=name, candidate=cand, cfgsum=reps[-1][1]["cfgsum"], past=rf["data"], admissible=ok))
            if ok: adm.append(cand); past_of[cand] = rf["data"]; log(f"  candidate {cand!s:>4}: admissible past {hx(rf['data'])}")
        dt = time.time() - t0
        log(f"scenario {name}: admissible candidates {adm}  ({len(adm)} of 129); reviewer expected {expected}; {'MATCH' if adm == expected else 'DIFFERENT'}; 129 reverse computations on FPGA in {dt:.0f} s")
        # only now: comparison with the known initial state (never used for selection)
        known = flip(S0)
        for cand in adm:
            log(f"  (after the results) candidate {cand}: past == known initial state (direction-flipped): {past_of[cand] == known}")
        log(f"  known initial state (direction-flipped): {hx(known)}")
        results[name] = adm
    log(f"END {time.strftime('%H:%M:%S')}  results: {results}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
