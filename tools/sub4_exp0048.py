#!/usr/bin/env python3
"""EXP-0048: reversible evolution on the frozen S4 bench (same bitstream, same transport).
Reviewer's P/T verbatim, C = C_grid(), S as given. Forward N generations (full physical state
read after each), then the ACTUAL FPGA state after N is direction-flipped (high pair 01 -> 10,
i.e. 4->8, 5->9, 6->A, 7->B; low two bits kept), loaded as S with P/T/C unchanged, and N
generations are run again. Checks: reverse trace == flipped forward trace in reverse order;
final reverse state == flipped initial state (8 where 4, A where 6). The forward history is
used ONLY for verification, never as an input."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config, cfgsum
from substrate.sub4_model import C_grid, step4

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
hx = lambda st: "".join(f"{v:x}" for v in st)

def run_trace(s4, cfg_dir, n, tag, rec, log):
    """load, read g0, then step 1 + read n times; returns list of physical states F[0..n]"""
    reps = s4.load(cfg_dir)
    for nm, r, _ in reps:
        rec(dict(trace=tag, step=f"load_{nm}", status=r["status"], bank=r["bank"], cfgsum=r["cfgsum"], gen=r["gen"]))
    act = reps[-1][1]
    log(f"  {tag}: loaded {Path(cfg_dir).name}; bank {act['bank']} cfgsum {act['cfgsum']}; statuses {' '.join(str(r['status']) for _, r, _ in reps)}")
    r, _ = s4.read(); F = [r["data"]]; rec(dict(trace=tag, gen=r["gen"], bank=r["bank"], cfgsum=r["cfgsum"], states=r["data"]))
    for g in range(1, n + 1):
        r, _ = s4.step(1); rd, _ = s4.read()
        rec(dict(trace=tag, gen=rd["gen"], bank=rd["bank"], cfgsum=rd["cfgsum"], states=rd["data"], step_status=r["status"]))
        F.append(rd["data"])
    return F, act

def experiment(s4, n, out, rec, log):
    log(f"=== N = {n} generations ===")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  C = C_grid()  S sha256 {hashlib.sha256(' '.join(S_TXT).encode()).hexdigest()[:16]}")
    d_fwd = export_config(P, T, C, S0, out / f"N{n}_forward")
    F, act = run_trace(s4, d_fwd, n, f"forward N={n}", rec, log)
    log(f"  forward g0 : {hx(F[0])}")
    for g in (1, 2, n // 2, n):
        log(f"  forward g{g:<3}: {hx(F[g])}")
    log(f"  forward g0 == S: {F[0] == S0}")
    # the actual FPGA state after n generations is the ONLY input to the reverse evolution
    S_rev = flip(F[n])
    log(f"  actual FPGA state after {n} generations (read): {hx(F[n])}")
    log(f"  direction flipped 01->10 (4->8,5->9,6->A,7->B), used as S: {hx(S_rev)}")
    d_rev = export_config(P, T, C, S_rev, out / f"N{n}_reverse")
    for k in ("P", "T", "C"):
        same = (Path(d_fwd, f"{k}.mem").read_bytes() == Path(d_rev, f"{k}.mem").read_bytes())
        log(f"  {k}.mem unchanged: {same}")
    R, act2 = run_trace(s4, d_rev, n, f"reverse N={n}", rec, log)
    log(f"  reverse g0 == flipped forward g{n}: {R[0] == flip(F[n])}")
    ok_all = True; first_bad = None
    for k in range(0, n + 1):
        if R[k] != flip(F[n - k]):
            ok_all = False; first_bad = k; break
    log(f"  reverse trace == flipped forward trace in reverse order (R[k] == flip(F[N-k]), k=0..{n}): {ok_all}" + (f"  (first mismatch at k={first_bad})" if first_bad is not None else ""))
    final_ok = R[n] == flip(S0)
    pos_ok = all((R[n][i] == 8) == (S0[i] == 4) and (R[n][i] == 10) == (S0[i] == 6) for i in range(64))
    log(f"  final reverse state: {hx(R[n])}")
    log(f"  recovery of the initial state (8 where 4, A where 6): {final_ok and pos_ok}")
    # independent information only: software model agreement (never used as input)
    m = list(S0); mok = True
    for g in range(1, n + 1):
        m = step4(P, T, C, m); mok &= (m == F[g])
    mr = list(S_rev)
    for g in range(1, n + 1):
        mr = step4(P, T, C, mr); mok &= (mr == R[g])
    log(f"  (independent) software model == FPGA for both traces: {mok}")
    return ok_all and final_ok and pos_ok

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0048"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0)
    log(f"EXP-0048 reversible evolution — physical traces  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    ok32 = experiment(s4, 32, out, rec, log)
    ok128 = experiment(s4, 128, out, rec, log)
    log(f"RESULT: N=32 {'PASS' if ok32 else 'FAIL'}, N=128 {'PASS' if ok128 else 'FAIL'}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
