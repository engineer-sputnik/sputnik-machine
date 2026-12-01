#!/usr/bin/env python3
"""Variant B of the ROM-invariance experiment: same program, RUN 768 -> 512."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from machine.wm_asm import Asm            # noqa: E402
from machine.wm_isa import ABI            # noqa: E402
from machine.programs import player_slice  # noqa: E402

Path("/tmp/rominv").mkdir(parents=True, exist_ok=True)
player_slice.RUN = 512               # the only difference: one data constant
m = Asm(abi=ABI)
player_slice.build(m)
Path("/tmp/rominv/rom_b.mem").write_text("\n".join(m.rom_hex()) + "\n")
print(f"variant B: {len(m.code)} words, RUN=512")
