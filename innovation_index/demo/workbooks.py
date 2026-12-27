"""Write demo editions in the workbook layout that the app reads."""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

from openpyxl import Workbook

from ..workbook import DEMO_MARKER, INDEX, INPUTS, LEVELS, OUTPUTS, Edition

_INCOME_CODES = {"High": "HI", "Upper middle": "UM", "Lower middle": "LM", "Low": "LI"}


def write_editions(editions: list[Edition], target: Path | BinaryIO) -> None:
    """One file, with the year added to the sheet names when it holds more than one edition."""
    book = Workbook(write_only=True)
    for edition in editions:
        _add_edition(book, edition, f" {edition.year}" if len(editions) > 1 else "")
    sheet = book.create_sheet("Metadata")
    sheet.append([DEMO_MARKER, "Every score, rank, value and source in this file is invented."])
    book.save(target)


def _add_edition(book: Workbook, edition: Edition, suffix: str) -> None:
    parents = {component.code: component.parent for component in edition.components}

    def number(code: str) -> str | None:
        if code == INDEX:
            return None
        if code in (INPUTS, OUTPUTS):
            return code
        return f"{parents[code.split('.')[0]]}.{code}"

    sheet = book.create_sheet(f"Index Structure{suffix}")
    sheet.append(["NUM", "NAME", "LEVEL", "DESCRIPTION", "SOURCE", "DESCRIPTION_AR"])
    for c in edition.components:
        sheet.append(
            [
                number(c.code),
                c.name,
                LEVELS[c.level],
                c.description or None,
                c.source or None,
                c.description_ar or None,
            ]
        )

    sheet = book.create_sheet(f"Economies{suffix}")
    sheet.append(["ISO3", "ECONOMY_NAME", "INCOME", "REG_UN", "POP", "PPPGDP", "PPPPC"])
    for e in edition.economies:
        sheet.append(
            [e.iso3, e.name, _INCOME_CODES[e.income_group], e.region]
            + [e.population, e.gdp, e.gdp_per_person]
        )

    names = {component.code: component.name for component in edition.components}
    economies = {economy.iso3: economy.name for economy in edition.economies}
    sheet = book.create_sheet(f"Data{suffix}")
    sheet.append(["ISO3", "ECONOMY_NAME", "NUM", "NAME", "DATAYR", "VALUE_SCREEN", "SCORE", "RANK"])
    for row in edition.observations:
        sheet.append(
            [row.iso3, economies[row.iso3], number(row.code), names[row.code]]
            + [row.data_year, row.value, row.score, row.rank]
        )
