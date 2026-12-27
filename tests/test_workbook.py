from __future__ import annotations

import re
import zipfile
from dataclasses import replace

import annex
import pytest

from innovation_index import workbook
from innovation_index.demo.workbooks import write_editions
from innovation_index.demo.world import sample_name
from innovation_index.workbook import WorkbookError, normalize_code, read_edition, read_editions


def test_a_generated_edition_survives_the_round_trip(world, tmp_path):
    path = tmp_path / sample_name(2023)
    write_editions([world.edition(2023)], path)
    edition = read_edition(path, path.name)
    assert edition == replace(world.edition(2023), year_evidence=edition.year_evidence)


def test_a_file_with_several_editions_is_read_sheet_by_sheet(world, tmp_path):
    path = tmp_path / "all.xlsx"
    write_editions([world.edition(2023), world.edition(2024)], path)
    editions = list(read_editions(path, [2023, 2024], "sheets of 2023"))
    assert [edition.year for edition in editions] == [2023, 2024]
    assert editions[0].observations == world.edition(2023).observations


def test_the_annex_layout_is_read(tmp_path):
    path = annex.write(tmp_path / "annex.xlsx")
    edition = read_edition(path, "Technical annex 2024.xlsx")
    by_code = {component.code: component for component in edition.components}
    assert edition.year == 2024
    assert not edition.is_demo
    assert [by_code[code].parent for code in ("INDEX", "IN", "1", "6", "1.1.1")] == [
        None, "INDEX", "IN", "OUT", "1.1",
    ]  # fmt: skip
    assert by_code["1.1.1"].name == "Bridges per river"
    assert by_code["1.1.1"].source == "Heron Institute, 2024"
    assert edition.economies[0].income_group == "High"
    assert len(edition.observations) == len(annex.STRUCTURE) * len(annex.ECONOMIES)
    first = next(row for row in edition.observations if row.code == "1.1.1")
    assert (first.score, first.rank, first.value, first.data_year) == (100, 1, 105, 2023)


def test_older_headings_and_numbers_without_a_prefix_are_read(tmp_path):
    plain = [(n.replace("IN.", "").replace("OUT.", ""), *rest) for n, *rest in annex.STRUCTURE]
    path = annex.write(
        tmp_path / "old.xlsx",
        structure=plain,
        structure_headings=("INDNUM", "INDICATORTYPE_2", "INDNAME", "DESCRIPTION", "SOURCE"),
        data_headings=(
            "ISO3",
            "ECONOMY",
            "INDNUM",
            "INDNAME",
            "DATAYEAR",
            "VALUE",
            "SCORE",
            "RANK",
        ),
    )
    edition = read_edition(path, "annex.xlsx", stated_year=2024)
    parents = {component.code: component.parent for component in edition.components}
    assert (parents["1"], parents["6"]) == ("IN", "OUT")
    assert edition.year_evidence == "entered at upload"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, ("INDEX", None)),
        ("IN.4.1.1", ("4.1.1", "IN")),
        ("4.1.1.", ("4.1.1", None)),
        (6.1, ("6.1", None)),
        (3, ("3", None)),
        ("out", ("OUT", None)),
    ],
)
def test_published_numbers_are_normalised(raw, expected):
    assert normalize_code(raw) == expected


def test_old_data_is_marked_per_indicator(tmp_path):
    def older(row):
        if row["ISO3"] == "XAB" and row["NUM"] == "IN.1.1.1":
            row["DATAYR"] = 2019
        return row

    edition = read_edition(annex.write(tmp_path / "a.xlsx", change_row=older), "2024.xlsx")
    assert [(r.code, r.iso3) for r in edition.observations if r.outdated] == [("1.1.1", "XAB")]


@pytest.mark.parametrize("name", ["annex.xlsx", "annex 2023 to 2024.xlsx", "annex 120245.xlsx"])
def test_the_year_is_never_guessed(tmp_path, name):
    path = annex.write(tmp_path / "a.xlsx")
    with pytest.raises(WorkbookError, match="single edition year"):
        read_edition(path, name)


def changed(**values):
    """Change one row of the data sheet."""

    def change(row):
        if row["ISO3"] == "XAC" and row["NUM"] == "IN.1.1.1":
            row.update(values)
        return row

    return change


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"sheets": ("Economies", "Data")}, "no sheet named Index Structure"),
        ({"structure_headings": ("NUM", "LEVEL", "TITLE", "A", "B")}, "no column named NAME"),
        ({"structure": [*annex.STRUCTURE, annex.STRUCTURE[5]]}, "appears twice"),
        ({"structure": [r for r in annex.STRUCTURE if r[0] != "IN.1.1"]}, "which is missing"),
        ({"structure": annex.STRUCTURE[:5]}, "lists no indicators"),
        ({"economies": annex.ECONOMIES[:5]}, "fewer than 10 economies"),
        ({"economies": [*annex.ECONOMIES, "XAA"]}, "appears twice"),
        ({"economies": [*annex.ECONOMIES, "X1"]}, "not a three-letter"),
        ({"change_row": changed(NUM="IN.9.9.9")}, "has no 9.9.9"),
        ({"change_row": changed(NUM="4.1.1; DROP")}, "not a valid index number"),
        ({"change_row": changed(ISO3="XZZ")}, "not in the list of economies"),
        ({"change_row": changed(ISO3="XAD")}, "two rows"),
        ({"change_row": changed(SCORE=4200)}, "Scores run from 0 to 100"),
        ({"change_row": changed(RANK=41)}, "there are 40 economies"),
        ({"change_row": changed(DATAYR=2025)}, "later than the 2024 edition"),
        ({"change_row": lambda row: None}, "no row with both"),
        ({"change_row": lambda row: {**row, "RANK": None}}, "no row with both"),
        ({"structure": [(n, "Indicator", *r) for n, _, *r in annex.STRUCTURE]}, "Expected Index"),
    ],
)
def test_a_wrong_workbook_is_refused_with_a_reason(tmp_path, options, message):
    path = annex.write(tmp_path / "a.xlsx", **options)
    with pytest.raises(WorkbookError, match=message):
        read_edition(path, "2024.xlsx")


def test_half_a_result_counts_as_missing(tmp_path):
    path = annex.write(tmp_path / "a.xlsx", change_row=changed(RANK=None))
    rows = {(r.code, r.iso3): r for r in read_edition(path, "2024.xlsx").observations}
    assert (rows["1.1.1", "XAC"].score, rows["1.1.1", "XAC"].rank) == (None, None)


def edited(source, target, edit):
    """Copy a workbook and change the XML of its sheets."""
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(target, "w") as after:
        for name in before.namelist():
            content = before.read(name)
            after.writestr(name, edit(content) if "worksheets/" in name else content)
    return target


def test_a_damaged_sheet_is_refused_with_a_reason(tmp_path):
    good = annex.write(tmp_path / "good.xlsx")
    cut = edited(good, tmp_path / "cut.xlsx", lambda xml: xml[: len(xml) // 2])
    with pytest.raises(WorkbookError, match="not a readable"):
        read_edition(cut, "2024.xlsx")


def test_a_wrong_sheet_size_does_not_hide_rows(tmp_path):
    good = annex.write(tmp_path / "good.xlsx")
    size = re.compile(rb'<dimension ref="[^"]+"')
    small = edited(good, tmp_path / "s.xlsx", lambda xml: size.sub(b'<dimension ref="A1"', xml))
    assert read_edition(small, "2024.xlsx") == read_edition(good, "2024.xlsx")


def test_files_that_are_not_workbooks_are_refused(tmp_path, monkeypatch):
    text = tmp_path / "text.xlsx"
    text.write_text("name,score", encoding="utf-8")
    archive = tmp_path / "archive.xlsx"
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("readme.txt", "hello")
    for path in (text, archive):
        with pytest.raises(WorkbookError, match="not an .xlsx workbook"):
            read_edition(path, "2024.xlsx")

    good = annex.write(tmp_path / "a.xlsx")
    monkeypatch.setattr(workbook, "MAX_UNPACKED_BYTES", 1000)
    with pytest.raises(WorkbookError, match="too large when unpacked"):
        read_edition(good, "2024.xlsx")
