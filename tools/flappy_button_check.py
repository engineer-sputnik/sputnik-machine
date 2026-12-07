#!/usr/bin/env python3
"""Physical button-path check: monitor UART frames while operator presses S1.
Detects held 0->1 (press reaches FPGA), flap (v->2 in play), restart (dead->play, q=0)."""
import os, select, sys, termios, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
PORT = "/dev/ttyUSB1"; _buf = bytearray()


def open_port():
    fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
    a[0] = a[1] = a[3] = 0; a[6][termios.VMIN] = 0; a[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, a); termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


def read_frame(fd, timeout=20.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try: _buf.extend(os.read(fd, 1024))
            except BlockingIOError: pass
        while len(_buf) >= 10:
            if _buf[0] != 0xA5: del _buf[0]; continue
            pkt = bytes(_buf[:10]); del _buf[:10]
            q = ((pkt[3] & 1) << 8) | pkt[4]
            return dict(tcnt=pkt[1] | (pkt[2] << 8), q=q, y=pkt[5], v=pkt[6] & 31,
                        score=pkt[7] | (pkt[8] << 8), dead=pkt[9] >> 1, held=pkt[9] & 1)
    raise TimeoutError


def main():
    fd = open_port()
    presses = 0; flaps = 0; restarts = 0; prev = None; seen = 0
    t0 = time.time()
    print("monitoring 25s -- press S1 several times (flap / restart)...")
    while time.time() - t0 < 25:
        try: f = read_frame(fd, timeout=20)
        except TimeoutError: break
        seen += 1
        if prev:
            if f["held"] == 1 and prev["held"] == 0: presses += 1
            if f["v"] == 2 and prev["v"] != 2 and not f["dead"]: flaps += 1
            if prev["dead"] == 1 and f["dead"] == 0 and f["q"] == 0: restarts += 1
        prev = f
    os.close(fd)
    print(f"frames {seen}; button presses detected (held 0->1): {presses}; flaps (v->2): {flaps}; restarts: {restarts}")
    ok = presses > 0
    print("PASS: button path reaches FPGA" if ok else "FAIL: no button press detected (operator did not press or path broken)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
