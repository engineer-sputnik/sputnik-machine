"""Reference semantics of the S1 substrate. The HDL must agree with this.

Nothing here knows about "light effects": it is a state transition system.
Behaviour is whatever the configuration produces.
"""
from dataclasses import dataclass
from typing import List, Tuple

N = 64
MASK = 0xF


@dataclass(frozen=True)
class Config:
    """A configuration: all of the behaviour lives in these numbers."""
    rule: Tuple[int, ...]      # 4096 entries, 0..15
    init: Tuple[int, ...]      # 64 entries, 0..15
    speed: int                 # clocks per generation (27 MHz / speed)
    readout: Tuple[int, ...]   # 5 cell indices shown on the LEDs
    stop_after: int = 0        # freeze after N generations (0 = continuous)

    def leds(self, cell: List[int]) -> int:
        v = 0
        for k, c in enumerate(self.readout):
            v |= (cell[c] & 1) << k
        return v


def rule_from_fn(fn) -> Tuple[int, ...]:
    """Build a rule table from f(left, self, right) -> 0..15."""
    out = []
    for a in range(4096):
        left, self_, right = (a >> 8) & 0xF, (a >> 4) & 0xF, a & 0xF
        out.append(fn(left, self_, right) & MASK)
    return tuple(out)


def step(cfg: Config, cell: List[int]) -> List[int]:
    n = len(cell)
    return [cfg.rule[(cell[(i - 1) % n] << 8) | (cell[i] << 4) | cell[(i + 1) % n]]
            for i in range(n)]


def run(cfg: Config, generations: int, cell: List[int] | None = None
        ) -> List[Tuple[int, ...]]:
    """LED sequence: the observable behaviour of the configuration."""
    c = list(cfg.init) if cell is None else list(cell)
    out = [tuple(c)]
    seq = [cfg.leds(c)]
    for _ in range(generations):
        c = step(cfg, c)
        seq.append(cfg.leds(c))
    return seq


def period(seq: List[int], limit: int = 512) -> int:
    """Smallest p>0 with seq[i] == seq[i+p] for all i in range."""
    for p in range(1, min(limit, len(seq))):
        if all(seq[i] == seq[i + p] for i in range(len(seq) - p)):
            return p
    return 0


def distinct(seq: List[int]) -> int:
    return len(set(seq))
