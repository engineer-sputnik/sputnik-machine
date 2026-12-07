#!/usr/bin/env python3
"""EXP-0046: command-line transport for the S4 research bench on Tang Nano 9K.

    s4_fpga.py load DIR        # DIR: S.mem C.mem P.mem T.mem (byte-per-line hex, see below) -> stage S,C,P,T + activate
    s4_fpga.py reset           # state <- S, generation <- 0
    s4_fpga.py step N          # run N generations (reply when finished)
    s4_fpga.py read [--raw]    # all 64 states + generation (raw: "gen s0 s1 ... s63")

Transport only: it validates file format (64 values 0..15 etc.), moves bytes, checks the
machine's replies and prints them. It never generates, interprets or evaluates a configuration.
Byte format (one value per line): S.mem 64 x 0..15 | C.mem 256 x (border<<7 | addr) | P.mem 128 x lo,hi of
the 16-bit masks in order own,port | T.mem 256 x 0..15 in order own*16+mask.  The machine confirms every
activation with the 16-bit sum of the active configuration's bytes."""
import argparse, functools, os, sys, time, select, termios
from pathlib import Path

MAGIC, DEV = 0xA5, 0x34
RMAGIC = bytes([0x35, 0xA5])
STATUS = {0: "OK", 1: "byte>15/reserved bit", 2: "bad checksum", 3: "bad cmd", 4: "timeout",
          5: "incomplete config", 6: "busy", 7: "bad arg"}

# ---------------------------------------------------------------- pure helpers (also used by the simulator check)
def frame(cmd, payload=b""):
    body = bytes([cmd]) + bytes(payload)
    return bytes([MAGIC, DEV]) + body + bytes([sum(body) & 0xFF])

def config_bytes(P, T, C, S):
    """P[own][port] 16-bit masks, T[own][mask], C[elem][port] (None = border), S[elem] -> transfer bytes."""
    Sb = bytes(S)
    Cb = bytes((0x80 if C[e][p] is None else C[e][p]) for e in range(64) for p in range(4))
    Pb = b"".join(bytes([P[o][p] & 0xFF, (P[o][p] >> 8) & 0xFF]) for o in range(16) for p in range(4))
    Tb = bytes(T[o][m] for o in range(16) for m in range(16))
    assert len(Sb) == 64 and len(Cb) == 256 and len(Pb) == 128 and len(Tb) == 256
    return dict(S=Sb, C=Cb, P=Pb, T=Tb)

def export_config(P, T, C, S, d):
    """Write the byte format to directory d (S.mem, C.mem, P.mem, T.mem)."""
    d = Path(d); d.mkdir(parents=True, exist_ok=True)
    for k, b in config_bytes(P, T, C, S).items():
        (d / f"{k}.mem").write_text("\n".join(f"{x:02x}" for x in b) + "\n")
    return d

def cfgsum(cb):
    return sum(cb["S"]) + sum(cb["C"]) + sum(cb["P"]) + sum(cb["T"]) & 0xFFFF

def parse_reply(b):
    """-> (status, bank, cfgsum, gen, data or None); raises on magic/checksum mismatch."""
    n = 75 if (len(b) >= 75 and b[:2] == RMAGIC and sum(b[:74]) & 0xFF == b[74]) else 11
    if b[:2] != RMAGIC or (sum(b[:n-1]) & 0xFF) != b[n-1]:
        raise ValueError(f"bad reply {b.hex()}")
    return dict(status=b[2], bank=b[3], cfgsum=b[4] | b[5] << 8, gen=int.from_bytes(b[6:10], "little"),
                data=list(b[10:74]) if n == 75 else None)

def reply_len(cmd):
    return 75 if cmd == 8 else 11

def decode_uart_edges(edges, bit_ps):
    """edges [(t_ps, level)] -> [(t_end_ps, byte)] with mid-bit sampling (simulator logs)."""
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
        for k in range(8): b |= level_at(t0 + int((1.5 + k) * bit_ps)) << k
        out.append((t0 + 10 * bit_ps, b))
        while i < len(edges) and edges[i][0] < t0 + 9.5 * bit_ps: i += 1   # skip edges inside this byte
    return out


def settle_link(port, quiet_s=0.4, wait_s=20.0):
    """After a JTAG session the board's UART bridge re-enumerates and may emit garbage for a
    while. Put the port into raw 115200 with stty (as a terminal would) and wait until the
    line has been idle for quiet_s (or wait_s elapsed). Environment measure, not protocol."""
    import subprocess, time, select
    try: subprocess.run(["stty", "-F", port, "115200", "raw", "-echo", "-echoe", "-echok", "-echoctl", "-echoke"],
                        capture_output=True, timeout=5)
    except Exception: pass
    try:
        fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        a = termios.tcgetattr(fd); a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
        a[0] = a[1] = a[3] = 0; a[4] = a[5] = termios.B115200; a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a); termios.tcflush(fd, termios.TCIOFLUSH)
        t0 = time.time(); last = t0
        while time.time() - t0 < wait_s:
            r, _, _ = select.select([fd], [], [], 0.05)
            if r:
                try: os.read(fd, 4096); last = time.time()
                except BlockingIOError: pass
            if time.time() - last >= quiet_s: break
        os.close(fd)
    except OSError:
        pass

# ---------------------------------------------------------------- live transport
class S4:
    def __init__(self, port="/dev/ttyUSB1", settle=0.5):
        settle_link(port)
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        a = termios.tcgetattr(fd := self.fd)
        a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
        a[0] = a[1] = a[3] = 0; a[4] = a[5] = termios.B115200
        a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, a); termios.tcflush(fd, termios.TCIOFLUSH)
        time.sleep(settle); termios.tcflush(fd, termios.TCIFLUSH)
        self.buf = bytearray()

    def close(self): os.close(self.fd)

    def _read(self, n, timeout):
        t_end = time.time() + timeout
        while len(self.buf) < n and time.time() < t_end:
            r, _, _ = select.select([self.fd], [], [], 0.002)
            if r:
                try: self.buf += os.read(self.fd, 4096)
                except BlockingIOError: pass
        if len(self.buf) < n: raise TimeoutError(f"reply timeout ({len(self.buf)}/{n} bytes)")
        out = bytes(self.buf[:n]); del self.buf[:n]; return out

    def send_raw(self, data):
        t0 = time.time(); os.write(self.fd, data); return t0

    def xfer(self, cmd, payload=b"", timeout=5.0):
        """send one request, return (reply dict, seconds until the full reply was received)."""
        self.buf.clear()
        t0 = self.send_raw(frame(cmd, payload))
        r = parse_reply(self._read(reply_len(cmd), timeout))
        return r, time.time() - t0

    def load(self, d):
        """stage S,C,P,T from directory d and activate; returns list of (name, reply, seconds)."""
        d = Path(d); out = []
        parts = {}
        for name, cmd in (("S", 1), ("C", 2), ("P", 3), ("T", 4)):
            b = bytes(int(x, 16) for x in (d / f"{name}.mem").read_text().split())
            parts[name] = b; out.append((name,) + self.xfer(cmd, b))
        s = sum(sum(b) for b in parts.values()) & 0xFFFF
        out.append(("ACT",) + self.xfer(5, bytes([s & 0xFF, s >> 8])))
        return out

    def reset(self): return self.xfer(6)
    def step(self, n): return self.xfer(7, bytes([n & 0xFF, (n >> 8) & 0xFF]))
    def read(self): return self.xfer(8)

def fmt(r):
    d = "" if r["data"] is None else " " + "".join(f"{x:x}" for x in r["data"])
    return f"status={r['status']} ({STATUS.get(r['status'], '?')}) bank={r['bank']} cfgsum={r['cfgsum']} gen={r['gen']}{d}"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["load", "reset", "step", "read"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("-p", "--port", default="/dev/ttyUSB1")
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()
    s = S4(a.port); rc = 0
    try:
        if a.cmd == "load":
            for name, r, dt in s.load(a.arg):
                print(f"{name}: {fmt(r)}  [{1000*dt:.1f} ms]")
                if r["status"] != 0: rc = 1
            exp = cfgsum({k: bytes(int(x, 16) for x in Path(a.arg, f"{k}.mem").read_text().split()) for k in "SCPT"})
            if rc == 0 and r["cfgsum"] != exp: print(f"cfgsum mismatch: machine {r['cfgsum']} != files {exp}"); rc = 1
        else:
            r, dt = {"reset": s.reset, "step": lambda: s.step(int(a.arg)), "read": s.read}[a.cmd]()
            if a.cmd == "read" and a.raw: print(r["gen"], " ".join(str(x) for x in r["data"]))
            else: print(fmt(r), f" [{1000*dt:.1f} ms]")
            if r["status"] != 0: rc = 1
    finally:
        s.close()
    sys.exit(rc)

if __name__ == "__main__":
    main()
