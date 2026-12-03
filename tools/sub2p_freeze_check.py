#!/usr/bin/env python3
"""Physical S2-path check: freeze at t_stop, read all 64 five-bit states,
verify the left structure is exactly a shortest path (or absent)."""
import json
import os
import select
import subprocess
import sys
import termios
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub2p_model import N, PATH, SRC_PATH, mark, parent, bfs

OUT = Path("artifacts/substrate")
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


def read_frame(fd, timeout=15.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                _buf.extend(os.read(fd, 512))
            except BlockingIOError:
                pass
        while len(_buf) >= 67:
            if _buf[0] != 0xA5:
                del _buf[0]
                continue
            pkt = bytes(_buf[:67])
            del _buf[:67]
            gen = pkt[1] | (pkt[2] << 8)
            return gen, [b & 31 for b in pkt[3:]]
    raise TimeoutError("no frame")


def verify(cells, a, b, obstacles):
    dist = bfs(obstacles, a)
    pc = {i for i, v in enumerate(cells) if mark(v) in (PATH, SRC_PATH)}
    if b not in dist:
        return (not pc), ["false structure"] if pc else []
    if not pc or a not in pc or b not in pc:
        return False, ["endpoints missing"]
    cur, chain, steps = b, {b}, 0
    reasons = []
    while cur != a:
        d = parent(cells[cur])
        r, c = divmod(cur, N)
        cur = [(r - 1) * N + c if r > 0 else -1,
               (r + 1) * N + c if r < N - 1 else -1,
               r * N + c - 1 if c > 0 else -1,
               r * N + c + 1 if c < N - 1 else -1][d]
        if cur not in pc:
            reasons.append("parent outside structure")
            break
        chain.add(cur)
        steps += 1
        if steps > 64:
            reasons.append("loop")
            break
    if steps != dist[b]:
        reasons.append(f"length {steps} != {dist[b]}")
    if pc != chain:
        reasons.append("extra cells")
    return (not reasons), reasons


def main():
    cases = [("wall_gap", json.loads((OUT / "case_wall.json").read_text())),
             ("no_path", {"a": 0, "b": 63,
                          "obstacles": [r * N + 4 for r in range(N)]})]
    allok = True
    for name, case in cases:
        (OUT / "case2p.json").write_text(json.dumps(case))
        subprocess.run(["python3", "tools/sub2p_prepare.py",
                        str(OUT / "case2p.json")], check=True,
                       capture_output=True)
        r = subprocess.run(["bash", "-c",
                            "bash tools/sub2p_uart_build.sh >/tmp/p2b.log 2>&1 && "
                            "openFPGALoader -b tangnano9k artifacts/substrate/uart2p.fs "
                            ">/tmp/p2f.log 2>&1"], capture_output=True)
        if r.returncode != 0:
            print(f"{name}: build/flash failed")
            allok = False
            continue
        time.sleep(2.5)
        fd = open_port()
        gen, cells = read_frame(fd)
        t0 = time.time()
        while gen < 140 and time.time() - t0 < 20:
            gen, cells = read_frame(fd)
        os.close(fd)
        # stability: a second, later freeze must leave the identical state
        (OUT / "stop.mem").write_text(f"{145:04x}\n")
        r2 = subprocess.run(["bash", "-c",
                             "bash tools/sub2p_uart_build.sh >/tmp/p2b2.log 2>&1 && "
                             "openFPGALoader -b tangnano9k artifacts/substrate/uart2p.fs "
                             ">/tmp/p2f2.log 2>&1"], capture_output=True)
        cells2 = None
        if r2.returncode == 0:
            time.sleep(2.5)
            fd2 = open_port()
            g2, cells2 = read_frame(fd2)
            t1 = time.time()
            while g2 < 145 and time.time() - t1 < 20:
                g2, cells2 = read_frame(fd2)
            os.close(fd2)
        ok, reasons = verify(cells, case["a"], case["b"], set(case["obstacles"]))
        stable = (cells2 == cells)
        allok &= ok and stable and gen == 140
        print(f"{name:9s} gen={gen} structure_ok={ok} stable={stable} "
              f"{'' if ok else reasons} -> {'PASS' if ok and stable else 'FAIL'}")
    print("PASS: physical stable shortest-path structure" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
