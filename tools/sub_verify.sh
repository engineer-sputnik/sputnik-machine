#!/usr/bin/env bash
# Acceptance for direction 2: for every configuration in the direct set and for
# the stored (flashed) configuration, the HDL substrate must reproduce the
# reference model's LED sequence exactly.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python3 - <<'PY'
import subprocess, sys
from pathlib import Path
sys.path.insert(0, '.')
from substrate.sub_model import Config, run, rule_from_fn, period, distinct
from substrate.sub_config import write_config, seeded_init, rule_linear_affine

SPREAD = (0, 11, 21, 32, 42, 53)
GENS = 64
cases = {
    "steady": Config(rule_from_fn(lambda l, s, r: s), tuple([1] * 64), 4_000_000, SPREAD),
    "blink": Config(rule_from_fn(lambda l, s, r: s ^ 1), tuple([0] * 64), 4_000_000, SPREAD),
    "traveller": Config(rule_from_fn(lambda l, s, r: r), seeded_init(0, 1), 4_000_000, (0, 1, 2, 3, 4, 5)),
    "counter": Config(rule_from_fn(lambda l, s, r: (s + 1) & 0xF), tuple([(i) & 0xF for i in range(64)]), 4_000_000, SPREAD),
}
def hdl():
    out = subprocess.run(["bash", "-c",
        "iverilog -g2005 -Ihardware/substrate -o /tmp/tb_sub_acc "
        "hardware/substrate/sub_core.v hardware/substrate/sim/tb_sub.v && /tmp/tb_sub_acc 2>/dev/null"],
        capture_output=True, text=True)
    line = [l for l in out.stdout.splitlines() if l.startswith("LEDS")][0]
    return [int(v) for v in line.split()[1:]]

fail = 0
for name, cfg in cases.items():
    write_config(cfg, name, sim_speed=2)
    model = run(cfg, GENS)[1:]
    got = hdl()
    ok = model == got
    print(f"{'PASS' if ok else 'FAIL'} {name:10s} model==hdl {ok} "
          f"period={period(run(cfg, GENS))} distinct={distinct(run(cfg, GENS))}")
    fail += 0 if ok else 1

# the stored (physically flashed) configuration must also match
subprocess.run(["python3", "tools/sub_flash_config.py",
                "substrate/configs/search_xor_7b5d.json"], check=True)
import json
rec = json.loads(Path("artifacts/substrate/config.json").read_text())
rule = tuple(int(l, 16) for l in Path("artifacts/substrate/rules.mem").read_text().split())
cfg = Config(rule, tuple(rec["init"]), rec["speed"], tuple(rec["readout"]))
seq = run(cfg, GENS)
ok = seq[1:] == hdl()
print(f"{'PASS' if ok else 'FAIL'} {'flashed':10s} model==hdl {ok} "
      f"period={period(run(cfg, 256), limit=300)} distinct={distinct(run(cfg, 256))}")
fail += 0 if ok else 1
print("substrate: ALL PASS" if fail == 0 else f"substrate: {fail} FAILURES")
raise SystemExit(0 if fail == 0 else 1)
PY
