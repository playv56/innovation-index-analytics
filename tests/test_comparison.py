from __future__ import annotations

import pytest

from innovation_index.comparison import Reading, Step, judge, percentile, rank_movement


def reading(year: int, rank: int | None, **changes) -> Reading:
    fields = {
        "code": "1.1.1",
        "canonical_id": "bridges",
        "name": "Bridges",
        "source": "S",
        "score": None if rank is None else 50.0,
        "ranked": 100,
        "value": 1.0,
        "data_year": year - 1,
        "outdated": False,
    }
    return Reading(year=year, rank=rank, **{**fields, **changes})


def compare(base: Reading, target: Reading, *links: str, threshold: int = 2):
    steps = [Step(2023, 2024, link, "Reason.") for link in links]
    return judge(base, target, steps, threshold)


@pytest.mark.parametrize(
    ("before", "after", "status"),
    [
        (40, 38, "improved"),
        (40, 39, "stable"),
        (40, 40, "stable"),
        (40, 41, "stable"),
        (40, 42, "declined"),
    ],
)
def test_two_places_make_a_change(before, after, status):
    verdict = compare(reading(2023, before), reading(2024, after))
    assert (verdict.status, verdict.movement) == (status, before - after)


def test_the_threshold_is_a_setting():
    assert compare(reading(2023, 40), reading(2024, 36), threshold=5).status == "stable"


def test_a_higher_score_with_a_worse_rank_is_a_decline():
    verdict = compare(reading(2023, 20, score=40.0), reading(2024, 30, score=65.0))
    assert verdict.status == "declined"
    assert verdict.score_change == 25


def test_a_larger_field_is_compared_in_percentiles():
    # Last of 100 and last of 120 are the same result, although the rank number is 20 higher.
    verdict = compare(reading(2023, 100), reading(2024, 120, ranked=120))
    assert (verdict.status, verdict.movement) == ("stable", 0)
    assert verdict.percentiles == (0, 0)
    # Rank 50 stays rank 50, but now more economies are behind.
    assert rank_movement(50, 100, 50, 120) == 10


def test_gains_and_losses_are_rounded_alike():
    # The middle of a field of three, then first or last of four: 1.5 places either way.
    assert rank_movement(2, 3, 1, 4) == 2
    assert rank_movement(2, 3, 4, 4) == -2


def test_percentile_ends():
    assert percentile(1, 80) == 100
    assert percentile(80, 80) == 0
    assert percentile(1, 1) == 100


@pytest.mark.parametrize(
    ("base", "target", "links", "flag"),
    [
        (reading(2023, 40), reading(2024, 10), ["recorded_break"], "definition_changed"),
        (reading(2023, 40), reading(2024, 10), ["suspected_break"], "needs_review"),
        (reading(2023, 40), reading(2024, None), ["continues"], "no_data"),
        (reading(2023, None), reading(2024, 10), ["continues"], "no_data"),
        (reading(2023, 40), reading(2024, 10, data_year=2022), ["continues"], "no_new_data"),
        (reading(2023, 40), reading(2024, 10, data_year=2021), ["continues"], "no_new_data"),
    ],
)
def test_an_invalid_comparison_gives_no_direction(base, target, links, flag):
    verdict = compare(base, target, *links)
    assert verdict.status == "not_comparable"
    assert flag in verdict.flags
    assert (verdict.movement, verdict.score_change, verdict.percentiles) == (None, None, None)


def test_every_reason_is_listed():
    verdict = compare(
        reading(2023, 40), reading(2024, 10, data_year=2022), "recorded_break", "suspected_break"
    )
    assert verdict.flags == ("definition_changed", "needs_review", "no_new_data")


def test_a_missing_data_year_does_not_block():
    assert compare(reading(2023, 40, data_year=None), reading(2024, 10)).status == "improved"


def test_context_does_not_change_the_verdict():
    target = reading(2024, 10, code="1.1.3", name="Bridges in use", outdated=True)
    verdict = compare(reading(2023, 40), target, "continues")
    assert verdict.status == "improved"
    assert verdict.flags == ("renumbered", "renamed", "outdated")
