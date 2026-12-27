"""Look for a change of method in the results themselves.

A source can change how it measures something without changing the indicator's name. When that
happens many economies move at once, in ways that a normal year does not produce. The test
compares all economies in two consecutive editions. It never decides that a break happened: it
withholds the trend and asks a person to look.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import mean, median, quantiles

MIN_ECONOMIES = 30
MIN_RHO = 0.80
MEDIAN_RATIO_RANGE = (0.70, 1.40)
MAX_SPREAD = 0.50


@dataclass(frozen=True)
class Examination:
    economies: int
    rho: float | None = None
    median_ratio: float | None = None
    spread: float | None = None
    reasons: tuple[str, ...] = ()

    @property
    def suspicious(self) -> bool:
        return bool(self.reasons)


def average_ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for position in range(start, end + 1):
            ranks[order[position]] = (start + end) / 2 + 1
        start = end + 1
    return ranks


def spearman(left: Sequence[float], right: Sequence[float]) -> float | None:
    """Rank correlation, or None when one side has no variation."""
    a, b = average_ranks(left), average_ranks(right)
    mean_a, mean_b = mean(a), mean(b)
    covariance = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b, strict=True))
    variance = sum((x - mean_a) ** 2 for x in a) * sum((y - mean_b) ** 2 for y in b)
    return covariance / math.sqrt(variance) if variance else None


def examine(
    base: Mapping[str, tuple[int, float]], target: Mapping[str, tuple[int, float]]
) -> Examination:
    """Compare two editions of one indicator. Each maps an economy to its rank and raw value."""
    shared = sorted(base.keys() & target.keys())
    if len(shared) < MIN_ECONOMIES:
        return Examination(economies=len(shared))

    reasons = []
    rho = spearman([base[e][0] for e in shared], [target[e][0] for e in shared])
    if rho is not None and rho < MIN_RHO:
        reasons.append(
            f"The order of economies changed sharply (Spearman's rho {rho:.2f}, "
            f"expected at least {MIN_RHO:.2f})."
        )

    values = [(base[e][1], target[e][1]) for e in shared]
    median_ratio = spread = None
    # A ratio means nothing on a scale that can reach zero, such as a growth rate.
    if all(before > 0 and after > 0 for before, after in values):
        ratios = [after / before for before, after in values]
        median_ratio = median(ratios)
        low, high = MEDIAN_RATIO_RANGE
        if not low <= median_ratio <= high:
            reasons.append(
                f"The typical value was multiplied by {median_ratio:.2f} "
                f"(expected between {low:.2f} and {high:.2f})."
            )
        first, _, third = quantiles((math.log(ratio) for ratio in ratios), n=4)
        spread = third - first
        if spread > MAX_SPREAD:
            reasons.append(
                f"Values changed unevenly across economies (spread {spread:.2f}, "
                f"expected at most {MAX_SPREAD:.2f})."
            )

    return Examination(
        economies=len(shared),
        rho=None if rho is None else round(rho, 3),
        median_ratio=None if median_ratio is None else round(median_ratio, 3),
        spread=None if spread is None else round(spread, 3),
        reasons=tuple(reasons),
    )
