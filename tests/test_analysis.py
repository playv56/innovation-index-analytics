from __future__ import annotations

from collections import Counter
from itertools import combinations

import pytest

from innovation_index import reports
from innovation_index.analysis import UnknownError
from innovation_index.config import Profile
from innovation_index.crosswalk import Crosswalk
from innovation_index.demo.world import YEARS
from innovation_index.detail import trend
from innovation_index.library import Library

PAIRS = list(combinations(YEARS, 2))
RECORDED = "political_and_operational_stability"
SUSPECTED = "environmental_performance"


def verdicts(analysis, base, target):
    return {row.canonical_id: row.verdict for row in analysis.compare(analysis.home, base, target)}


@pytest.mark.parametrize(("base", "target"), PAIRS)
def test_list_and_indicator_dialog_agree(analysis, base, target):
    listed = reports.comparison(analysis, base, target)["results"]
    assert listed
    for row in listed:
        if row["status"] != "discontinued":
            detail = trend(analysis, row["code"], base, target)
            assert (detail["status"], detail["comparable"]) == (row["status"], row["comparable"])


@pytest.mark.parametrize(("base", "target"), PAIRS)
def test_every_listed_indicator_gets_one_verdict(analysis, base, target):
    listed = {
        year: {c.code for c in analysis.components(year).values() if c.level == "indicator"}
        for year in (base, target)
    }
    rows = analysis.compare(analysis.home, base, target)
    counts = Counter(row.verdict.status for row in rows)
    in_both = sum(row.base is not None and row.target is not None for row in rows)
    assert {row.target.code for row in rows if row.target} == listed[target]
    assert {row.base.code for row in rows if row.base} == listed[base]
    assert in_both + counts["new"] == len(listed[target])
    assert in_both + counts["discontinued"] == len(listed[base])


@pytest.mark.parametrize(("base", "target"), PAIRS)
def test_a_break_is_refused_by_every_span_that_contains_it(analysis, base, target):
    found = verdicts(analysis, base, target)
    contains = {RECORDED: base <= 2022 < target, SUSPECTED: base <= 2024 < target}
    flags = {RECORDED: "definition_changed", SUSPECTED: "needs_review"}
    for cid, inside in contains.items():
        assert (flags[cid] in found[cid].flags) is inside
        assert (found[cid].movement is None) is inside


def test_a_merger_is_noted_in_every_span_that_contains_it(analysis):
    cid = "top_level_domains_tlds_th_pop_15_69"
    for (base, target), noted in {
        (2023, 2024): True,
        (2023, 2025): True,
        (2024, 2025): False,
    }.items():
        assert ("merged" in verdicts(analysis, base, target)[cid].flags) is noted


def test_a_break_missing_from_the_crosswalk_is_still_caught(library):
    """The two safeguards do not depend on each other."""
    crosswalk = Crosswalk.load(library.settings.crosswalk)
    crosswalk.breaks = []
    crosswalk.save(library.settings.crosswalk)
    verdict = verdicts(library.analysis, 2022, 2023)[RECORDED]
    assert verdict.status == "not_comparable"
    assert "needs_review" in verdict.flags


def test_deleting_the_edition_before_a_break_does_not_hide_it(library):
    library.delete_edition(2022)
    assert verdicts(library.analysis, 2021, 2023)[RECORDED].status == "not_comparable"


def test_history_marks_gaps_and_breaks(analysis):
    points = {p.year: p for p in analysis.history(analysis.home, RECORDED)}
    assert [points[year].link for year in YEARS] == [
        None, "continues", "recorded_break", "continues", "continues",
    ]  # fmt: skip
    dropped = analysis.history(analysis.home, "ease_of_resolving_insolvency")
    assert dropped[-1].state == "absent"
    missing = analysis.history(analysis.home, "loans_from_microfinance_institutions_gdp")
    assert {point.state for point in missing} == {"no_data"}
    first = analysis.history(analysis.home, "females_employed_w_advanced_degrees")[0]
    assert [note.flag for note in first.notes] == ["outdated"]


def test_editions_must_be_in_order(analysis):
    for base, target in ((2025, 2024), (2024, 2024)):
        with pytest.raises(ValueError, match="earlier"):
            analysis.compare(analysis.home, base, target)
    with pytest.raises(UnknownError):
        analysis.compare(analysis.home, 2019, 2024)
    with pytest.raises(UnknownError):
        analysis.compare("AAA", 2023, 2024)


def test_the_home_economy_comes_from_the_profile(library):
    assert library.analysis.economy(library.analysis.home).name == "Saudi Arabia"
    Profile(home_economy="ZZZ").save(library.settings.profile)
    unknown_home = Library(library.settings).analysis
    assert unknown_home.home in unknown_home.economies(2025)
