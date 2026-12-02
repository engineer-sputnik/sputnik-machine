"""Turn a configuration into the four data files the substrate reads.

This is the whole "programming" interface of the new direction: behaviour is
authored as numbers, never as HDL.
"""
from pathlib import Path
from typing import Iterable

from .sub_model import Config, N, MASK, rule_from_fn

OUT = Path("artifacts/substrate")


def write_config(cfg: Config, name: str = "", sim_speed: int | None = None) -> Path:
    """Write rules/init/speed/readout .mem files. Returns the output directory."""
    OUT.mkdir(parents=True, exist_ok=True)
    assert len(cfg.rule) == 4096, f"rule must have 4096 entries, got {len(cfg.rule)}"
    assert len(cfg.init) == N, f"init must have {N} cells"
    assert len(cfg.readout) == 6, "readout must select exactly 6 cells"
    (OUT / "rules.mem").write_text("\n".join(f"{v & MASK:x}" for v in cfg.rule) + "\n")
    (OUT / "init.mem").write_text("\n".join(f"{v & MASK:x}" for v in cfg.init) + "\n")
    (OUT / "speed.mem").write_text(f"{max(1, min(cfg.speed, (1 << 24) - 1)):06x}\n")
    if sim_speed is not None:
        (OUT / "speed_sim.mem").write_text(f"{sim_speed:06x}\n")
    (OUT / "readout.mem").write_text("\n".join(f"{c:02x}" for c in cfg.readout) + "\n")
    if name:
        (OUT / "config_name.txt").write_text(name + "\n")
    return OUT


# ---------------------------------------------------------------- genotypes
def rule_linear_affine(a: int, b: int, c: int, d: int):
    """Compact genotype: next = (a*left + b*self + c*right + d) mod 16."""
    def f(l, s, r):
        return (a * l + b * s + c * r + d) & MASK
    return rule_from_fn(f)


def rule_from_expr(expr: str):
    """Rule from a tiny arithmetic expression over left/self/right (mod 16)."""
    def f(l, s, r):
        return eval(expr, {"__builtins__": {}}, {"l": l, "s": s, "r": r}) & MASK
    return rule_from_fn(f)


def seeded_init(seed_cell: int = 0, value: int = 1, fill: int = 0) -> tuple:
    cells = [fill] * N
    cells[seed_cell % N] = value & MASK
    return tuple(cells)


def ramp_init(step: int = 1) -> tuple:
    return tuple((i * step) & MASK for i in range(N))
