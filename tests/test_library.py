from __future__ import annotations

import sqlite3
from contextlib import closing
from threading import Thread

import annex
import pytest

from innovation_index.config import DataFileError, Profile, Settings
from innovation_index.crosswalk import Crosswalk, CrosswalkError, RecordedBreak, Review
from innovation_index.demo.workbooks import write_editions
from innovation_index.demo.world import NEXT_YEAR, sample_name
from innovation_index.library import DifferentDataError, IntegrityError, Library, LibraryError
from innovation_index.quality import audit

SUSPECTED = ("environmental_performance", 2024, 2025)


@pytest.fixture
def demo_workbook(world, tmp_path):
    def write(year: int):
        path = tmp_path / sample_name(year)
        write_editions([world.edition(year)], path)
        return path

    return write


def test_loading_the_same_file_again_changes_nothing(library, demo_workbook):
    before = library.store.cells(2024), library.store.identities()
    report = library.ingest(demo_workbook(2024), sample_name(2024))
    assert report.replaced
    assert report.changed_cells == 0
    assert (library.store.cells(2024), library.store.identities()) == before


def test_an_unseen_edition_needs_no_crosswalk(library, demo_workbook):
    report = library.ingest(demo_workbook(NEXT_YEAR), sample_name(NEXT_YEAR))
    assert (report.year, report.replaced, report.by_method["crosswalk"]) == (NEXT_YEAR, False, 0)
    assert not report.too_many_new
    assert len(report.new_indicators) == report.by_method["new"] <= 3
    assert library.analysis.years[-1] == NEXT_YEAR


def test_a_corrected_file_reports_what_changed(tmp_path):
    def correct(row):
        if (row["NUM"], row["ISO3"]) == ("IN.1.1.1", "XAB"):
            row["VALUE_SCREEN"] += 1
        return row

    library = Library(Settings(data_dir=tmp_path / "data"))
    library.ingest(annex.write(tmp_path / "a.xlsx"), "2024.xlsx")
    report = library.ingest(annex.write(tmp_path / "b.xlsx", change_row=correct), "2024.xlsx")
    assert (report.replaced, report.changed_cells) == (True, 1)


def test_an_edition_full_of_new_names_is_questioned(tmp_path):
    backwards = [(n, level, name[::-1], *rest) for n, level, name, *rest in annex.STRUCTURE]
    library = Library(Settings(data_dir=tmp_path / "data"))
    first = library.ingest(annex.write(tmp_path / "a.xlsx"), "2023.xlsx")
    second = library.ingest(annex.write(tmp_path / "b.xlsx", structure=backwards), "2024.xlsx")
    assert (first.too_many_new, second.too_many_new) == (False, True)
    result = audit(library.analysis)
    assert (result["mass_mint_detected"], result["mass_mint_edition"]) == (True, 2024)


def test_an_edition_of_another_index_needs_confirmation(library, tmp_path):
    path = annex.write(tmp_path / "a.xlsx", economies=[f"Q{e[1:]}" for e in annex.ECONOMIES])
    with pytest.raises(DifferentDataError):
        library.ingest(path, "2024.xlsx")
    assert len(library.store.years()) == 5

    library.ingest(path, "2024.xlsx", replace_all=True)
    assert library.store.years() == [2024]
    assert not any(edition.is_demo for edition in library.store.editions())
    # The demo's crosswalk and profile say nothing about the new data, so they are set aside.
    assert not library.settings.crosswalk.exists()
    assert library.settings.crosswalk.with_suffix(".previous.json").exists()


def test_a_rejected_workbook_leaves_the_data_alone(library, tmp_path):
    before = library.store.cells(2024)
    path = annex.write(tmp_path / "a.xlsx", sheets=("Economies",))
    with pytest.raises(ValueError, match="no sheet named"):
        library.ingest(path, "2024.xlsx")
    assert library.store.cells(2024) == before


def test_a_manual_edit_of_an_id_stops_the_start(library):
    with closing(sqlite3.connect(library.settings.database)) as db, db:
        db.execute(
            "UPDATE components SET canonical_id = 'something_else' WHERE year = 2024 AND code = '4.1.1'"
        )
    with pytest.raises(IntegrityError, match="2024 4.1.1: stored 'something_else'"):
        Library(library.settings).open()


def test_a_new_crosswalk_entry_is_applied_at_the_next_start(library):
    crosswalk = Crosswalk.load(library.settings.crosswalk)
    crosswalk.identities.setdefault(2022, {})["3.1.4"] = "e_participation"
    crosswalk.save(library.settings.crosswalk)
    restarted = Library(library.settings)
    restarted.open()
    assert sorted(restarted.analysis.slots["e_participation"]) == [
        2021,
        2022,
        2023,
        2024,
        2025,
    ]


def test_an_interrupted_first_start_is_repeated(library, monkeypatch):
    library.store.set_fact("demo_unfinished", "yes")
    calls = []
    monkeypatch.setattr(Library, "build_demo", lambda self: calls.append(self))
    Library(library.settings).open()
    assert len(calls) == 1


def test_an_interrupted_upload_is_finished_at_the_next_start(library, demo_workbook, monkeypatch):
    def stop(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(library.store, "set_identities", stop)
    with pytest.raises(KeyboardInterrupt):
        library.ingest(demo_workbook(NEXT_YEAR), sample_name(NEXT_YEAR))
    restarted = Library(library.settings)
    restarted.open()
    assert restarted.analysis.years[-1] == NEXT_YEAR


def test_a_change_waits_until_a_reader_is_done(library):
    with library.reading() as analysis:
        change = Thread(target=library.delete_edition, args=(2021,))
        change.start()
        change.join(0.2)
        assert analysis.store.years()[0] == 2021
    change.join()
    assert library.analysis.years[0] == 2022


def test_deleting_editions(library):
    library.delete_edition(2023)
    assert library.analysis.years == [2021, 2022, 2024, 2025]
    with pytest.raises(LibraryError, match="no 2023 edition"):
        library.delete_edition(2023)
    for year in (2021, 2022, 2024):
        library.delete_edition(year)
    with pytest.raises(LibraryError, match="last edition"):
        library.delete_edition(2025)


def test_a_break_recorded_over_several_editions_covers_each_step(library):
    cid = "school_life_expectancy_years"
    crosswalk = Crosswalk.load(library.settings.crosswalk)
    crosswalk.breaks.append(RecordedBreak(cid, 2021, 2023, "Somewhere in between."))
    crosswalk.save(library.settings.crosswalk)
    steps = {(s.from_year, s.to_year): s.link for s in library.analysis.steps(cid, 2021, 2025)}
    assert steps == {
        (2021, 2022): "recorded_break",
        (2022, 2023): "recorded_break",
        (2023, 2024): "continues",
        (2024, 2025): "continues",
    }


def status(library) -> tuple[str, int]:
    cid, before, after = SUSPECTED
    analysis = library.analysis
    row = next(r for r in analysis.compare(analysis.home, before, after) if r.canonical_id == cid)
    return row.verdict.status, len(audit(analysis)["suspected_breaks"])


def decide(library, *decisions: str) -> Library:
    """Write the decision into the crosswalk file, as a maintainer does, and start again."""
    crosswalk = Crosswalk.load(library.settings.crosswalk)
    crosswalk.reviews = [Review(*SUSPECTED, decision) for decision in decisions]
    crosswalk.save(library.settings.crosswalk)
    return Library(library.settings)


def test_a_review_settles_a_suspected_break_and_can_be_withdrawn(library):
    assert status(library) == ("not_comparable", 2)
    library = decide(library, "continue")
    assert status(library) == ("improved", 1)
    library = decide(library, "break")
    assert status(library) == ("not_comparable", 1)
    library = decide(library)
    assert status(library) == ("not_comparable", 2)


def test_a_decision_covers_the_reviewed_step_only(library):
    library = decide(library, "continue")
    library.delete_edition(2024)
    rows = library.analysis.compare(library.analysis.home, 2023, 2025)
    verdict = next(row.verdict for row in rows if row.canonical_id == SUSPECTED[0])
    assert "needs_review" in verdict.flags


@pytest.mark.parametrize(
    "text",
    [
        "{",
        '{"breaks": [{"canonical_id": "a"}]}',
        '{"identities": {"2024": {"1.1.1": "Not An Id"}}}',
        '{"identities": {"next year": {"1.1.1": "a"}}}',
        '{"identities": {"2024": {"1.1.1": "a", "1.1.2": "a"}}}',
        '{"breaks": [{"canonical_id": "a", "from_year": 2024, "to_year": 2023, "reason": ""}]}',
    ],
)
def test_a_damaged_crosswalk_is_reported(tmp_path, text):
    path = tmp_path / "crosswalk.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(CrosswalkError):
        Crosswalk.load(path)


@pytest.mark.parametrize("text", ["{", "[]", '{"weights": {"7.1": 0}}', '{"peer_groups": ["a"]}'])
def test_a_damaged_profile_is_reported(tmp_path, text):
    path = tmp_path / "profile.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(DataFileError, match="profile.json"):
        Profile.load(path)
