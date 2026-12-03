#!/usr/bin/env python3
"""S2 physical readback: 19-byte frames (A5 gen + 16 bytes, 4 cells/byte).
Verifies stepped states against the model and first-arrival times against an
independent BFS oracle."""
import os
import select
import sys
import termios
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2_model import (N, REACHED, step, bfs_distances, make_init)

PORT = "/dev/ttyUSB1"
_buf = bytearray()


def open_port():
    fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
    a[0] = a[1] = a[3] = 0
    a[6][termios.VMIN] = 0
    a[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


def send(fd, ch):
    os.write(fd, ch.encode())
    time.sleep(0.05)


def read_frame(fd, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                _buf.extend(os.read(fd, 256))
            except BlockingIOError:
                pass
        while len(_buf) >= 19:
            if _buf[0] != 0xA5:
                del _buf[0]
                continue
            pkt = bytes(_buf[:19])
            del _buf[:19]
            gen = pkt[1] | (pkt[2] << 8)
            cells = []
            for b in pkt[3:]:
                for s in range(4):
                    cells.append((b >> (2 * s)) & 3)
            return gen, cells
    raise TimeoutError("no frame")


def main():
    rules = [int(l, 16) for l in
             Path("artifacts/substrate/rules2.mem").read_text().split()]
    init = [int(l, 16) for l in
            Path("artifacts/substrate/init2.mem").read_text().split()]
    obstacles = {i for i, v in enumerate(init) if v == 2}
    source = init.index(REACHED)
    dist = bfs_distances(obstacles, source)
    fd = open_port()
    send(fd, "S")
    time.sleep(0.1)
    send(fd, "D")
    g0, cells = read_frame(fd)
    model = list(init)
    for _ in range(g0):
        model = step(rules, model)
    ok = cells == model
    print(f"stop at gen {g0}: match={ok}")
    arrival = {i: g0 for i, v in enumerate(cells) if v == REACHED}
    allok = ok
    for k in range(1, 21):
        send(fd, "G")
        g, cells = read_frame(fd)
        model = step(rules, model)
        good = (g == g0 + k) and cells == model
        allok &= good
        for i, v in enumerate(cells):
            if v == REACHED and i not in arrival:
                arrival[i] = g
        if not good:
            print(f"FAIL step {k}: gen {g}")
            break
    print(f"32-step style check over 20 steps: {allok}")
    arr_ok = all(arrival.get(i) == g0 + d for i, d in dist.items())
    iso_ok = all(i not in arrival for i in range(64)
                 if i not in dist and i not in obstacles)
    print(f"first-arrival == BFS distance: {arr_ok}; isolated untouched: {iso_ok}")
    print("PASS: S2 physical behaviour matches geometry"
          if (allok and arr_ok and iso_ok) else "FAIL")
    return 0 if (allok and arr_ok and iso_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
