"""SQLite storage. It holds what the workbooks say, plus the id worked out for each indicator."""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import astuple, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TypeVar

from .comparison import Reading
from .identity import Listing, Resolution
from .workbook import Component, Economy, Edition

T = TypeVar("T")
#: Fact that names the rules behind the stored ids. It is missing while ids are out of date, so an
#: interrupted upload is finished at the next start.
IDENTITY_RULES = "identity_rules"

#: {component code: {economy: figure}}
Table = dict[str, dict[str, T]]

SCHEMA = """
CREATE TABLE IF NOT EXISTS editions (
    year          INTEGER PRIMARY KEY,
    source_file   TEXT NOT NULL,
    year_evidence TEXT NOT NULL,
    is_demo       INTEGER NOT NULL,
    loaded_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS components (
    year         INTEGER NOT NULL REFERENCES editions (year) ON DELETE CASCADE,
    code         TEXT NOT NULL,
    parent       TEXT,
    level        TEXT NOT NULL,
    name         TEXT NOT NULL,
    description  TEXT NOT NULL,
    source       TEXT NOT NULL,
    description_ar TEXT NOT NULL,
    ranked       INTEGER NOT NULL,
    canonical_id TEXT,
    method       TEXT,
    matched_name TEXT,
    similarity   REAL,
    PRIMARY KEY (year, code)
);
CREATE INDEX IF NOT EXISTS components_by_id ON components (canonical_id);
CREATE TABLE IF NOT EXISTS economies (
    year           INTEGER NOT NULL REFERENCES editions (year) ON DELETE CASCADE,
    iso3           TEXT NOT NULL,
    name           TEXT NOT NULL,
    region         TEXT NOT NULL,
    income_group   TEXT NOT NULL,
    population     REAL,
    gdp            REAL,
    gdp_per_person REAL,
    PRIMARY KEY (year, iso3)
);
CREATE TABLE IF NOT EXISTS observations (
    year      INTEGER NOT NULL REFERENCES editions (year) ON DELETE CASCADE,
    code      TEXT NOT NULL,
    iso3      TEXT NOT NULL,
    score     REAL,
    rank      INTEGER,
    value     REAL,
    data_year INTEGER,
    outdated  INTEGER NOT NULL,
    PRIMARY KEY (year, code, iso3)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS observations_by_economy ON observations (iso3, year);
CREATE TABLE IF NOT EXISTS facts (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


@dataclass(frozen=True)
class EditionInfo:
    year: int
    source_file: str
    year_evidence: str
    is_demo: bool
    loaded_at: str
    economies: int
    indicators: int


@dataclass(frozen=True)
class Result:
    """One economy's row for one component of one edition."""

    iso3: str
    score: float | None
    rank: int | None
    value: float | None
    data_year: int | None


class Store:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    # -- writing -----------------------------------------------------------------------------

    def replace_edition(self, edition: Edition, source_file: str) -> None:
        with self._connect() as db:
            self._remove(db, edition.year)
            db.execute(
                "INSERT INTO editions VALUES (?, ?, ?, ?, ?)",
                (
                    edition.year,
                    source_file,
                    edition.year_evidence,
                    edition.is_demo,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
            ranked = Counter(o.code for o in edition.observations if o.rank is not None)
            db.executemany(
                "INSERT INTO components "
                "(year, code, parent, level, name, description, source, description_ar, ranked) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(edition.year, *astuple(c), ranked[c.code]) for c in edition.components],
            )
            db.executemany(
                "INSERT INTO economies VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(edition.year, *astuple(economy)) for economy in edition.economies],
            )
            db.executemany(
                "INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        edition.year,
                        o.code,
                        o.iso3,
                        o.score,
                        o.rank,
                        o.value,
                        o.data_year,
                        o.outdated,
                    )
                    for o in edition.observations
                ],
            )

    def delete_edition(self, year: int) -> None:
        with self._connect() as db:
            self._remove(db, year)

    @staticmethod
    def _remove(db: sqlite3.Connection, year: int) -> None:
        db.execute("DELETE FROM editions WHERE year = ?", (year,))
        db.execute("DELETE FROM facts WHERE key = ?", (IDENTITY_RULES,))

    def clear(self) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM editions")
            db.execute("DELETE FROM facts")

    def set_identities(self, resolutions: Mapping[tuple[int, str], Resolution]) -> None:
        with self._connect() as db:
            db.executemany(
                "UPDATE components SET canonical_id = ?, method = ?, matched_name = ?, "
                "similarity = ? WHERE year = ? AND code = ?",
                [
                    (r.canonical_id, r.method, r.matched_name, r.similarity, year, code)
                    for (year, code), r in resolutions.items()
                ],
            )

    def set_fact(self, key: str, value: str) -> None:
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO facts VALUES (?, ?)", (key, value))

    # -- reading -----------------------------------------------------------------------------

    def fact(self, key: str) -> str | None:
        rows = self._query("SELECT value FROM facts WHERE key = ?", key)
        return rows[0]["value"] if rows else None

    def years(self) -> list[int]:
        return [row["year"] for row in self._query("SELECT year FROM editions ORDER BY year")]

    def editions(self) -> list[EditionInfo]:
        rows = self._query(
            "SELECT *, (SELECT COUNT(*) FROM economies e WHERE e.year = editions.year) AS economies,"
            " (SELECT COUNT(*) FROM components c WHERE c.year = editions.year "
            "  AND c.level = 'indicator') AS indicators FROM editions ORDER BY year"
        )
        return [EditionInfo(**{**row, "is_demo": bool(row["is_demo"])}) for row in map(dict, rows)]

    def economies(self, year: int) -> list[Economy]:
        rows = self._query(
            "SELECT iso3, name, region, income_group, population, gdp, gdp_per_person "
            "FROM economies WHERE year = ? ORDER BY name",
            year,
        )
        return [Economy(**dict(row)) for row in rows]

    def components(self, year: int) -> list[Component]:
        rows = self._query(
            "SELECT code, parent, level, name, description, source, description_ar "
            "FROM components WHERE year = ? ORDER BY rowid",
            year,
        )
        return [Component(**dict(row)) for row in rows]

    def listings(self) -> list[Listing]:
        rows = self._query(
            "SELECT year, code, name, source FROM components WHERE level = 'indicator'"
        )
        return [Listing(**dict(row)) for row in rows]

    def identities(self) -> dict[tuple[int, str], Resolution]:
        rows = self._query(
            "SELECT year, code, canonical_id, method, matched_name, similarity "
            "FROM components WHERE level = 'indicator' ORDER BY year, rowid"
        )
        return {
            (r["year"], r["code"]): Resolution(
                r["canonical_id"], r["method"], r["matched_name"], r["similarity"]
            )
            for r in rows
        }

    def readings(self, iso3: str) -> list[Reading]:
        """Every indicator result of one economy, over all editions."""
        rows = self._query(
            """
            SELECT o.year, o.code, c.canonical_id, c.name, c.source, o.score, o.rank,
                   c.ranked, o.value, o.data_year, o.outdated
            FROM observations o
            JOIN components c ON c.year = o.year AND c.code = o.code
            WHERE o.iso3 = ? AND c.level = 'indicator'
            ORDER BY o.year, c.rowid
            """,
            iso3,
        )
        return [Reading(**{**row, "outdated": bool(row["outdated"])}) for row in map(dict, rows)]

    def results(self, year: int, code: str) -> list[Result]:
        """All economies for one component, best rank first and missing results last."""
        rows = self._query(
            "SELECT iso3, score, rank, value, data_year FROM observations "
            "WHERE year = ? AND code = ? ORDER BY rank IS NULL, rank, iso3",
            year,
            code,
        )
        return [Result(**dict(row)) for row in rows]

    def published(self, year: int) -> tuple[Table[float], Table[int]]:
        """Scores and ranks of an edition."""
        scores: Table[float] = {}
        ranks: Table[int] = {}
        for row in self._query(
            "SELECT code, iso3, score, rank FROM observations "
            "WHERE year = ? AND score IS NOT NULL AND rank IS NOT NULL",
            year,
        ):
            scores.setdefault(row["code"], {})[row["iso3"]] = row["score"]
            ranks.setdefault(row["code"], {})[row["iso3"]] = row["rank"]
        return scores, ranks

    def cells(self, year: int) -> dict[tuple[str, str], tuple]:
        """The full contents of an edition, used to compare a re-uploaded file with the store."""
        rows = self._query(
            "SELECT code, iso3, score, rank, value, data_year FROM observations WHERE year = ?",
            year,
        )
        return {(r["code"], r["iso3"]): tuple(r)[2:] for r in rows}

    def ranks_and_values(self) -> dict[str, dict[int, dict[str, tuple[int, float]]]]:
        """{canonical id: {year: {economy: (rank, raw value)}}} for the break test."""
        result: dict[str, dict[int, dict[str, tuple[int, float]]]] = {}
        for row in self._query(
            """
            SELECT c.canonical_id, o.year, o.iso3, o.rank, COALESCE(o.value, o.score) AS value
            FROM observations o JOIN components c ON c.year = o.year AND c.code = o.code
            WHERE c.level = 'indicator' AND o.rank IS NOT NULL
              AND COALESCE(o.value, o.score) IS NOT NULL
            """
        ):
            result.setdefault(row["canonical_id"], {}).setdefault(row["year"], {})[row["iso3"]] = (
                row["rank"],
                row["value"],
            )
        return result

    def _query(self, sql: str, *parameters: object) -> list[sqlite3.Row]:
        with self._connect() as db:
            return db.execute(sql, parameters).fetchall()
