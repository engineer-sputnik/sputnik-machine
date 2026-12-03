#!/usr/bin/env python3
"""Physical S3 check: freeze, read 64 four-bit states, verify path structure."""
import json, os, select, subprocess, sys, termios, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import N, bfs, path_dir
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


def read_frame(fd, timeout=20.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                _buf.extend(os.read(fd, 512))
            except BlockingIOError:
                pass
        while len(_buf) >= 35:
            if _buf[0] != 0xA5:
                del _buf[0]
                continue
            pkt = bytes(_buf[:35])
            del _buf[:35]
            gen = pkt[1] | (pkt[2] << 8)
            cells = []
            for b in pkt[3:]:
                cells.append(b & 15)
                cells.append(b >> 4)
            return gen, cells
    raise TimeoutError("no frame")


def verify(cells, a, b, obstacles):
    dist = bfs(obstacles, a)
    pc = {i for i, v in enumerate(cells) if v >= 0xC or v == 3}
    if b not in dist:
        return (not pc), (["false structure"] if pc else [])
    if a not in pc or b not in pc:
        return False, ["endpoints missing"]
    cur, chain, steps = b, {b}, 0
    reasons = []
    while cur != a:
        d = path_dir(cells[cur])
        r, c = divmod(cur, N)
        cur = [(r-1)*N+c if r > 0 else -1, (r+1)*N+c if r < N-1 else -1,
               r*N+c-1 if c > 0 else -1, r*N+c+1 if c < N-1 else -1][d]
        if cur not in pc:
            reasons.append("parent outside")
            break
        chain.add(cur)
        steps += 1
        if steps > 64:
            reasons.append("loop")
            break
    if steps != dist[b]:
        reasons.append(f"len {steps} != {dist[b]}")
    if pc != chain:
        reasons.append("extra cells")
    return (not reasons), reasons


def freeze_and_read(stop):
    (OUT/"stop.mem").write_text(f"{stop:04x}\n")
    r = subprocess.run(["bash","-c",
        "bash tools/sub3_uart_build.sh >/tmp/s3b.log 2>&1 && "
        "openFPGALoader -b tangnano9k artifacts/substrate/uart3.fs >/tmp/s3f.log 2>&1"],
        capture_output=True)
    if r.returncode != 0:
        return None, None
    time.sleep(2.5)
    fd = open_port()
    gen, cells = read_frame(fd)
    t0 = time.time()
    while gen < stop and time.time()-t0 < 25:
        gen, cells = read_frame(fd)
    os.close(fd)
    return gen, cells


def main():
    cases = [("wall_gap", json.loads((OUT/"case3_wall.json").read_text())),
             ("no_path", {"a":0,"b":63,"obstacles":[r*N+4 for r in range(N)]})]
    allok = True
    for name, case in cases:
        (OUT/"case3.json").write_text(json.dumps(case))
        subprocess.run(["python3","tools/sub3_prepare.py",str(OUT/"case3.json")],
                       check=True, capture_output=True)
        g1, c1 = freeze_and_read(140)
        g2, c2 = freeze_and_read(145)
        if c1 is None or c2 is None:
            print(f"{name}: build/flash failed"); allok = False; continue
        ok, reasons = verify(c1, case["a"], case["b"], set(case["obstacles"]))
        stable = c1 == c2
        allok &= ok and stable and g1 == 140
        print(f"{name:9s} gen={g1} structure_ok={ok} stable={stable} "
              f"{'' if ok else reasons} -> {'PASS' if ok and stable else 'FAIL'}")
    print("PASS: physical S3 path structure" if allok else "FAIL")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
