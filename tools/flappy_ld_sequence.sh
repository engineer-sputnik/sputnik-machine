#!/usr/bin/env bash
# EXP-0045 physical sequence on ONE bitstream (no rebuild between configurations):
#   Flappy (power-up) -> Gravity Flip -> Gravity Flip Inertia -> rejection tests -> Flappy -> GFI (left for the operator)
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
LOG="artifacts/flappy_ld/physical_$(date +%Y%m%d_%H%M%S).log"
run() { echo "### flappy_vload $*   [$(date +%H:%M:%S)]"; python3 tools/flappy_vload.py "$@" 2>&1; echo "rc=$?"; sleep 0.5; }
{
echo "EXP-0045 physical sequence  $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "bitstream: artifacts/flappy_ld/flappy_ld.fs sha256 $(sha256sum artifacts/flappy_ld/flappy_ld.fs | cut -c1-64)"
echo "bitstream on board: flashed once before this log (openFPGALoader CRC Success); not rebuilt between configurations"
python3 - <<'PY'
import functools
from pathlib import Path
for f in ("artifacts/flappy20/V.mem", "artifacts/flappy_gf/V.mem", "artifacts/flappy_gfi/V.mem"):
    v = [int(x, 16) for x in Path(f).read_text().split()]
    print(f"config {f}: sha256 {__import__('hashlib').sha256(Path(f).read_bytes()).hexdigest()[:16]} xor={functools.reduce(lambda a,b:a^b, v)} sum={sum(v)}")
PY
run --query --observe 1.0
run artifacts/flappy_gf/V.mem --observe 1.5
run --query --observe 0.5
run artifacts/flappy_gfi/V.mem --observe 1.5
run --query --observe 0.5
run artifacts/flappy20/V.mem --truncate 40 --observe 0.5
run artifacts/flappy20/V.mem --corrupt 10 --observe 0.5
run artifacts/flappy20/V.mem --badsum --observe 0.5
run artifacts/flappy20/V.mem --badlen --observe 0.5
run --query --observe 0.5
run artifacts/flappy20/V.mem --observe 1.5
run --query --observe 0.5
run artifacts/flappy_gfi/V.mem --observe 1.5
run --query --observe 0.5
echo "END $(date +%H:%M:%S)"
} 2>&1 | tee "$LOG"
echo "log: $LOG"
