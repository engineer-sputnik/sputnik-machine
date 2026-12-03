#!/usr/bin/env python3
"""Closed feedback loop: read the FPGA's actual 64-cell state over the BL702
UART bridge (/dev/ttyUSB1, 115200 8N1) and compare with the software model.

Commands to the board: S=stop, G=one generation, R=run, D=dump now.
Frame: A5 gen_lo gen_hi + 32 bytes (two cells per byte, low nibble first).

Usage:
  python3 tools/sub_readback.py verify <config.json> [steps]
  python3 tools/sub_readback.py dump
"""
import json
import os
import select
import sys
import termios
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub_model import Config, step                     # noqa: E402

PORT = "/dev/ttyUSB1"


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


_buf = bytearray()   # persists across calls: never drop partial frames


def read_frame(fd, timeout=3.0):
    buf = _buf
    t0 = time.time()
    while time.time() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                buf += os.read(fd, 256)
            except BlockingIOError:
                pass
        while len(buf) >= 35:
            if buf[0] != 0xA5:
                del buf[0]
                continue
            pkt = bytes(buf[:35])
            del buf[:35]
            gen = pkt[1] | (pkt[2] << 8)
            cells = []
            for b in pkt[3:]:
                cells.append(b & 0xF)
                cells.append(b >> 4)
            return gen, cells
    raise TimeoutError("no readback frame")


def model_cells(cfg, gens):
    cells = list(cfg.init)
    for _ in range(gens):
        cells = step(cfg, cells)
    return cells


def load_cfg(path):
    c = json.loads(Path(path).read_text())
    return Config(tuple(c["table"]), tuple(c["init"]), c["speed"],
                  tuple(c["readout"]), c.get("stop_after", 0))


def main():
    mode = sys.argv[1]
    fd = open_port()
    if mode == "dump":
        send(fd, "S")
        send(fd, "D")
        gen, cells = read_frame(fd)
        print(f"gen {gen}: " + " ".join(f"{v:x}" for v in cells))
        return 0
    if mode == "frozen":
        cfg = load_cfg(sys.argv[2])
        n = cfg.stop_after
        gen, cells = read_frame(fd, timeout=10)
        t0 = time.time()
        while gen < n and time.time() - t0 < 20:
            gen, cells = read_frame(fd, timeout=10)
        want = model_cells(cfg, n)
        ok = (gen == n) and cells == want
        print(f"frozen at gen {gen} (expected {n}): match={ok}")
        return 0 if ok else 1
    cfg = load_cfg(sys.argv[2])
    steps = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    send(fd, "S")
    time.sleep(0.1)
    send(fd, "D")
    gen, cells = read_frame(fd)
    want = model_cells(cfg, gen)
    ok = cells == want
    print(f"stop at gen {gen}: match={ok}")
    if not ok:
        diff = [(i, a, b) for i, (a, b) in enumerate(zip(cells, want)) if a != b]
        print("  first diffs:", diff[:6])
    allok = ok
    for k in range(1, steps + 1):
        send(fd, "G")
        gen2, cells2 = read_frame(fd)
        want2 = model_cells(cfg, gen + k)
        good = (gen2 == gen + k) and cells2 == want2
        allok &= good
        print(f"step {k}: gen {gen2} match={good}")
        if not good:
            diff = [(i, a, b) for i, (a, b) in enumerate(zip(cells2, want2))
                    if a != b]
            print("  first diffs:", diff[:6])
            break
    send(fd, "R")
    time.sleep(1.5)
    send(fd, "S")
    send(fd, "D")
    gen3, cells3 = read_frame(fd)
    want3 = model_cells(cfg, gen3)
    good = cells3 == want3
    allok &= good
    print(f"run 1.5s then stop at gen {gen3}: match={good}")
    print("PASS: physical state equals model" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
