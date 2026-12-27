"""Read and check an edition workbook.

The layout is the one used by the technical annex of the Global Innovation Index: a sheet for the
index structure, one for the economies and one with a row per economy and index component.
"""

from __future__ import annotations

import math
import re
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass, replace
from itertools import islice
from pathlib import Path
from typing import BinaryIO

from openpyxl import Workbook, load_workbook

MAX_UNPACKED_BYTES = 300 * 1024 * 1024
MAX_ROWS = 200_000
MIN_ECONOMIES = 10
FIRST_YEAR, LAST_YEAR = 2000, 2100
DEMO_MARKER = "Fictional demo data"
UNREADABLE = "The file is not a readable .xlsx workbook."

INDEX, INPUTS, OUTPUTS = "INDEX", "IN", "OUT"
#: Level of a component and the label that a workbook uses for it.
LEVELS = {
    "index": "Index",
    "sub_index": "SubIndex",
    "pillar": "Pillar",
    "sub_pillar": "SubPillar",
    "indicator": "Indicator",
}
#: Each field lists the headings that different editions use for it.
STRUCTURE_COLUMNS = {
    "code": ("NUM", "INDNUM"),
    "name": ("NAME", "INDNAME"),
    "level": ("LEVEL", "INDICATORTYPE_2"),
    "description": ("DESCRIPTION",),
    "description_ar": ("DESCRIPTION_AR",),
    "source": ("SOURCE",),
}
ECONOMY_COLUMNS = {
    "iso3": ("ISO3",),
    "name": ("ECONOMY_NAME", "ECONOMY"),
    "income_group": ("INCOME",),
    "region": ("REG_UN", "REGIONUN"),
    "population": ("POP",),
    "gdp": ("PPPGDP",),
    "gdp_per_person": ("PPPPC",),
}
DATA_COLUMNS = {
    "iso3": ("ISO3",),
    "code": ("NUM", "INDNUM"),
    "data_year": ("DATAYR", "DATAYEAR"),
    "value": ("VALUE_SCREEN", "VALUE"),
    "score": ("SCORE",),
    "rank": ("RANK",),
}
OPTIONAL_COLUMNS = {
    "description", "description_ar", "source", "income_group", "region", "population", "gdp", "gdp_per_person",
}  # fmt: skip
INCOME_LABELS = {"HI": "High", "UM": "Upper middle", "LM": "Lower middle", "LI": "Low"}


class WorkbookError(ValueError):
    """The file cannot be used. The message is written for the person who uploaded it."""


@dataclass(frozen=True)
class Component:
    """A node of the index: the index itself, a sub-index, pillar, sub-pillar or indicator."""

    code: str
    parent: str | None
    level: str
    name: str
    description: str
    source: str
    description_ar: str = ""


@dataclass(frozen=True)
class Economy:
    iso3: str
    name: str
    region: str
    income_group: str
    population: float | None
    gdp: float | None
    gdp_per_person: float | None


@dataclass(frozen=True)
class Observation:
    code: str
    iso3: str
    score: float | None
    rank: int | None
    value: float | None
    data_year: int | None
    outdated: bool = False


@dataclass(frozen=True)
class Edition:
    year: int
    year_evidence: str
    components: list[Component]
    economies: list[Economy]
    observations: list[Observation]
    is_demo: bool = False


def normalize_code(raw: object) -> tuple[str, str | None]:
    """Turn a published number into (code, sub-index).

    "IN.4.1.1" and "4.1.1" are the same slot. The prefix, when there is one, says which
    sub-index the pillar feeds.
    """
    text = "" if raw is None else str(raw).strip().rstrip(".").upper()
    if text in ("", "0", INDEX):
        return INDEX, None
    if text in (INPUTS, OUTPUTS):
        return text, None
    match = re.fullmatch(r"(?:(IN|OUT)\.)?(\d+(?:\.\d+){0,2})", text)
    if not match:
        raise WorkbookError(f"'{raw}' is not a valid index number. Expected a form like 4.1.1.")
    return match[2], match[1]


def edition_year(file_name: str, stated: int | None) -> tuple[int, str]:
    """The year comes from the user or the file name. It is never guessed from the contents."""
    if stated is not None:
        year, evidence = stated, "entered at upload"
    else:
        years = {int(token) for token in re.findall(r"(?<!\d)20\d{2}(?!\d)", file_name)}
        if len(years) != 1:
            raise WorkbookError(
                "The file name must contain a single edition year, for example index_2026.xlsx."
            )
        year, evidence = years.pop(), f"file name '{file_name}'"
    if not FIRST_YEAR <= year <= LAST_YEAR:
        raise WorkbookError(f"{year} is not a plausible edition year.")
    return year, evidence


def read_edition(file: Path | BinaryIO, file_name: str, stated_year: int | None = None) -> Edition:
    year, evidence = edition_year(file_name, stated_year)
    return next(read_editions(file, [year], evidence))


def read_editions(file: Path | BinaryIO, years: list[int], evidence: str) -> Iterator[Edition]:
    """Several editions from one file, which is opened only once."""
    _check_container(file)
    try:
        book = load_workbook(file, read_only=True, data_only=True)
    except Exception as error:  # openpyxl raises many unrelated types for a damaged file
        raise WorkbookError(UNREADABLE) from error
    with closing(book):
        for year in years:
            yield _read_book(book, year, evidence)


def _read_book(book: Workbook, year: int, evidence: str) -> Edition:
    sheets = _sheets(book, year)
    missing = [
        label
        for key, label in (
            ("indexstructure", "Index Structure"),
            ("economies", "Economies"),
            ("data", "Data"),
        )
        if key not in sheets
    ]
    if missing:
        raise WorkbookError(f"The workbook has no sheet named {' or '.join(missing)}.")
    components = _read_components(sheets["indexstructure"])
    economies = _read_economies(sheets["economies"])
    observations = _read_observations(sheets["data"], year, components, economies)
    is_demo = "metadata" in sheets and any(
        DEMO_MARKER in str(cell) for row in islice(_rows(sheets["metadata"]), 5) for cell in row
    )
    return Edition(
        year=year,
        year_evidence=evidence,
        components=list(components.values()),
        economies=list(economies.values()),
        observations=_mark_outdated(observations, components),
        is_demo=is_demo,
    )


def _sheets(book: Workbook, year: int) -> dict[str, object]:
    """Sheets by name. One file can hold several editions, with the year in each sheet name."""
    return {
        re.sub(r"[^a-z]", "", title.lower()): book[title]
        for title in book.sheetnames
        if set(re.findall(r"(?<!\d)20\d{2}(?!\d)", title)) <= {str(year)}
    }


def _check_container(file: Path | BinaryIO) -> None:
    """Refuse files that are not workbooks, and archives that unpack to an unreasonable size."""
    try:
        with zipfile.ZipFile(file) as archive:
            entries = archive.infolist()
    except zipfile.BadZipFile as error:
        raise WorkbookError("The file is not an .xlsx workbook.") from error
    if "xl/workbook.xml" not in {entry.filename for entry in entries}:
        raise WorkbookError("The file is not an .xlsx workbook.")
    if sum(entry.file_size for entry in entries) > MAX_UNPACKED_BYTES:
        raise WorkbookError("The workbook is too large when unpacked.")


def _rows(sheet) -> Iterator[tuple]:
    """Rows are parsed while they are read, so a damaged sheet only shows up here."""
    try:
        # Some tools store a wrong sheet size, and openpyxl would stop reading there.
        sheet.reset_dimensions()
        yield from sheet.iter_rows(values_only=True)
    except Exception as error:
        raise WorkbookError(UNREADABLE) from error


def _records(sheet, columns: dict[str, tuple[str, ...]]) -> Iterator[dict[str, object]]:
    rows = _rows(sheet)
    headings = [str(cell or "").strip().upper() for cell in next(rows, ())]
    positions = {}
    for field, names in columns.items():
        position = next((headings.index(name) for name in names if name in headings), None)
        if position is None and field not in OPTIONAL_COLUMNS:
            raise WorkbookError(f"Sheet '{sheet.title}' has no column named {names[0]}.")
        positions[field] = position
    for number, row in enumerate(rows, start=2):
        if number > MAX_ROWS:
            raise WorkbookError(f"Sheet '{sheet.title}' has more than {MAX_ROWS:,} rows.")
        if any(cell is not None for cell in row):
            yield {
                field: row[position] if position is not None and position < len(row) else None
                for field, position in positions.items()
            }


def _read_components(sheet) -> dict[str, Component]:
    components: dict[str, Component] = {}
    for record in _records(sheet, STRUCTURE_COLUMNS):
        code, sub_index = normalize_code(record["code"])
        level = _level(code)
        stated = _text(record["level"])
        if re.sub(r"[^a-z]", "", stated.lower()) != LEVELS[level].lower():
            raise WorkbookError(f"{code} has the level '{stated}'. Expected {LEVELS[level]}.")
        if code in components:
            raise WorkbookError(f"{code} appears twice in the index structure.")
        name = _text(record["name"])
        if not name:
            raise WorkbookError(f"{code} has no name in the index structure.")
        components[code] = Component(
            code=code,
            parent=_parent(code, sub_index),
            level=level,
            name=name,
            description=_text(record["description"]),
            source=_text(record["source"]),
            description_ar=_text(record["description_ar"]),
        )
    if not any(component.level == "indicator" for component in components.values()):
        raise WorkbookError("The index structure lists no indicators.")
    for component in components.values():
        if component.parent is not None and component.parent not in components:
            raise WorkbookError(
                f"{component.code} belongs to {component.parent}, which is missing."
            )
    return components


def _level(code: str) -> str:
    """The number alone says where a component sits, and the stated level has to agree."""
    if code == INDEX:
        return "index"
    if code in (INPUTS, OUTPUTS):
        return "sub_index"
    return ("pillar", "sub_pillar", "indicator")[code.count(".")]


def _parent(code: str, sub_index: str | None) -> str | None:
    if code == INDEX:
        return None
    if code in (INPUTS, OUTPUTS):
        return INDEX
    if "." in code:
        return code.rsplit(".", 1)[0]
    # Older editions leave the prefix out. The first five pillars have always been the inputs.
    return sub_index or (INPUTS if int(code) <= 5 else OUTPUTS)


def _read_economies(sheet) -> dict[str, Economy]:
    economies: dict[str, Economy] = {}
    for record in _records(sheet, ECONOMY_COLUMNS):
        iso3 = _text(record["iso3"]).upper()
        if not re.fullmatch(r"[A-Z]{3}", iso3):
            raise WorkbookError(f"'{record['iso3']}' is not a three-letter economy code.")
        if iso3 in economies:
            raise WorkbookError(f"{iso3} appears twice in the list of economies.")
        income = _text(record["income_group"])
        economies[iso3] = Economy(
            iso3=iso3,
            name=_text(record["name"]) or iso3,
            region=_text(record["region"]),
            income_group=INCOME_LABELS.get(income, income),
            population=_number(record["population"]),
            gdp=_number(record["gdp"]),
            gdp_per_person=_number(record["gdp_per_person"]),
        )
    if len(economies) < MIN_ECONOMIES:
        raise WorkbookError(f"The workbook lists fewer than {MIN_ECONOMIES} economies.")
    return economies


def _read_observations(
    sheet, year: int, components: dict[str, Component], economies: dict[str, Economy]
) -> list[Observation]:
    observations = []
    seen = set()
    for record in _records(sheet, DATA_COLUMNS):
        code, _ = normalize_code(record["code"])
        iso3 = _text(record["iso3"]).upper()
        where = f"{code} for {iso3 or 'an unnamed economy'}"
        if code not in components:
            raise WorkbookError(f"The data has {where}, but the index structure has no {code}.")
        if iso3 not in economies:
            raise WorkbookError(f"The data has {where}, which is not in the list of economies.")
        if (code, iso3) in seen:
            raise WorkbookError(f"The data has two rows of {where}.")
        seen.add((code, iso3))
        score, rank, data_year = (_number(record[key]) for key in ("score", "rank", "data_year"))
        if score is not None and not 0 <= score <= 100:
            raise WorkbookError(
                f"The score of {where} is {score:g}. Scores run from 0 to 100, so this column "
                "may hold raw values."
            )
        if rank is not None and not 1 <= rank <= len(economies):
            raise WorkbookError(
                f"The rank of {where} is {rank:g}, but there are {len(economies)} economies."
            )
        if data_year is not None and data_year > year:
            raise WorkbookError(
                f"{where} uses data from {data_year:g}, which is later than the {year} edition. "
                "Check the edition year."
            )
        if score is None or rank is None:
            # Half a result cannot be compared, so it counts as missing.
            score = rank = None
        observations.append(
            Observation(
                code=code,
                iso3=iso3,
                score=score,
                rank=None if rank is None else int(rank),
                value=_number(record["value"]),
                data_year=None if data_year is None else int(data_year),
            )
        )
    if all(row.rank is None for row in observations):
        raise WorkbookError("The data sheet has no row with both a score and a rank.")
    return observations


def _mark_outdated(
    observations: list[Observation], components: dict[str, Component]
) -> list[Observation]:
    """Flag a result whose data year is older than the usual one for that indicator."""
    years: dict[str, Counter[int]] = defaultdict(Counter)
    for row in observations:
        if row.data_year is not None and components[row.code].level == "indicator":
            years[row.code][row.data_year] += 1
    usual = {code: counter.most_common(1)[0][0] for code, counter in years.items()}
    return [
        replace(row, outdated=True)
        if row.data_year is not None and row.data_year < usual.get(row.code, 0)
        else row
        for row in observations
    ]


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None
