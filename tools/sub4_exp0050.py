#!/usr/bin/env python3
"""EXP-0050: self-healing space on the frozen S4 bench (same bitstream/transport).
Reviewer's P/T verbatim, C = 8x8 torus, S as given. One FPGA generation forms the encoded
message (states C-F: low two bits = information + check). For every trial the ACTUAL read message
is recoded C-F -> 0-3 (low two bits kept), one of the 128 low bits is inverted (i = 2*element +
low-bit index) or nothing is damaged, the state is loaded as S (P/T/C unchanged), exactly three
generations run on the FPGA, and the result is read and compared with the encoded message.
This script only loads, recodes, damages, reads and compares: no check bits, no localisation,
no correction here. Negative control: two damaged bits (i=0 and i=3), no guarantee."""
import sys, time, json, hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, export_config

P_TXT = (["000a 000a 000a 000a"] * 4 + ["00c0 00c0 00c0 00c0"] * 4 + ["0a00 0a00 0a00 0a00"] * 4 + ["0000 0000 0000 0000"] * 4)
T_TXT = ["4664644664464664", "5775755775575775", "6446466446646446", "7557577557757557",
         "8888888888888889", "9999999999999998", "aaaaaaaaaaaaaaab", "bbbbbbbbbbbbbbba",
         "ceececceecceceec", "dffdfddffddfdffd", "ceececceecceceec", "dffdfddffddfdffd",
         "cccccccccccccccc", "dddddddddddddddd", "eeeeeeeeeeeeeeee", "ffffffffffffffff"]
S1_TXT = ["88888888", "88888888", "88888888", "88899888", "88898888", "88888888", "88888888", "88888888"]
S2_TXT = ["89898989", "98989898", "89898989", "98989898", "89898989", "98989898", "89898989", "98989898"]
P = [[int(x, 16) for x in r.split()] for r in P_TXT]
T = [[int(c, 16) for c in r] for r in T_TXT]
C = [[((i // 8 - 1) % 8) * 8 + i % 8, ((i // 8 + 1) % 8) * 8 + i % 8,            # torus: up, down
      (i // 8) * 8 + (i % 8 - 1) % 8, (i // 8) * 8 + (i % 8 + 1) % 8] for i in range(64)]   # left, right
rows = lambda t: [int(c, 16) for row in t for c in row]
S1, S2 = rows(S1_TXT), rows(S2_TXT)
def invert(st, i):
    st = list(st); st[i // 2] ^= (1 << (i % 2)); return st
hx = lambda st: "".join(f"{v:x}" for v in st)

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    out = ROOT / "artifacts" / "s4" / "exp0050"; out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_path, js_path = out / f"physical_{ts}.log", out / f"physical_{ts}.jsonl"
    LOG = []
    def log(s=""): print(s, flush=True); LOG.append(s)
    def rec(d): js_path.open("a").write(json.dumps(d) + "\n")
    s4 = S4(port, settle=1.0)
    log(f"EXP-0050 self-healing space — physical results  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {hashlib.sha256((ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()} (EXP-0046, not rebuilt/reflashed)")
    log(f"P sha256 {hashlib.sha256(' '.join(P_TXT).encode()).hexdigest()[:16]}  T sha256 {hashlib.sha256(' '.join(T_TXT).encode()).hexdigest()[:16]}  C = 8x8 torus, all 64 active")
    cand_dir = out / "candidate"       # staging directory rewritten per trial (only S.mem differs)
    trial_dir = out / "trial"

    def encode(S, name):
        d = export_config(P, T, C, S, out / f"{name}_source")
        reps = s4.load(d); assert all(r["status"] == 0 for _, r, _ in reps)
        r0, _ = s4.read(); assert r0["data"] == S
        s4.step(1); r1, _ = s4.read()                       # one generation forms the encoded message
        M = r1["data"]
        log(f"{name}: source S loaded (cfgsum {reps[-1][1]['cfgsum']}), one FPGA generation -> encoded message (read):")
        log(f"  {hx(M)}   states: {sorted(set(M))}")
        rec(dict(msg=name, encoded=M, gen=r1["gen"]))
        return M

    def trials(M, name, trace_idx=(0, 1, 64)):
        okc = 0; fails = []; t0 = time.time()
        M03 = [v & 3 for v in M]                      # recode C-F -> 0-3, low two bits kept
        log(f"  recoded C-F -> 0-3: {hx(M03)}")
        for cand in [None] + list(range(128)):
            st = M03 if cand is None else invert(M03, cand)
            export_config(P, T, C, st, cand_dir)
            reps = s4.load(cand_dir); assert all(r["status"] == 0 for _, r, _ in reps)
            trace = []
            if cand in trace_idx:
                r, _ = s4.read(); trace.append(r["data"])
                for _ in range(3): s4.step(1); r, _ = s4.read(); trace.append(r["data"])
            else:
                s4.step(3); r, _ = s4.read()
            res = r["data"]; ok = (res == M)
            okc += ok
            rec(dict(msg=name, candidate=cand, cfgsum=reps[-1][1]["cfgsum"], damaged=st, result=res, restored=ok, trace=trace))
            if not ok: fails.append(cand)
        dt = time.time() - t0
        log(f"{name}: {okc}/129 trials restored the encoded message completely (incl. check bits); failures: {fails}; 129 trials in {dt:.0f} s")
        return okc, fails

    # ---- message 1: from the given S ----
    M1 = encode(S1, "message1")
    ok1, f1 = trials(M1, "message1")
    # ---- message 2: checkerboard source ----
    M2 = encode(S2, "message2_checkerboard")
    ok2, f2 = trials(M2, "message2_checkerboard")
    # ---- negative control: two damaged bits (i=0 and i=3), no guarantee ----
    for name, M in (("message1", M1), ("message2_checkerboard", M2)):
        st = invert(invert([v & 3 for v in M], 0), 3)
        export_config(P, T, C, st, trial_dir); reps = s4.load(trial_dir); assert all(r["status"] == 0 for _, r, _ in reps)
        s4.step(3); r, _ = s4.read()
        log(f"negative control {name}: bits 0 and 3 inverted -> after 3 generations restored: {r['data'] == M}")
        log(f"  encoded : {hx(M)}")
        log(f"  damaged : {hx(st)}")
        log(f"  result  : {hx(r['data'])}")
        rec(dict(msg=name, candidate="neg_0_3", damaged=st, result=r["data"], restored=r["data"] == M))
    # ---- a few full intermediate traces (from the recorded trials) ----
    for name in ("message1", "message2_checkerboard"):
        for l in js_path.open("r").read().splitlines():
            d = json.loads(l)
            if d.get("msg") == name and d.get("trace"):
                log(f"trace {name} candidate {d['candidate']}: g0 {hx(d['trace'][0])}")
                for g in (1, 2, 3): log(f"   g{g} {hx(d['trace'][g])}{'  == message' if d['trace'][g] == d['trace'][0] and g == 3 else ''}")
    log(f"RESULT: message1 {ok1}/129, checkerboard {ok2}/129 -> {'PASS' if ok1 == 129 and ok2 == 129 else 'FAIL'}")
    log_path.write_text("\n".join(LOG) + "\n"); print("log:", log_path, "\njsonl:", js_path)

if __name__ == "__main__":
    main()
