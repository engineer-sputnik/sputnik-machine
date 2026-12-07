#!/usr/bin/env python3
"""EXP-0046 physical check of the S4 bench on Tang Nano 9K over UART (one bitstream).
Configs from previous experiments (tools/sub4_configs.py); full states after every
generation are compared with substrate/sub4_model (step4/run4) and with the original
references (BFS for reachability, pruning for threshold stability, a+b+cin for the adder).
Timings: load (S,C,P,T + activation), activation ack, per-generation, read."""
import sys, time, functools
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from s4_fpga import S4, frame, STATUS, parse_reply
from sub4_configs import build_all, cfg_adder, pack
from substrate.sub4_model import step4, run4
from sub4_exp0031_stability import reference as stab_reference, random_instance, tables as stab_tables
from sub4_exp0032_possibilities import adder_build, pair_value
from sub4_exp0030_geometry import graph_adj, bfs
import random

LOG = []
def log(s=""):
    print(s, flush=True); LOG.append(s)

class Bench:
    def __init__(self, port):
        self.s = S4(port, settle=1.0); self.fails = 0; self.bank = 0; self.cfgsum = 0
    def check(self, cond, msg):
        if not cond: self.fails += 1; log(f"  FAIL: {msg}")
        return cond
    def expect(self, r, status=0, bank=None, cfgsum_=None, gen=None, data=None, what=""):
        ok = self.check(r["status"] == status, f"{what}: status {r['status']} ({STATUS.get(r['status'])}) expected {status}")
        for k, v in (("bank", bank), ("cfgsum", cfgsum_), ("gen", gen), ("data", data)):
            if v is not None and r[k] != v: ok = False; self.fails += 1; log(f"  FAIL: {what}: {k} got {r[k]} expected {v}")
        return ok
    def load(self, cfg):
        t0 = time.time(); reps = self.s.load(cfg["dir"]); dt = time.time() - t0
        for name, r, _ in reps: self.expect(r, 0, what=f"{cfg['name']}.{name}")
        act = reps[-1][1]
        self.expect(act, 0, bank=1 - self.bank, cfgsum_=cfg["sum"], gen=0, what=f"{cfg['name']}.ACT")
        self.bank, self.cfgsum = act["bank"], act["cfgsum"]
        return dt, act
    def step_read(self, n):
        r, dt = self.s.step(n); rd, dtr = self.s.read()
        return r, rd, dt, dtr
    def run_compare(self, cfg, gens, label):
        """one generation at a time, full-state compare; returns last state"""
        s = list(cfg["S"]); t1 = None
        for g in range(1, gens + 1):
            r, rd, dt, dtr = self.step_read(1)
            self.expect(r, 0, bank=self.bank, cfgsum_=self.cfgsum, gen=g, what=f"{label} step gen {g}")
            s = step4(cfg["P"], cfg["T"], cfg["C"], s)
            self.expect(rd, 0, bank=self.bank, cfgsum_=self.cfgsum, gen=g, data=s, what=f"{label} read gen {g}")
            if g == 1: t1 = dt
        return s, t1, dtr

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB1"
    b = Bench(port); s4 = b.s
    log(f"EXP-0046 physical check  {time.strftime('%Y-%m-%d %H:%M:%S %Z')}  port {port}")
    log(f"bitstream artifacts/s4/s4.fs sha256 {__import__('hashlib').sha256(Path(ROOT/'artifacts/s4/s4.fs').read_bytes()).hexdigest()}")
    t0 = time.time(); r, dt = s4.read()
    b.expect(r, 0, bank=0, cfgsum_=0, gen=0, data=[0]*64, what="power-up read")
    log(f"power-up: {r['status']} bank {r['bank']} cfgsum {r['cfgsum']} gen {r['gen']} (read reply {1000*dt:.1f} ms)")
    r, dt = s4.xfer(5, b"\x00\x00"); b.expect(r, 5, what="activate before any config")
    log(f"activate without config: status {r['status']} ({STATUS[5]})")
    CFGS = build_all(ROOT / "artifacts" / "s4" / "cfg")
    cb = CFGS["sort"]["cb"]
    r, dt = s4.xfer(2, cb["C"][:100]); b.expect(r, 4, what="truncated C"); log(f"truncated C frame: status {r['status']} ({STATUS[4]}) after {1000*dt:.0f} ms")
    r, _ = s4.xfer(5, bytes([CFGS['sort']['sum'] & 0xFF, CFGS['sort']['sum'] >> 8])); b.expect(r, 5, what="activate after truncated")
    bad = bytearray(cb["T"]); bad[5] = 0x10; r, _ = s4.xfer(4, bytes(bad)); b.expect(r, 1, what="T byte > 15"); log(f"T byte > 15: status {r['status']} ({STATUS[1]})")
    s4.buf.clear(); s4.send_raw(frame(1, cb["S"])[:-1] + b"\x00"); r = parse_reply(s4._read(11, 5.0))
    b.expect(r, 2, what="bad checksum"); log(f"bad checksum: status {r['status']} ({STATUS[2]})")
    r, _ = s4.xfer(0x09); b.expect(r, 3, what="unknown cmd"); log(f"unknown cmd: status {r['status']} ({STATUS[3]})")
    r, _ = s4.xfer(7, b"\x00\x00"); b.expect(r, 7, what="step 0"); log(f"step 0: status {r['status']} ({STATUS[7]})")
    r, _ = s4.read(); b.expect(r, 0, bank=0, cfgsum_=0, what="still unconfigured after rejections")
    # ---------------- configurations, one bitstream ----------------
    for name in ("sort", "reach", "stab", "adder"):
        cfg = CFGS[name]; log(f"--- {name}: cfgsum {cfg['sum']} ---")
        dt, act = b.load(cfg)
        log(f"load S,C,P,T (704 B) + activate: {1000*dt:.1f} ms total; activation reply bank {act['bank']} cfgsum {act['cfgsum']}")
        r, _ = s4.read(); b.expect(r, 0, bank=b.bank, cfgsum_=b.cfgsum, gen=0, data=list(cfg["S"]), what=f"{name} gen0 == S")
        gens = 10 if name != "adder" else 12
        s, t1, dtr = b.run_compare(cfg, gens, name)
        log(f"{gens} generations step-by-step == model; step-1 round trip {1000*t1:.1f} ms, read round trip {1000*dtr:.1f} ms")
        # to the end of the computation in one command
        if name == "sort": n = 10; model = run4(cfg["P"], cfg["T"], cfg["C"], cfg["S"], 20)[-1]
        elif name == "reach": n = 200; model = run4(cfg["P"], cfg["T"], cfg["C"], cfg["S"], 210)[-1]
        elif name == "stab": n = 200; model = run4(cfg["P"], cfg["T"], cfg["C"], cfg["S"], 210)[-1]
        else: n = 28; model = run4(cfg["P"], cfg["T"], cfg["C"], cfg["S"], 40)[-1]
        ta = time.time(); r, dt = s4.step(n); rd, dtr = s4.read(); tb = time.time()
        b.expect(r, 0, gen=gens + n, what=f"{name} step {n}"); b.expect(rd, 0, gen=gens + n, data=model, what=f"{name} final == model")
        per_gen = 1e6 * (dt - (11 * 10 / 115200)) / n
        log(f"step {n}: reply after {1000*dt:.1f} ms -> {(dt - 11*10/115200)*1e6/n:.1f} us per generation (incl. request); read {1000*dtr:.1f} ms; final == model")
        if name == "reach":
            rng = random.Random(11); C = cfg["C"]; obst = {i for i in range(64) if cfg["S"][i] == 1}; a = cfg["S"].index(2)
            d = bfs(graph_adj(C, obst), a); got = {i for i in range(64) if rd["data"][i] in (2, 3)}
            b.check(got == set(d), f"reach: BFS set mismatch"); log(f"reachability == BFS: {len(got)} reachable nodes, match {got == set(d)}")
        if name == "stab":
            C, S, req, present = random_instance(random.Random(31)); got = {i for i in range(64) if rd["data"][i] >= 2}
            b.check(got == stab_reference(req, C, present), "stab: pruning reference mismatch"); log(f"threshold stability == pruning reference: {len(got)} survivors")
        if name == "adder":
            P, T, C, st, idx, nel = adder_build(9, 6, 1); sm = 16
            ok = all(pair_value(rd["data"], idx, f"SUM{k}") == (sm >> k) & 1 for k in range(4)) and pair_value(rd["data"], idx, "MAJ3") == (sm >> 4) & 1
            b.check(ok, "adder 9+6+1 decode"); log(f"adder 9+6+1 = 16 decoded from dual possibilities: {ok}")
        r, _ = s4.xfer(6); b.expect(r, 0, gen=0, what=f"{name} reset"); r, _ = s4.read(); b.expect(r, 0, gen=0, data=list(cfg["S"]), what=f"{name} reset == S")
    # ---------------- adder: all 512 input combinations (S changes, P/T/C the same) ----------------
    ok = 0; ta = time.time(); tl = []
    for a in range(16):
        for bb in range(16):
            for cin in (0, 1):
                P, T, C, st, idx, nel = adder_build(a, bb, cin)
                cfg = pack("adder", P, T, C, st, ROOT / "artifacts" / "s4" / "cfg" / f"adder_{a}_{bb}_{cin}")
                dt, act = b.load(cfg); tl.append(dt)
                s_ = 0
                r, _ = s4.step(40); b.expect(r, 0, gen=40, what=f"adder {a}+{bb}+{cin} step")
                rd, _ = s4.read()
                sm = a + bb + cin
                good = all(pair_value(rd["data"], idx, f"SUM{k}") == (sm >> k) & 1 for k in range(4)) and pair_value(rd["data"], idx, "MAJ3") == (sm >> 4) & 1
                good &= rd["data"] == run4(P, T, C, st, 40)[-1]
                ok += good
                if not good: log(f"  FAIL adder {a}+{bb}+{cin}")
    tb_ = time.time()
    log(f"adder: {ok}/512 input combinations correct on the FPGA (sum bits + carry-out) and == model; {512} loads, mean load {1000*sum(tl)/len(tl):.1f} ms; total {tb_-ta:.0f} s")
    # ---------------- rejections with an active configuration ----------------
    r, _ = s4.xfer(5, b"\x00\x00"); b.expect(r, 5, bank=b.bank, cfgsum_=b.cfgsum, what="activate incomplete (flags cleared)")
    r, _ = s4.xfer(4, CFGS["sort"]["cb"]["T"][:50]); b.expect(r, 4, bank=b.bank, cfgsum_=b.cfgsum, what="truncated T")
    r, _ = s4.read(); b.expect(r, 0, bank=b.bank, cfgsum_=b.cfgsum, what="config unchanged after rejections")
    log(f"rejections with active config: statuses 5/4, bank {r['bank']} cfgsum {r['cfgsum']} unchanged")
    log(f"RESULT: {'PASS' if b.fails == 0 else 'FAIL'} ({b.fails} failed checks)")
    out = ROOT / "artifacts" / "s4" / f"physical_{time.strftime('%Y%m%d_%H%M%S')}.log"
    out.write_text("\n".join(LOG) + "\n"); print("log:", out)
    sys.exit(0 if b.fails == 0 else 1)

if __name__ == "__main__":
    main()
