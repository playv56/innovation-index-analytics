"""Small workbooks in the layout of the technical annex, with made-up contents."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

ECONOMIES = [f"X{chr(65 + i // 26)}{chr(65 + i % 26)}" for i in range(40)]
STRUCTURE = [
    ("", "Index", "Test index", "", ""),
    ("IN", "SubIndex", "Inputs", "", ""),
    ("OUT", "SubIndex", "Outputs", "", ""),
    ("IN.1", "Pillar", "First pillar", "", ""),
    ("IN.1.1", "SubPillar", "First group", "", ""),
    ("IN.1.1.1", "Indicator", "Bridges per river", "Crossings in use.", "Heron Institute, 2024"),
    ("IN.1.1.2", "Indicator", "Trains on time, %", "", "Heron Institute"),
    ("OUT.6", "Pillar", "Sixth pillar", "", ""),
    ("OUT.6.1", "SubPillar", "Second group", "", ""),
    ("OUT.6.1.1", "Indicator", "Kites sold", "", "Plover Survey"),
]


def write(
    path: Path,
    *,
    structure=STRUCTURE,
    economies=ECONOMIES,
    structure_headings=("NUM", "LEVEL", "NAME", "DESCRIPTION", "SOURCE"),
    data_headings=(
        "ISO3",
        "ECONOMY_NAME",
        "NUM",
        "NAME",
        "DATAYR",
        "VALUE_SCREEN",
        "SCORE",
        "RANK",
    ),
    sheets=("Index Structure", "Economies", "Data"),
    data_year=2023,
    change_row=lambda row: row,
) -> Path:
    """`change_row` may edit a data row (a dict of headings), or drop it by returning None."""
    book = Workbook()
    book.active.title = "Metadata"
    book.active.append(["About this workbook"])
    if "Index Structure" in sheets:
        sheet = book.create_sheet("Index Structure")
        sheet.append(structure_headings)
        for row in structure:
            sheet.append(row)
    if "Economies" in sheets:
        sheet = book.create_sheet("Economies")
        sheet.append(["ISO3", "ECONOMY_NAME", "INCOME", "REG_UN", "POP", "PPPGDP", "PPPPC"])
        for iso3 in economies:
            sheet.append([iso3, f"Land {iso3}", "HI", "Test region", 10, 20, 30])
    if "Data" in sheets:
        sheet = book.create_sheet("Data")
        sheet.append(data_headings)
        for number, _, name, *_ in structure:
            for position, iso3 in enumerate(economies):
                score = 100 - 100 * position / (len(economies) - 1)
                row = change_row(
                    {
                        "ISO3": iso3,
                        "ECONOMY_NAME": f"Land {iso3}",
                        "NUM": number,
                        "NAME": name,
                        "DATAYR": data_year,
                        "VALUE_SCREEN": 5 + score,
                        "SCORE": score,
                        "RANK": position + 1,
                    }
                )
                if row is not None:
                    sheet.append(list(row.values()))
    book.save(path)
    return path
