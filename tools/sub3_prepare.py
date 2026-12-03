#!/usr/bin/env python3
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from substrate.sub3_model import make_init
OUT = Path("artifacts/substrate")
cfg = json.loads(Path(sys.argv[1]).read_text())
cells = make_init(cfg["a"], cfg["b"], set(cfg["obstacles"]))
(OUT/"init3.mem").write_text("\n".join(f"{v:x}" for v in cells)+"\n")
(OUT/"speed.mem").write_text(f"{cfg.get('speed',2700000):06x}\n")
(OUT/"stop.mem").write_text(f"{cfg.get('stop',140):04x}\n")
(OUT/"speed_sim.mem").write_text("000002\n")
(OUT/"case3.json").write_text(json.dumps(cfg))
print("prepared", cfg["a"], cfg["b"], len(cfg["obstacles"]))
