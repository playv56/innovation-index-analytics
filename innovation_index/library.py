"""Everything that changes stored data: loading editions, ids and the demo."""

from __future__ import annotations

import logging
import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import BinaryIO

from .analysis import Analysis
from .config import DEMO_WORKBOOK, Profile, Settings
from .crosswalk import Crosswalk
from .identity import MASS_NEW_SHARE, RULES_VERSION, resolve
from .store import IDENTITY_RULES, Store
from .workbook import Edition, read_edition, read_editions

logger = logging.getLogger(__name__)

#: Below this share of common economies, a workbook describes another world than the stored one.
MIN_SHARED_ECONOMIES = 0.5


class IntegrityError(RuntimeError):
    pass


class DifferentDataError(Exception):
    """The upload has little in common with the stored editions, so the user has to confirm."""


class LibraryError(ValueError):
    pass


@dataclass(frozen=True)
class IngestReport:
    year: int
    year_evidence: str
    replaced: bool
    #: Cells that differ from the stored copy when the year was already there.
    changed_cells: int | None
    economies: int
    indicators: int
    by_method: dict[str, int]
    new_indicators: list[str]
    too_many_new: bool


class Library:
    """Owns the data folder. Reads go through `analysis`, which is rebuilt after every change."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.store = Store(settings.database)
        self._lock = threading.Lock()

    @cached_property
    def analysis(self) -> Analysis:
        return Analysis(
            store=self.store,
            crosswalk=Crosswalk.load(self.settings.crosswalk),
            profile=Profile.load(self.settings.profile),
            threshold=self.settings.rank_threshold,
        )

    @contextmanager
    def reading(self) -> Iterator[Analysis]:
        """The analysis, with uploads and other changes held back until the reader is done."""
        with self._lock:
            yield self.analysis

    def _changed(self) -> None:
        self.__dict__.pop("analysis", None)

    # -- start-up ----------------------------------------------------------------------------

    def open(self) -> None:
        """Build the demo if there is no data, then check the stored ids and the edited files."""
        if not self.store.years() or self.store.fact("demo_unfinished"):
            self.build_demo()
        crosswalk = Crosswalk.load(self.settings.crosswalk)
        if self.store.fact(IDENTITY_RULES) != _rules(crosswalk):
            logger.info("Working out the indicator ids again")
            self._assign_ids(crosswalk)
        self.verify_ids(crosswalk)
        Profile.load(self.settings.profile)

    def verify_ids(self, crosswalk: Crosswalk) -> None:
        """Recompute every id. A difference means that someone edited the database by hand."""
        expected = resolve(self.store.listings(), crosswalk)
        stored = self.store.identities()
        drifted = [
            f"{year} {code}: stored '{stored[(year, code)].canonical_id}', "
            f"expected '{resolution.canonical_id}'"
            for (year, code), resolution in expected.items()
            if stored[(year, code)].canonical_id != resolution.canonical_id
        ]
        if drifted:
            raise IntegrityError(
                f"{len(drifted)} stored indicator ids do not match the crosswalk and the name "
                "rules. Ids must come from the resolver, never from a manual edit.\n"
                + "\n".join(drifted[:20])
            )

    def _assign_ids(self, crosswalk: Crosswalk) -> None:
        self.store.set_identities(resolve(self.store.listings(), crosswalk))
        self.store.set_fact(IDENTITY_RULES, _rules(crosswalk))
        self._changed()

    # -- editions ----------------------------------------------------------------------------

    def ingest(
        self,
        file: Path | BinaryIO,
        file_name: str,
        year: int | None = None,
        replace_all: bool = False,
    ) -> IngestReport:
        return self._store(read_edition(file, file_name, year), file_name, replace_all)

    def _store(self, edition: Edition, file_name: str, replace_all: bool = False) -> IngestReport:
        with self._lock:
            stored_years = self.store.years()
            if stored_years and not self._same_world({e.iso3 for e in edition.economies}):
                if not replace_all:
                    raise DifferentDataError
                self._start_over()
                stored_years = []

            changed_cells = None
            if edition.year in stored_years:
                before = self.store.cells(edition.year)
                after = {
                    (o.code, o.iso3): (o.score, o.rank, o.value, o.data_year)
                    for o in edition.observations
                }
                changed_cells = sum(
                    before.get(key) != after.get(key) for key in before.keys() | after.keys()
                )
            self.store.replace_edition(edition, file_name)
            self._assign_ids(Crosswalk.load(self.settings.crosswalk))
            identities = {
                code: r for (y, code), r in self.store.identities().items() if y == edition.year
            }
            is_first = self.store.years()[0] == edition.year

        by_method = {"crosswalk": 0, "exact": 0, "similar": 0, "new": 0}
        for resolution in identities.values():
            by_method[resolution.method] += 1
        names = {component.code: component.name for component in edition.components}
        return IngestReport(
            year=edition.year,
            year_evidence=edition.year_evidence,
            replaced=edition.year in stored_years,
            changed_cells=changed_cells,
            economies=len(edition.economies),
            indicators=len(identities),
            by_method=by_method,
            new_indicators=[
                f"{code} {names[code]}"
                for code, resolution in identities.items()
                if resolution.method == "new" and not is_first
            ],
            too_many_new=not is_first and by_method["new"] > MASS_NEW_SHARE * len(identities),
        )

    def _same_world(self, incoming: set[str]) -> bool:
        stored = {economy.iso3 for economy in self.store.economies(self.store.years()[-1])}
        return len(stored & incoming) >= MIN_SHARED_ECONOMIES * min(len(stored), len(incoming))

    def _start_over(self) -> None:
        """Remove all editions and set aside the files that described them."""
        self.store.clear()
        for path in (self.settings.crosswalk, self.settings.profile):
            if path.exists():
                path.replace(path.with_suffix(".previous.json"))
        self._changed()

    def delete_edition(self, year: int) -> None:
        with self._lock:
            years = self.store.years()
            if year not in years:
                raise LibraryError(f"There is no {year} edition.")
            if len(years) == 1:
                raise LibraryError("The last edition cannot be deleted. Upload another one first.")
            self.store.delete_edition(year)
            self._assign_ids(Crosswalk.load(self.settings.crosswalk))

    # -- demo --------------------------------------------------------------------------------

    def build_demo(self) -> None:
        """Write the demo workbook and load it through the same path as an upload."""
        from .demo import framework
        from .demo.economies import PEER_GROUPS
        from .demo.workbooks import write_editions
        from .demo.world import YEARS, World

        self._start_over()
        self.store.set_fact("demo_unfinished", "yes")
        world = World()
        world.crosswalk().save(self.settings.crosswalk)
        Profile(
            index_name="Global Innovation Index",
            home_economy=world.home,
            peer_groups={
                name: [world.iso3[member] for member in members]
                for name, members in PEER_GROUPS.items()
            },
            weights=framework.WEIGHTS,
        ).save(self.settings.profile)
        logger.info("Writing %s", self.settings.demo_workbook)
        write_editions([world.edition(year) for year in YEARS], self.settings.demo_workbook)
        evidence = f"sheet names of '{DEMO_WORKBOOK}'"
        for edition in read_editions(self.settings.demo_workbook, list(YEARS), evidence):
            logger.info("Loading the %s edition", edition.year)
            self._store(edition, DEMO_WORKBOOK)
        self.store.set_fact("demo_unfinished", "")
        self.settings.demo_folder.mkdir(exist_ok=True)
        for path in self._demo_files():
            shutil.copyfile(path, self.settings.demo_folder / path.name)

    def reset(self) -> None:
        """Bring the demo back from the copy made when it was built, which takes a moment only."""
        copies = [self.settings.demo_folder / path.name for path in self._demo_files()]
        if not all(copy.exists() for copy in copies):
            self.build_demo()
            return
        with self._lock:
            self._start_over()
            for copy, path in zip(copies, self._demo_files(), strict=True):
                shutil.copyfile(copy, path)

    def _demo_files(self) -> tuple[Path, ...]:
        return self.settings.crosswalk, self.settings.profile, self.settings.database


def _rules(crosswalk: Crosswalk) -> str:
    return f"{RULES_VERSION}:{crosswalk.fingerprint()}"
