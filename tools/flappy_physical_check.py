#!/usr/bin/env python3
"""Physical readback: no button pressed -> deterministic fall/collision/freeze.
Compare UART frames to the independent contract model (b=0)."""
import os, select, sys, termios, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.flappy.model import INIT, step_independent
PORT = "/dev/ttyUSB1"; _buf = bytearray()


def open_port():
    fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
    a[0] = a[1] = a[3] = 0; a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, a); termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


def read_frame(fd, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try: _buf.extend(os.read(fd, 512))
            except BlockingIOError: pass
        while len(_buf) >= 10:
            if _buf[0] != 0xA5: del _buf[0]; continue
            pkt = bytes(_buf[:10]); del _buf[:10]
            tcnt = pkt[1] | (pkt[2] << 8)
            q = ((pkt[3] & 1) << 8) | pkt[4]
            sc = pkt[7] | (pkt[8] << 8)
            return tcnt, dict(q=q, y=pkt[5], v=pkt[6] & 31, score=sc, dead=pkt[9] >> 1, held=pkt[9] & 1)
    raise TimeoutError("no frame")


def main():
    s = dict(INIT); exp = [dict(s)]
    for _ in range(300):
        s = step_independent(s, 0); exp.append(dict(s))
    fd = open_port(); time.sleep(0.3)
    ok = 0; seen = 0; dead_at = None; frozen_ok = True; last = None
    t0 = time.time()
    while time.time() - t0 < 8 and seen < 250:
        try: n, got = read_frame(fd)
        except TimeoutError: break
        if n >= len(exp): continue
        e = exp[n]
        match = all(got[k] == e[k] for k in ("q", "y", "v", "score", "dead", "held"))
        ok += match; seen += 1
        if not match and seen <= 3:
            print("MISMATCH tick", n, "got", got, "exp", {k: e[k] for k in got})
        if got["dead"] and dead_at is None: dead_at = n
        if dead_at is not None and n > dead_at:
            frozen_ok &= got["y"] == exp[dead_at]["y"] and got["q"] == exp[dead_at]["q"]
    os.close(fd)
    print(f"physical frames checked {seen}, match {ok}/{seen}; dead at tick {dead_at}; frozen after dead {frozen_ok}")
    good = seen > 50 and ok == seen and dead_at is not None and frozen_ok
    print("PASS: physical fall/collision/freeze == contract (b=0)" if good else "FAIL")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
