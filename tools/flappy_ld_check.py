#!/usr/bin/env python3
"""EXP-0045 simulation: Flappy -> Gravity Flip -> Flappy on one bitstream via UART-loaded V,
plus rejection of incomplete / damaged / malformed transfers. Full top (flappy_top_ld) in iverilog.
The UART line is decoded on the host side from recorded edges (as a real USB-UART would)."""
import subprocess, sys, functools
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, TableModel

DIV = 234
BIT = DIV * 37037  # one UART bit in ps (234 clocks x 37.037 ns)

def load(path):
    return [int(l, 16) for l in Path(path).read_text().split()]

VFL, VGF = load("artifacts/flappy20/V.mem"), load("artifacts/flappy_gf/V.mem")

def chk(V):
    return functools.reduce(lambda a, b: a ^ b, V), sum(V)

def model(V):
    tm = TableModel(); tm.V = list(V)
    tm.W[0] = (156, tm.W[0][1], tm.W[0][2], tm.W[0][3])   # Flappy 20 Hz world
    return tm

SRC = ("hardware/flappy/flappy_core.v hardware/flappy/flappy_video_top.v hardware/flappy/flappy_vloader.v "
       "hardware/flappy/flappy_uart_io.v hardware/flappy/flappy_top_ld.v hardware/substrate/uart_rx.v "
       "game_slice/uart_tx.v hardware/tangnano9k/video_e2/tmds_enc.v hardware/flappy/sim/gowin_prims_sim.v "
       "hardware/flappy/sim/tb_flappy_ld.v")

def decode_uart(edges):
    """edges: [(t_ps, level)] -> [(t_end_ps, byte, stop_ok)] using mid-bit sampling."""
    out = []; i = 0
    while i < len(edges):
        t0, lv = edges[i]
        if lv != 0: i += 1; continue
        def level_at(ts):
            lvl = 1
            for (te, l) in edges[i:]:
                if te > ts: break
                lvl = l
            return lvl
        b = 0
        for k in range(8):
            b |= level_at(t0 + int((1.5 + k) * BIT)) << k
        out.append((t0 + 10 * BIT, b, level_at(t0 + int(9.5 * BIT))))
        while i < len(edges) and edges[i][0] < t0 + 9.5 * BIT: i += 1   # skip edges inside this byte
    return out

def run(tick, timeout, exe):
    subprocess.run(["bash", "-c", f"iverilog -g2012 -DTICK={tick} -DTIMEOUT={timeout} -o {exe} {SRC}"], check=True)
    out = subprocess.run([exe], capture_output=True, text=True).stdout
    ticks, applies, edges, sends, t_end = [], [], [], [], None
    for l in out.splitlines():
        p = l.split()
        if p[0] == "END": t_end = float(p[1])
        if p[0] == "TICK": ticks.append(dict(t=float(p[1]), bank=int(p[2]), tcnt=int(p[3]), q=int(p[4]), y=int(p[5]), v=int(p[6]), score=int(p[7]), dead=int(p[8]), held=int(p[9])))
        elif p[0] == "APPLY": applies.append((float(p[1]), int(p[2])))
        elif p[0] == "TXE": edges.append((float(p[1]), int(p[2])))
        elif p[0] == "SEND": sends.append(float(p[1]))
        elif p[0] == "SIMTIMEOUT": print("SIM TIMEOUT"); return None
    tx = decode_uart(edges)
    if t_end is not None: tx = [x for x in tx if x[0] <= t_end]   # drop a byte cut by $finish
    badstop = sum(1 for x in tx if not x[2])
    # frame-sync parse: A5 -> 10-byte tick frame; 5A A5 -> 7-byte reply
    replies, frames, strays, i = [], 0, 0, 0
    while i < len(tx):
        b = tx[i][1]
        if b == 0xA5: frames += 1; i += 10
        elif b == 0x5A and i + 1 < len(tx) and tx[i+1][1] == 0xA5:
            replies.append((tx[i][0], [x[1] for x in tx[i+2:i+7]])); i += 7
        else: strays += 1; i += 1
    return dict(ticks=ticks, applies=applies, replies=replies, frames=frames, strays=strays, badstop=badstop, sends=sends, ntx=len(tx), tx=tx)

def tool_parser_check(tx, label):
    """Feed the simulated TX byte stream to the real CLI tool's frame parser."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("vload", "tools/flappy_vload.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    s = m.Stream(0); s.buf = bytearray(x[1] for x in tx); s.parse()
    ok = len(s.replies) == 8 and s.strays == 0 and len(s.frames) >= 30
    print(f"[{label}] CLI parser on simulated stream: replies {len(s.replies)}/8, tick frames {len(s.frames)}, strays {s.strays}")
    return ok

def expected_reply(status, bank, V):
    x, s = chk(V); return [status, bank, x, s & 0xFF, (s >> 8) & 0xFF]

def verify(res, label):
    ok = True
    exp = [expected_reply(0, 0, VFL), expected_reply(0, 1, VGF), expected_reply(0, 1, VGF),
           expected_reply(4, 1, VGF), expected_reply(1, 1, VGF), expected_reply(2, 1, VGF),
           expected_reply(3, 1, VGF), expected_reply(0, 0, VFL)]
    got = [r[1] for r in res["replies"]]
    if got != exp:
        ok = False; print(f"[{label}] replies mismatch:\n  got {got}\n  exp {exp}")
    if len(res["applies"]) != 2 or res["strays"] != 0 or res["badstop"] != 0:
        ok = False; print(f"[{label}] applies={res['applies']} strays={res['strays']} badstop={res['badstop']}")
    # tick trace vs model. A tick's bank field tells which table produced it; the first
    # tick after a bank switch must be step(INIT) of the new table (activation reset).
    tm = model(VFL); s = dict(INIT); seg_bank = 0; n = len(res["ticks"]); checked = 0; switches = []
    for k, tk in enumerate(res["ticks"]):
        if tk["bank"] != seg_bank:
            seg_bank = tk["bank"]; tm = model(VGF if seg_bank else VFL); s = dict(INIT); switches.append(k)
        s = tm.step(s, 0)
        if {kk: s[kk] for kk in ("q", "y", "v", "score", "dead", "held")} != {kk: tk[kk] for kk in ("q", "y", "v", "score", "dead", "held")}:
            ok = False; print(f"[{label}] tick {k} t={tk['t']} bank={tk['bank']}: {tk} != model {s}"); break
        checked += 1
    if len(switches) != 2 or seg_bank != 0: ok = False; print(f"[{label}] bank switches at ticks {switches} (expected 2, ending at bank 0)")
    print(f"[{label}] ticks == model: {checked}/{n} (segments: Flappy -> GF -> Flappy); TX bytes {res['ntx']} (stop bits all ok: {res['badstop']==0}); "
          f"tick frames {res['frames']}, replies {len(res['replies'])}/8, applies {len(res['applies'])}/2, strays {res['strays']}")
    if not tool_parser_check(res["tx"], label): ok = False
    for (ta, b), k in zip(res["applies"], switches):
        tk = res["ticks"][k]
        print(f"[{label}] apply pulse @{ta/1e6:.3f} ms (bank {b} -> {1-b}); first tick of the new segment {(tk['t']-ta)/1e3:.1f} us later, state == step(INIT) under the new table (game tick {(2000 if '2000' in label else 40)*37037/1e3:.1f} us)")
    return ok

ok1 = verify(run(2000, 100000, "/tmp/tb_ld_a"), "TICK=2000")
ok2 = verify(run(40, 100000, "/tmp/tb_ld_b"), "TICK=40")
print("PASS: EXP-0045 loader (Flappy -> GF -> Flappy on one bitstream; truncated/damaged/bad-checksum/bad-header rejected)" if ok1 and ok2 else "FAIL: EXP-0045 loader")
sys.exit(0 if ok1 and ok2 else 1)
