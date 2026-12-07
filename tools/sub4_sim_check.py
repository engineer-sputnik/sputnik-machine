#!/usr/bin/env python3
"""EXP-0046 simulation of the full s4_top (iverilog): the Python host plays the real CLI
protocol (tools/s4_fpga.py frame/parse_reply) through a stimulus file; the machine's replies
are decoded from the logged TX edges. Configs come from the previous experiments' builders:
reachability on a random graph (EXP-0030), sort-particle motion (EXP-0024), threshold stability
(EXP-0031), dual-possibilities adder (EXP-0032). Full states are compared with substrate/sub4_model."""
import subprocess, sys, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from substrate.sub4_model import step4, run4, C_grid
from s4_fpga import frame, parse_reply, reply_len, decode_uart_edges

OUT = ROOT / "artifacts" / "s4" / "sim_cfg"
DIV_PS = 234 * 37037

# ---------------------------------------------------------------- configurations (existing experiments)
from sub4_configs import build_all
CFGS = build_all(OUT)
CS = {k: v["sum"] for k, v in CFGS.items()}

# ---------------------------------------------------------------- scenario: list of (request bytes, cmd, expectation)
R = []   # (bytes, cmd_for_length, check function or None)
def req(cmd, payload=b"", exp=None, raw=None):
    R.append((raw if raw is not None else frame(cmd, payload), cmd, exp))
def st(status, bank=None, cfgsum_=None, gen=None, data=None):
    return dict(status=status, bank=bank, cfgsum=cfgsum_, gen=gen, data=data)
def gens(P, T, C, S, n):
    h = [list(S)]
    for _ in range(n): h.append(step4(P, T, C, h[-1]))
    return h

req(8, b"", st(0, 0, 0, 0, [0] * 64))                                   # unconfigured machine
req(5, b"\x00\x00", st(5, 0, 0))                                         # activate without config
req(6, b"", st(0, 0, 0, 0))                                              # reset
req(7, b"\x00\x00", st(7, 0, 0, 0))                                      # step 0 -> bad arg
req(0x09, b"", st(3, 0, 0))                                              # unknown command
# --- sort particles (EXP-0024 'up' on the grid), every generation compared
c = CFGS["sort"]
for k, cmd in (("S", 1), ("C", 2), ("P", 3), ("T", 4)): req(cmd, c["cb"][k], st(0, 0, 0, 0))
req(5, bytes([CS["sort"] & 0xFF, CS["sort"] >> 8]), st(0, 1, CS["sort"], 0))
H = gens(c["P"], c["T"], c["C"], c["S"], 8)
req(8, b"", st(0, 1, CS["sort"], 0, H[0]))
for g in range(1, 6):
    req(7, b"\x01\x00", st(0, 1, CS["sort"], g)); req(8, b"", st(0, 1, CS["sort"], g, H[g]))
req(6, b"", st(0, 1, CS["sort"], 0)); req(8, b"", st(0, 1, CS["sort"], 0, H[0]))
req(7, b"\x06\x00", st(0, 1, CS["sort"], 6)); req(8, b"", st(0, 1, CS["sort"], 6, H[6]))
# --- damaged frames must not change the active configuration
req(1, c["cb"]["S"][:9], st(4, 1, CS["sort"]))                           # truncated S -> silence -> timeout
req(5, bytes([CS["sort"] & 0xFF, CS["sort"] >> 8]), st(5, 1, CS["sort"]))   # flags cleared -> incomplete
bad = bytearray(c["cb"]["T"]); bad[5] = 0x10
req(4, bytes(bad), st(1, 1, CS["sort"]))                                 # byte > 15
req(5, bytes([CS["sort"] & 0xFF, CS["sort"] >> 8]), st(5, 1, CS["sort"]))
req(1, c["cb"]["S"], st(2, 1, CS["sort"]), raw=frame(1, c["cb"]["S"])[:-1] + b"\x00")   # bad checksum
req(5, bytes([CS["sort"] & 0xFF, CS["sort"] >> 8]), st(5, 1, CS["sort"]))
req(8, b"", st(0, 1, CS["sort"], 6, H[6]))                               # state and config untouched
# --- reachability on a random graph (EXP-0030)
c = CFGS["reach"]
for k, cmd in (("S", 1), ("C", 2), ("P", 3), ("T", 4)): req(cmd, c["cb"][k], st(0, 1, CS["sort"], 6))
req(5, bytes([CS["reach"] & 0xFF, CS["reach"] >> 8]), st(0, 0, CS["reach"], 0))
H = gens(c["P"], c["T"], c["C"], c["S"], 103)
req(8, b"", st(0, 0, CS["reach"], 0, H[0]))
for g in range(1, 4):
    req(7, b"\x01\x00", st(0, 0, CS["reach"], g)); req(8, b"", st(0, 0, CS["reach"], g, H[g]))
req(7, bytes([100, 0]), st(0, 0, CS["reach"], 103)); req(8, b"", st(0, 0, CS["reach"], 103, H[103]))
# --- threshold stability on a random graph (EXP-0031)
c = CFGS["stab"]
for k, cmd in (("S", 1), ("C", 2), ("P", 3), ("T", 4)): req(cmd, c["cb"][k], st(0, 0, CS["reach"], 103))
req(5, bytes([CS["stab"] & 0xFF, CS["stab"] >> 8]), st(0, 1, CS["stab"], 0))
H = gens(c["P"], c["T"], c["C"], c["S"], 102)
for g in range(1, 3):
    req(7, b"\x01\x00", st(0, 1, CS["stab"], g)); req(8, b"", st(0, 1, CS["stab"], g, H[g]))
req(7, bytes([100, 0]), st(0, 1, CS["stab"], 102)); req(8, b"", st(0, 1, CS["stab"], 102, H[102]))
# --- 4-bit adder via dual possibilities (EXP-0032)
c = CFGS["adder"]
for k, cmd in (("S", 1), ("C", 2), ("P", 3), ("T", 4)): req(cmd, c["cb"][k], st(0, 1, CS["stab"], 102))
req(5, bytes([CS["adder"] & 0xFF, CS["adder"] >> 8]), st(0, 0, CS["adder"], 0))
H = gens(c["P"], c["T"], c["C"], c["S"], 40)
for g in range(1, 4):
    req(7, b"\x01\x00", st(0, 0, CS["adder"], g)); req(8, b"", st(0, 0, CS["adder"], g, H[g]))
req(7, bytes([37, 0]), st(0, 0, CS["adder"], 40)); req(8, b"", st(0, 0, CS["adder"], 40, H[40]))
req(5, bytes([CS["adder"] & 0xFF, CS["adder"] >> 8]), st(5, 0, CS["adder"], 40))   # flags cleared by activation

# ---------------------------------------------------------------- run the simulation
Path(ROOT / "artifacts/s4/sim_stim.txt").write_text("\n".join(str(x) for b, _, _ in R for x in list(b) + [256]) + "\n")
SRC = "hardware/s4/s4_core.v hardware/s4/s4_loader.v hardware/s4/s4_uart_io.v hardware/s4/s4_top.v hardware/substrate/uart_rx.v game_slice/uart_tx.v hardware/s4/sim/tb_s4.v"
subprocess.run(["bash", "-c", f"iverilog -g2012 -o /tmp/tb_s4 {SRC}"], check=True)
out = subprocess.run(["/tmp/tb_s4"], capture_output=True, text=True, cwd=ROOT).stdout
edges, t_end, xedges = [], None, 0
for l in out.splitlines():
    p = l.split()
    if p[0] == "TXE":
        if p[2] in ("x", "z"): xedges += 1; continue
        edges.append((float(p[1]), int(p[2])))
    elif p[0] == "END": t_end = float(p[1])
    elif p[0] == "SIMTIMEOUT": print("SIM TIMEOUT"); sys.exit(1)
bytes_ = [b for (t, b) in decode_uart_edges(edges, DIV_PS) if t <= t_end]
# sequential decode: one reply per request, length by command
pos = 0; ok = True; nrep = 0; VERBOSE = '-v' in sys.argv
for (rq, cmd, exp) in R:
    n = reply_len(cmd)
    if pos + n > len(bytes_): ok = False; print(f"missing reply for cmd {cmd}"); break
    r = parse_reply(bytes(bytes_[pos:pos+n])); pos += n; nrep += 1
    if VERBOSE: print(f"cmd {cmd:02x}: {r['status']} bank={r['bank']} cfg={r['cfgsum']} gen={r['gen']} data={(r['data'] or [])[:8]}")
    for k, v in exp.items():
        if v is not None and r[k] != v:
            ok = False; print(f"cmd {cmd:02x}: field {k}: got {r[k]} expected {v}"); break
print(f"replies {nrep}/{len(R)} decoded and checked; TX bytes {len(bytes_)}; stray bytes {len(bytes_)-pos}; x-edges {xedges}")
print("PASS: EXP-0046 S4 bench (simulation)" if ok and pos == len(bytes_) else "FAIL: EXP-0046 S4 bench (simulation)")
sys.exit(0 if ok and pos == len(bytes_) else 1)
