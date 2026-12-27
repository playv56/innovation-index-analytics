from __future__ import annotations

import random
from collections import defaultdict

import pytest

from innovation_index.crosswalk import Crosswalk
from innovation_index.demo.world import YEARS
from innovation_index.identity import (
    Listing,
    clean_name,
    resolve,
    source_organisation,
    swaps_a_word,
)

NO_ENTRIES = Crosswalk()


def ids(*listings: Listing, crosswalk: Crosswalk = NO_ENTRIES) -> list:
    result = resolve(listings, crosswalk)
    return [result[(listing.year, listing.code)] for listing in listings]


def test_an_indicator_keeps_its_id_when_its_number_changes():
    first, second = ids(
        Listing(2023, "3.3.2", "Clean water access", "Heron Institute"),
        Listing(2024, "3.3.4", "Clean water access", "Heron Institute"),
    )
    assert first.canonical_id == second.canonical_id == "clean_water_access"
    assert (first.method, second.method) == ("new", "exact")


def test_a_reused_number_does_not_pass_on_the_id():
    first, second = ids(
        Listing(2023, "4.1.1", "Ease of getting credit", "Heron Institute"),
        Listing(2024, "4.1.1", "Finance for young firms", "Plover Survey"),
    )
    assert first.canonical_id != second.canonical_id
    assert second.method == "new"


def test_a_similar_name_is_matched_and_reported():
    _, second = ids(
        Listing(2023, "5.1.2", "Firms offering formal training, %", "Heron Institute"),
        Listing(2024, "5.1.2", "Firms offering formal staff training, %", "Heron Institute"),
    )
    assert second.method == "similar"
    assert second.matched_name == "Firms offering formal training, %"
    assert 0.85 <= second.similarity < 1


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("ICT services exports, % of trade", "ICT services imports, % of trade"),
        ("Venture capital investors, deals", "Venture capital recipients, deals"),
        ("High-tech exports", "High-tech imports"),
    ],
)
def test_a_swapped_word_stops_a_match(left, right):
    assert swaps_a_word(clean_name(left), clean_name(right))
    first, second = ids(Listing(2023, "1.1.1", left, "S"), Listing(2024, "1.1.1", right, "S"))
    assert first.canonical_id != second.canonical_id


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("Labour productivity growth", "Labor productivity growth"),
        ("Firms offering training", "Firms offering formal training"),
    ],
)
def test_spelling_and_added_words_do_not_count_as_a_swap(left, right):
    assert not swaps_a_word(clean_name(left), clean_name(right))


def test_the_same_name_from_another_source_gets_its_own_id():
    first, second = ids(
        Listing(2023, "3.1.4", "Online civic participation", "Heron Institute"),
        Listing(2024, "3.1.4", "Online civic participation", "Plover Survey"),
    )
    assert first.canonical_id == "online_civic_participation"
    assert second.canonical_id == "online_civic_participation_plover_survey"


def test_the_dataset_title_and_year_of_a_source_do_not_matter():
    assert source_organisation("Heron Institute, Yearbook (2024)") == "heron institute"
    first, second = ids(
        Listing(2023, "1.1.1", "Bridges", "Heron Institute, Yearbook 2023"),
        Listing(2024, "1.1.1", "Bridges", "Heron Institute, River Report 2024"),
    )
    assert first.canonical_id == second.canonical_id


def test_an_exact_name_wins_over_a_similar_one():
    # In list order the similar name comes first and would take the id.
    _, similar, exact = ids(
        Listing(2023, "1.1.1", "Firms offering training", "S"),
        Listing(2024, "1.1.1", "Firms offering some training", "S"),
        Listing(2024, "1.1.2", "Firms offering training", "S"),
    )
    assert exact.canonical_id == "firms_offering_training"
    assert similar.method == "new"


def test_the_crosswalk_has_the_last_word():
    crosswalk = Crosswalk(identities={2024: {"6.1.5": "citable_documents"}})
    _, forced = ids(
        Listing(2023, "6.1.5", "Citable documents", "S"),
        Listing(2024, "6.1.5", "Research citation impact", "S"),
        crosswalk=crosswalk,
    )
    assert (forced.canonical_id, forced.method) == ("citable_documents", "crosswalk")


def test_an_indicator_that_returns_after_a_gap_gets_its_old_id():
    first, _, back = ids(
        Listing(2021, "2.1.1", "Bridges", "S"),
        Listing(2022, "2.1.1", "Tunnels", "S"),
        Listing(2023, "2.1.9", "Bridges", "S"),
    )
    assert first.canonical_id == back.canonical_id


def demo_listings(world) -> list[Listing]:
    return [
        Listing(year, c.code, c.name, c.source)
        for year in YEARS
        for c in world.edition(year).components
        if c.level == "indicator"
    ]


def test_demo_ids_match_the_true_series_one_to_one(world):
    """The generator knows which numbers belong together. The resolver only sees names."""
    resolved = resolve(demo_listings(world), world.crosswalk())
    truth = world.series_by_slot()
    assert resolved.keys() == truth.keys()
    by_series, by_id = defaultdict(set), defaultdict(set)
    for slot, series in truth.items():
        by_series[series].add(resolved[slot].canonical_id)
        by_id[resolved[slot].canonical_id].add(series)
    assert {series: found for series, found in by_series.items() if len(found) > 1} == {}
    assert {cid: series for cid, series in by_id.items() if len(series) > 1} == {}


def test_ids_do_not_depend_on_the_order_of_loading(world):
    listings = demo_listings(world)
    expected = resolve(listings, world.crosswalk())
    random.Random(1).shuffle(listings)
    assert resolve(listings, world.crosswalk()) == expected


def test_an_id_is_used_once_per_edition(analysis):
    seen = [(year, r.canonical_id) for (year, _), r in analysis.store.identities().items()]
    assert len(seen) == len(set(seen))
