"""The generator plants events in the workbooks. These tests check that the engine finds them."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
from itertools import combinations

import pytest
from planted import check_events

from innovation_index.crosswalk import Crosswalk, RecordedBreak
from innovation_index.demo.economies import PEER_GROUPS
from innovation_index.demo.world import JOIN_YEAR, YEARS, World
from innovation_index.workbook import INDEX

EVENTS = World().events()
PAIRS = list(combinations(YEARS, 2))
#: (series, first edition with the new method), written out here to keep the check independent.
BREAKS = {("political_stability", 2023), ("market_size", 2023), ("environment", 2025)}


@pytest.fixture(scope="module")
def checked(analysis, world):
    return check_events(analysis, world.truth())


@pytest.mark.parametrize(
    "number", range(len(EVENTS)), ids=[f"{e.to_year} {e.title}" for e in EVENTS]
)
def test_planted_event_is_found(checked, number):
    event = checked["events"][number]
    assert event["found"], event["reported"]


def test_no_break_is_reported_where_none_was_planted(checked, analysis):
    assert checked["false_alarms"] == []
    suspicious = {step for step, result in analysis.examinations.items() if result.suspicious}
    assert len(suspicious) == len(BREAKS)
    assert len(analysis.examinations) > 300


def test_the_self_check_reports_misses_and_false_alarms(library, world):
    """With a useless crosswalk the engine misses events, and the check has to say so."""
    wrong = RecordedBreak("school_life_expectancy_years", 2022, 2023, "")
    Crosswalk(breaks=[wrong]).save(library.settings.crosswalk)
    library.open()
    result = check_events(library.analysis, world.truth())
    missed = {event["title"] for event in result["events"] if not event["found"]}
    assert {"New name that needs a crosswalk entry", "Two indicators merged into one"} <= missed
    assert result["false_alarms"] == ["School life expectancy, years (2022 to 2023)"]


def expected_status(before, after, blocked: bool) -> str:
    """The rules of the README, worked out from the generated figures with exact fractions."""
    if blocked or before is None or after is None or after.data_year <= before.data_year:
        return "not_comparable"
    if before.ranked == after.ranked:
        places = before.rank - after.rank
    else:
        shares = [Fraction(r.ranked - r.rank, r.ranked - 1) for r in (before, after)]
        places = (shares[1] - shares[0]) * (after.ranked - 1)
        # To the nearest place, and a half counts as a full place in both directions.
        places = int(places + Fraction(1, 2)) if places > 0 else -int(Fraction(1, 2) - places)
    return "improved" if places >= 2 else "declined" if places <= -2 else "stable"


class Result:
    def __init__(self, row, ranked: int) -> None:
        self.rank, self.data_year, self.ranked = row.rank, row.data_year, ranked


@pytest.fixture(scope="module")
def published(world):
    """{(year, series): {economy: result}} straight from the generator."""
    slots = world.series_by_slot()
    results = {}
    for year in YEARS:
        rows = [row for row in world.edition(year).observations if (year, row.code) in slots]
        ranked = Counter(row.code for row in rows if row.rank is not None)
        for row in rows:
            place = results.setdefault((year, slots[(year, row.code)]), {})
            if row.rank is not None:
                place[row.iso3] = Result(row, ranked[row.code])
    return results


@pytest.mark.parametrize(("base", "target"), PAIRS)
def test_every_verdict_follows_the_rules(analysis, world, published, base, target):
    slots = world.series_by_slot()
    for name in world.members(target):
        iso3 = world.iso3[name]
        for row in analysis.compare(iso3, base, target):
            year = target if row.target else base
            series = slots[(year, row.code)]
            before, after = published.get((base, series)), published.get((target, series))
            if before is None:
                expected = "new"
            elif after is None:
                expected = "discontinued"
            else:
                blocked = any(s == series and base < year <= target for s, year in BREAKS)
                expected = expected_status(before.get(iso3), after.get(iso3), blocked)
            assert row.verdict.status == expected, (name, row.name)


def test_economies_that_joined_later_have_no_earlier_result(analysis, world):
    late = next(n for n in world.members(JOIN_YEAR) if n not in world.members(JOIN_YEAR - 1))
    rows = analysis.compare(world.iso3[late], JOIN_YEAR - 1, JOIN_YEAR)
    assert {row.verdict.status for row in rows} <= {"not_comparable", "new"}


def test_published_scores_add_up(world):
    """Recompute every aggregate from its children, without the scoring module."""
    edition = world.edition(2025)
    parents = {c.code: c.parent for c in edition.components}
    scores = {(o.iso3, o.code): o.score for o in edition.observations if o.score is not None}
    children: dict[str, list[str]] = {}
    for code, parent in parents.items():
        children.setdefault(parent, []).append(code)
    for economy in edition.economies:
        for parent, codes in children.items():
            if parent is None:
                continue
            parts = [
                (2 if code == "7.1" else 1, scores[(economy.iso3, code)])
                for code in codes
                if (economy.iso3, code) in scores
            ]
            if parts:
                average = sum(w * s for w, s in parts) / sum(w for w, _ in parts)
                assert scores[(economy.iso3, parent)] == pytest.approx(average, abs=0.001)


def test_scores_span_the_full_scale_and_ranks_follow_them(world):
    for year in YEARS:
        by_code: dict[str, list] = {}
        for row in world.edition(year).observations:
            if row.score is not None:
                by_code.setdefault(row.code, []).append(row)
        for code, rows in by_code.items():
            if code.count(".") == 2:
                assert (min(r.score for r in rows), max(r.score for r in rows)) == (0, 100)
            for row in rows:
                assert row.rank == 1 + sum(other.score > row.score for other in rows)


def test_the_world_is_the_same_on_every_machine():
    """Fixed figures from the seed. They change only when the generator changes."""
    world = World()
    edition = world.edition(2025)
    top = next(o for o in edition.observations if o.code == INDEX and o.rank == 1)
    home = next(o for o in edition.observations if o.code == INDEX and o.iso3 == world.home)
    assert (top.iso3, home.rank) == ("AUS", 41)
    assert home.score == pytest.approx(49.2386, abs=0.0002)


def test_every_peer_is_in_every_edition(world):
    for year in YEARS:
        members = world.members(year)
        assert len(members) >= 130
        assert {len(set(PEER_GROUPS[name]) & set(members)) for name in ("GCC", "G20")} == {6, 19}
