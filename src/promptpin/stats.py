"""Paired statistics on per-case score changes, in plain Python.

The interval adds two made-up cases, one full gain and one full loss, before the usual formula.
For right-or-wrong scores this is the adjusted interval of Bonett and Price (2012). It keeps a
small test with no visible change from claiming certainty.
"""

import random
from dataclasses import dataclass
from math import ceil, sqrt
from statistics import NormalDist

CATCH = 0.8  # how often a drop of the "smallest drop caught" size would be noticed


def z(level: float) -> float:
    return NormalDist().inv_cdf(0.5 + level / 2)


@dataclass(frozen=True)
class Change:
    n: int
    mean: float     # average change per case, after minus before
    low: float
    high: float
    spread: float   # standard deviation of the change per case
    level: float

    @property
    def catches(self) -> float:
        """The smallest real drop this test would notice 80% of the time."""
        return min(1.0, reach(self.n, self.spread, self.level))

    def verdict(self, limit: float) -> str:
        if self.low > 0:
            return "better"
        if self.high < 0:
            return "worse"
        return "no big drop" if self.low > -limit else "cannot tell"

    def passes(self, limit: float) -> bool:
        """True only when a drop bigger than the limit is ruled out."""
        return self.low > -limit


def reach(n: int, spread: float, level: float = 0.95) -> float:
    return (z(level) + NormalDist().inv_cdf(CATCH)) * spread / sqrt(n)


def cases_needed(drop: float, spread: float, level: float = 0.95) -> int:
    return ceil(((z(level) + NormalDist().inv_cdf(CATCH)) * spread / drop) ** 2)


def paired(changes: list[float], level: float = 0.95) -> Change:
    """Interval for the average change. Scores must be between 0 and 1."""
    if not changes:
        raise ValueError("no cases to compare")
    n = len(changes)
    padded = [*changes, 1.0, -1.0]
    centre = sum(padded) / (n + 2)
    spread = sqrt(max(0.0, sum(d * d for d in padded) / (n + 2) - centre**2))
    half = z(level) * spread / sqrt(n + 2)
    return Change(n, sum(changes) / n, max(-1.0, centre - half), min(1.0, centre + half), spread, level)


def missed_by_small_test(changes: list[float], size: int, tries: int = 2000) -> float:
    """How often a random test of this size shows no drop in the average, so the change looks fine."""
    rng = random.Random(size)
    return sum(sum(rng.choices(changes, k=size)) > -1e-9 for _ in range(tries)) / tries
