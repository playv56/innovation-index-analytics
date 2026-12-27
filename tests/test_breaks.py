from __future__ import annotations

import random

import pytest

from innovation_index.breaks import examine, spearman
from innovation_index.demo.world import YEARS, World


def edition(values: list[float]) -> dict[str, tuple[int, float]]:
    order = sorted(values, reverse=True)
    return {f"E{i}": (order.index(value) + 1, value) for i, value in enumerate(values)}


@pytest.fixture
def values() -> list[float]:
    source = random.Random(3)
    return [round(source.uniform(20, 80), 3) for _ in range(60)]


def test_spearman_matches_a_hand_calculation():
    # Differences in rank: 0, 1, 1, 0. rho = 1 - 6 * 2 / (4 * 15)
    assert spearman([1, 2, 3, 4], [1, 3, 2, 4]) == pytest.approx(0.8)
    assert spearman([1, 2, 3], [3, 2, 1]) == pytest.approx(-1)
    # Ties share the average rank.
    assert spearman([1, 1, 2], [5, 5, 9]) == pytest.approx(1)
    assert spearman([1, 1, 1], [1, 2, 3]) is None


def test_a_normal_year_is_not_suspicious(values):
    noise = random.Random(4)
    later = [value * noise.uniform(0.95, 1.08) for value in values]
    assert not examine(edition(values), edition(later)).suspicious


def test_a_reshuffled_order_is_suspicious(values):
    later = values[:]
    random.Random(5).shuffle(later)
    result = examine(edition(values), edition(later))
    assert result.rho < 0.8
    assert "order of economies" in result.reasons[0]


def test_a_new_unit_is_suspicious_even_when_the_order_holds(values):
    result = examine(edition(values), edition([value * 2.2 for value in values]))
    assert result.rho == 1
    assert result.median_ratio == pytest.approx(2.2)
    assert len(result.reasons) == 1


def test_an_uneven_change_is_suspicious(values):
    # Keeps the order and the typical size, but pulls high and low values apart.
    middle = sorted(values)[30]
    later = [middle * (value / middle) ** 3 for value in values]
    result = examine(edition(values), edition(later))
    assert result.rho == 1
    assert result.spread > 0.5
    assert "unevenly" in " ".join(result.reasons)


def test_few_economies_give_no_opinion(values):
    result = examine(edition(values[:29]), edition([v * 9 for v in values[:29]]))
    assert not result.suspicious
    assert result.rho is None


def test_ratios_are_skipped_when_a_value_can_be_zero(values):
    growth = [value - 50 for value in values]
    result = examine(edition(growth), edition([2 * value for value in growth]))
    assert result.median_ratio is None
    assert not result.suspicious


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_other_worlds_also_give_exactly_the_planted_breaks(seed):
    """The limits must not be tuned to the one world that ships as the demo."""
    world = World(seed)
    slots = world.series_by_slot()
    results: dict[str, dict[int, dict]] = {}
    for year in YEARS:
        for row in world.edition(year).observations:
            if (year, row.code) in slots and row.rank is not None:
                editions = results.setdefault(slots[(year, row.code)], {})
                editions.setdefault(year, {})[row.iso3] = (row.rank, row.value)
    suspicious = {
        (series, after)
        for series, editions in results.items()
        for before, after in zip(sorted(editions), sorted(editions)[1:], strict=False)
        if examine(editions[before], editions[after]).suspicious
    }
    assert suspicious == {
        ("political_stability", 2023),
        ("market_size", 2023),
        ("environment", 2025),
    }
