#!/usr/bin/env python3
"""Host-side comparator: read FPGA replay packets from the BL702 UART bridge
and compare every frame against the independent oracle expectation.

Usage: python3 tools/replay_check.py [--port /dev/ttyUSB1] [--timeout 15]
Exit 0 = all frames match; exit 1 = first divergence reported with fields.
No external dependencies (termios from stdlib).
"""
import argparse
import json
import os
import select
import sys
import termios
import time
from pathlib import Path


def open_raw(port):
    fd = os.open(port, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    a = termios.tcgetattr(fd)
    # cflag: 115200 8N1, local, receiver on
    a[2] = termios.CS8 | termios.CLOCAL | termios.CREAD | termios.B115200
    a[0] = 0                      # iflag: no processing
    a[1] = 0                      # oflag
    a[3] = 0                      # lflag: raw
    a[6][termios.VMIN] = 0
    a[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIFLUSH)
    return fd


def s20(v):
    return v - (1 << 20) if v & (1 << 19) else v


def s16(v):
    return v - (1 << 16) if v & (1 << 15) else v


def parse(pkt):
    return {
        "seg": pkt[1] & 3,
        "frame": pkt[2] | (pkt[3] << 8),
        "x": s20(pkt[4] | (pkt[5] << 8) | ((pkt[6] & 0xF) << 16)),
        "y": s20(pkt[7] | (pkt[8] << 8) | ((pkt[9] & 0xF) << 16)),
        "vx": s16(pkt[10] | (pkt[11] << 8)),
        "vy": s16(pkt[12] | (pkt[13] << 8)),
        "ground": pkt[14] & 1,
        "dead": (pkt[14] >> 1) & 1,
        "cam": pkt[15] | (pkt[16] << 8),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument("--timeout", type=float, default=15.0)
    args = ap.parse_args()
    expected = [json.loads(l) for l in
                Path("artifacts/game_slice/replay_expected.jsonl")
                .read_text().splitlines()]
    ports = [args.port] if args.port else ["/dev/ttyUSB1", "/dev/ttyUSB0"]
    fd = None
    for p in ports:
        try:
            fd = open_raw(p)
            print(f"listening on {p}")
            break
        except OSError as e:
            print(f"{p}: {e}")
    if fd is None:
        print("FAIL: no serial port")
        return 1

    buf = bytearray()
    got = 0
    t0 = time.time()
    while got < len(expected):
        if time.time() - t0 > args.timeout:
            print(f"FAIL: timeout after {got}/{len(expected)} packets")
            return 1
        r, _, _ = select.select([fd], [], [], 0.2)
        if not r:
            continue
        try:
            chunk = os.read(fd, 4096)
        except BlockingIOError:
            continue
        buf.extend(chunk)
        while len(buf) >= 17:
            if buf[0] != 0xA5:
                del buf[0]
                continue
            pkt = bytes(buf[:17])
            del buf[:17]
            m = parse(pkt)
            e = expected[got]
            diffs = {k: (m.get(k), e[k]) for k in
                     ("seg", "frame", "x", "y", "vx", "vy", "ground", "cam")
                     if m.get(k) != e[k]}
            if diffs:
                print(f"FAIL: first divergence at packet {got} "
                      f"(seg={e['seg']} {e['name']} frame={e['frame']}):")
                for k, (a, b) in diffs.items():
                    print(f"  {k}: fpga={a} oracle={b}")
                return 1
            got += 1
    print(f"PASS: {got} FPGA frames match oracle "
          f"(segments baseline/idlejump/leftwall)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
