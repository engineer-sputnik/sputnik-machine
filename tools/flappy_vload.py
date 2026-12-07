#!/usr/bin/env python3
"""EXP-0045: transfer a V.mem (64 x 5-bit values) into the running machine over UART,
get the activation confirmation, or query the active configuration's checksum.

Transport only: the tool does not generate, interpret or decide anything about the
table content. Frame: A5 56 40 + 64 bytes + CHK(sum mod 256); reply: 5A A5 STATUS BANK XOR SUM_LO SUM_HI.
Damage options exist solely to verify rejection (--truncate N, --corrupt IDX, --badsum, --badlen)."""
import argparse, os, sys, time, select, termios, functools
from pathlib import Path

MAGIC, CMD_V = 0xA5, 0x56
STATUS = {0: "OK", 1: "byte>31", 2: "bad checksum", 3: "bad header", 4: "timeout"}


def parse_vmem(path):
    vals = [int(tok, 16) for tok in Path(path).read_text().split()]
    if len(vals) != 64 or any(v > 31 for v in vals):
        sys.exit(f"{path}: expected 64 values in 0..31, got {len(vals)} values")
    return vals


def open_port(port):
    settle_link(port)
    fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
    a[0] = a[1] = a[3] = 0
    a[4] = a[5] = termios.B115200          # ispeed/ospeed explicitly (ftdi bridge after re-enumeration)
    a[6][termios.VMIN] = 0
    a[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIOFLUSH)
    time.sleep(0.3)                         # the bridge re-enumerates after every JTAG session: let it settle
    termios.tcflush(fd, termios.TCIFLUSH)
    return fd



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

class Stream:
    """Frame-synchronous reader of the machine's TX: 10-byte state frames (A5 ..),
    7-byte replies (5A A5 ..). Anything else is a stray (resynchronised byte by byte)."""
    def __init__(self, fd):
        self.fd = fd; self.buf = bytearray(); self.frames = []; self.replies = []; self.strays = 0

    def pump(self, seconds):
        t_end = time.time() + seconds
        while time.time() < t_end:
            r, _, _ = select.select([self.fd], [], [], 0.002)
            if r:
                try: self.buf += os.read(self.fd, 4096)
                except BlockingIOError: pass
            self.parse()

    def parse(self):
        b = self.buf
        while b:
            if b[0] == MAGIC and len(b) >= 10:
                self.frames.append(dict(t=time.time(), tcnt=b[1] | (b[2] << 8), q=(b[3] & 1) << 8 | b[4],
                                        y=b[5], v=b[6] & 31, score=b[7] | (b[8] << 8), dead=b[9] >> 1, held=b[9] & 1))
                del b[:10]
            elif b[0] == 0x5A and len(b) >= 7 and b[1] == MAGIC and b[2] <= 4 and b[3] <= 1 and b[4] <= 31 and (b[5] | b[6] << 8) <= 1984:
                self.replies.append(dict(t=time.time(), status=b[2], bank=b[3], xor=b[4], sum=b[5] | (b[6] << 8)))
                del b[:7]
            elif (b[0] == 0x5A and len(b) < 7) or (b[0] == MAGIC and len(b) < 10):
                break
            else:
                self.strays += 1; del b[:1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("vmem", nargs="?", help="V.mem: 64 hex values 0..31")
    ap.add_argument("-p", "--port", default="/dev/ttyUSB1")
    ap.add_argument("--query", action="store_true", help="only read the active configuration checksum")
    ap.add_argument("--truncate", type=int, metavar="N", help="send only the first N bytes of the frame (rejection test)")
    ap.add_argument("--corrupt", type=int, metavar="IDX", help="set bit 5 of data byte IDX -> >31 (rejection test)")
    ap.add_argument("--badsum", action="store_true", help="flip a bit in the checksum (rejection test)")
    ap.add_argument("--badlen", action="store_true", help="LEN=0x20 instead of 0x40 (rejection test)")
    ap.add_argument("--timeout", type=float, default=6.0, help="seconds to wait for the reply")
    ap.add_argument("--observe", type=float, default=1.5, help="seconds of state frames to report after the reply")
    ap.add_argument("--settle", type=float, default=0.8, help="seconds to wait before sending (stream sync)")
    ap.add_argument("--dump", action="store_true", help="print every state frame received (t, tcnt, q, y, v, score, dead, held)")
    a = ap.parse_args()
    if not a.query and not a.vmem:
        sys.exit("give V.mem or --query")
    vals = parse_vmem(a.vmem) if a.vmem else None
    fd = open_port(a.port); s = Stream(fd)
    s.pump(a.settle)                      # synchronise on frame boundaries
    s.frames.clear(); s.replies.clear()
    frame = bytes([MAGIC, CMD_V, 0x00]) if a.query else bytes([MAGIC, CMD_V, 0x20 if a.badlen else 0x40] +
                                                              [v | (0x20 if i == a.corrupt else 0) for i, v in enumerate(vals)] +
                                                              [((sum(vals) ^ (1 if a.badsum else 0)) & 0xFF)])
    if a.truncate is not None: frame = frame[:a.truncate]
    t0 = time.time(); os.write(fd, frame); t1 = time.time()
    while not s.replies and time.time() < t1 + a.timeout: s.pump(0.005)
    t2 = time.time()
    if s.replies:
        r = s.replies[0]
        print(f"reply: status={r['status']} ({STATUS[r['status']]}) bank={r['bank']} xor={r['xor']} sum={r['sum']}  "
              f"tx={1000*(t1-t0):.1f} ms ({len(frame)} B), reply after last byte {1000*(t2-t1):.1f} ms")
    else:
        print(f"NO REPLY within {a.timeout} s (tx={1000*(t1-t0):.1f} ms, {len(frame)} B)")
    if vals:
        x, sm = functools.reduce(lambda p, q: p ^ q, vals), sum(vals)
        exp = f"expected xor={x} sum={sm}"
        print(exp if (s.replies and (s.replies[0]['xor'], s.replies[0]['sum']) == (x, sm)) else exp + "  <-- MISMATCH with active")
    n0 = len(s.frames); s.pump(a.observe)
    fr = s.frames[n0:]
    if a.dump:
        for f in s.frames:
            print(f"frame t={f['t']-t0:+.3f}s tcnt={f['tcnt']} q={f['q']} y={f['y']} v={f['v']} score={f['score']} dead={f['dead']} held={f['held']}")
    if fr:
        vs = sorted({f['v'] for f in fr}); dead = sum(1 for f in fr if f['dead'])
        print(f"state frames after reply: {len(fr)} in {a.observe} s; v values seen {vs}; dead frames {dead}; "
              f"first: q={fr[0]['q']} y={fr[0]['y']} v={fr[0]['v']} score={fr[0]['score']} dead={fr[0]['dead']}")
    if s.strays: print(f"stray bytes (resync): {s.strays}")
    os.close(fd)
    if vals and a.truncate is None and a.corrupt is None and not a.badsum and not a.badlen:
        sys.exit(0 if (s.replies and s.replies[0]['status'] == 0 and (s.replies[0]['xor'], s.replies[0]['sum']) == (x, sm)) else 1)
    sys.exit(0 if s.replies else 1)


if __name__ == "__main__":
    main()
