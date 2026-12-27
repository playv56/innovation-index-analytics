from __future__ import annotations

from innovation_index.crosswalk import Crosswalk, RecordedBreak
from innovation_index.detail import trend
from innovation_index.quality import audit


def test_numbers_that_changed_hands_are_listed(analysis):
    reuses = {(row["code"], row["current_year"]): row for row in audit(analysis)["slot_reuses"]}
    assert reuses.keys() == {("4.1.1", 2023), ("7.3.1", 2024), ("3.3.2", 2025)}
    credit = reuses["4.1.1", 2023]
    assert credit["previous_name"] == "Ease of getting credit"
    assert credit["current_name"] == "Finance for startups and scaleups"


def test_the_indicator_dialog_names_the_earlier_holder_of_its_number(analysis):
    result = trend(analysis, "4.1.1", 2024, 2025)
    assert result["slot_reuse_detected"]
    occupants = result["slot_reuse_info"]["prior_occupants"]
    assert "Ease of getting credit" in str(occupants)


def test_the_summary_counts_what_is_listed(analysis):
    result = audit(analysis)
    assert result["summary"] == {
        "total_canonical_ids": len(analysis.slots),
        "slot_reuses_count": len(result["slot_reuses"]),
        "unresolved_rows_count": len(result["unresolved_rows"]),
        "duplicate_canonical_count": 0,
    }
    # The same name from another source stays apart until a person confirms it.
    assert [row["name"] for row in result["unresolved_rows"]] == ["E-participation"]
    assert not result["mass_mint_detected"]


def test_suspected_breaks_are_listed(analysis):
    found = {(row["name"], row["to_year"]) for row in audit(analysis)["suspected_breaks"]}
    assert found == {
        ("Domestic market scale, bn PPP$", 2023),
        ("Environmental performance", 2025),
    }


def test_an_id_that_no_edition_uses_is_listed(library):
    crosswalk = Crosswalk.load(library.settings.crosswalk)
    crosswalk.breaks.append(RecordedBreak("tpyo", 2022, 2023, ""))
    crosswalk.save(library.settings.crosswalk)
    assert audit(library.analysis)["unknown_ids"] == ["tpyo"]
