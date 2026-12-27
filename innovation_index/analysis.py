"""Read-only view of the stored editions. Every screen gets its verdicts from `compare`."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from functools import cached_property

from .breaks import Examination, examine
from .comparison import (
    DISCONTINUED,
    MERGED,
    NEW,
    SLOT_REUSED,
    SOURCE_CHANGED,
    Note,
    Reading,
    Step,
    Verdict,
    judge,
    outdated_note,
)
from .config import Profile
from .crosswalk import Crosswalk
from .identity import clean_name
from .scoring import Framework
from .store import Store, Table
from .workbook import Component, Economy

CONTINUES = "continues"
RECORDED_BREAK = "recorded_break"
SUSPECTED_BREAK = "suspected_break"
# States of a point in the history of an indicator.
RESULT, NO_RESULT, ABSENT = "result", "no_data", "absent"


class UnknownError(LookupError):
    """The request names an edition, economy or indicator that is not stored."""


@dataclass(frozen=True)
class ComparisonRow:
    canonical_id: str
    #: Number and name in the later edition, or in the earlier one if it was discontinued.
    code: str
    name: str
    base: Reading | None
    target: Reading | None
    verdict: Verdict


@dataclass(frozen=True)
class HistoryPoint:
    year: int
    #: RESULT, NO_RESULT or ABSENT
    state: str
    reading: Reading | None
    #: How this point follows the previous edition that lists the indicator.
    link: str | None
    notes: tuple[Note, ...]


class Analysis:
    def __init__(
        self, store: Store, crosswalk: Crosswalk, profile: Profile, threshold: int
    ) -> None:
        self.store = store
        self.crosswalk = crosswalk
        self.profile = profile
        self.threshold = threshold
        self._readings: dict[str, dict[tuple[int, str], Reading]] = {}
        self._components: dict[int, dict[str, Component]] = {}
        self._published: dict[int, tuple[Table[float], Table[int]]] = {}

    # -- lookups -----------------------------------------------------------------------------

    @cached_property
    def years(self) -> list[int]:
        return self.store.years()

    @cached_property
    def _economies(self) -> dict[int, dict[str, Economy]]:
        return {year: {e.iso3: e for e in self.store.economies(year)} for year in self.years}

    def economies(self, year: int) -> dict[str, Economy]:
        return self._economies[year]

    def economy(self, iso3: str) -> Economy:
        """The latest entry for an economy, whichever edition that is in."""
        for year in reversed(self.years):
            if iso3 in self._economies[year]:
                return self._economies[year][iso3]
        raise UnknownError(f"There is no economy with the code {iso3}.")

    @property
    def home(self) -> str:
        latest = self._economies[self.years[-1]]
        chosen = self.profile.home_economy
        return chosen if chosen in latest else next(iter(latest))

    def components(self, year: int) -> dict[str, Component]:
        if year not in self._components:
            self._components[year] = {c.code: c for c in self.store.components(year)}
        return self._components[year]

    def scores(self, year: int) -> Table[float]:
        """Published scores as {component code: {economy: score}}."""
        return self._figures(year)[0]

    def ranks(self, year: int) -> Table[int]:
        return self._figures(year)[1]

    def _figures(self, year: int) -> tuple[Table[float], Table[int]]:
        if year not in self._published:
            self._published[year] = self.store.published(year)
        return self._published[year]

    def framework(self, year: int) -> Framework:
        parents = {code: c.parent for code, c in self.components(year).items()}
        return Framework(parents, self.profile.weights)

    def indicator_scores(self, year: int, iso3: str) -> dict[str, float]:
        return {
            code: scores[iso3]
            for code, scores in self.scores(year).items()
            if self.components(year)[code].level == "indicator" and iso3 in scores
        }

    @cached_property
    def slots(self) -> dict[str, dict[int, str]]:
        """{canonical id: {year: published number}}"""
        slots: dict[str, dict[int, str]] = defaultdict(dict)
        for (year, code), resolution in self.store.identities().items():
            slots[resolution.canonical_id][year] = code
        return dict(slots)

    def readings(self, iso3: str) -> dict[tuple[int, str], Reading]:
        if iso3 not in self._readings:
            self.economy(iso3)
            self._readings[iso3] = {(r.year, r.canonical_id): r for r in self.store.readings(iso3)}
        return self._readings[iso3]

    # -- breaks ------------------------------------------------------------------------------

    @cached_property
    def examinations(self) -> dict[tuple[str, int, int], Examination]:
        """The break test for every step between consecutive editions of every indicator."""
        data = self.store.ranks_and_values()
        return {
            (cid, before, after): examine(
                data.get(cid, {}).get(before, {}), data.get(cid, {}).get(after, {})
            )
            for cid, slots in self.slots.items()
            for before, after in _pairs(sorted(slots))
        }

    @cached_property
    def _steps(self) -> dict[str, list[Step]]:
        steps: dict[str, list[Step]] = defaultdict(list)
        for (cid, before, after), examination in self.examinations.items():
            steps[cid].append(self._step(cid, before, after, examination))
        return dict(steps)

    def _step(self, cid: str, before: int, after: int, examination: Examination) -> Step:
        recorded = self.crosswalk.recorded_break(cid, before, after)
        if recorded is not None:
            return Step(before, after, RECORDED_BREAK, recorded)
        if examination.suspicious and not self.crosswalk.is_cleared(cid, before, after):
            return Step(before, after, SUSPECTED_BREAK, " ".join(examination.reasons))
        return Step(before, after, CONTINUES)

    def steps(self, cid: str, base_year: int, target_year: int) -> list[Step]:
        """Every step inside the span, so a break in the middle is not skipped over."""
        return [
            step
            for step in self._steps.get(cid, [])
            if base_year <= step.from_year and step.to_year <= target_year
        ]

    # -- comparison --------------------------------------------------------------------------

    def compare(self, iso3: str, base_year: int, target_year: int) -> list[ComparisonRow]:
        self._check_years(base_year, target_year)
        readings = self.readings(iso3)
        rows = []
        for cid, slots in self.slots.items():
            if base_year not in slots and target_year not in slots:
                continue
            base, target = readings.get((base_year, cid)), readings.get((target_year, cid))
            shown = target or base
            if shown is None:
                # The indicator is listed, but this economy is not part of either edition.
                continue
            if base_year in slots and target_year in slots:
                if base is None or target is None:
                    base = base or _absent(shown, base_year, slots[base_year])
                    target = target or _absent(shown, target_year, slots[target_year])
                steps = self.steps(cid, base_year, target_year)
                verdict = judge(base, target, steps, self.threshold)
            elif target_year in slots:
                verdict = Verdict(NEW, tuple(self._arrival_notes(cid, base_year, target_year)))
            else:
                verdict = Verdict(
                    DISCONTINUED, tuple(self._exit_notes(cid, base_year, target_year))
                )
            rows.append(ComparisonRow(cid, shown.code, shown.name, base, target, verdict))
        return sorted(rows, key=lambda row: (code_key(row.code), row.target is None))

    def _check_years(self, base_year: int, target_year: int) -> None:
        for year in (base_year, target_year):
            if year not in self.years:
                raise UnknownError(f"There is no {year} edition.")
        if base_year >= target_year:
            raise ValueError("The first edition must be earlier than the second one.")

    def _arrival_notes(self, cid: str, base_year: int, target_year: int) -> list[Note]:
        notes = self._merge_notes(cid, base_year, target_year)
        code = self.slots[cid][target_year]
        previous = self.tenant(base_year, code)
        twin = self.twin(cid, target_year, base_year)
        if twin:
            source = self.listing(twin, base_year).source
            notes.append(
                Note(
                    SOURCE_CHANGED,
                    f"In {base_year} an indicator with this name came from another source, "
                    f"{source}. The two are kept apart until someone confirms that they match.",
                )
            )
        elif previous is not None and previous != cid:
            name = self.components(base_year)[code].name
            notes.append(
                Note(SLOT_REUSED, f'In {base_year} the number {code} belonged to "{name}".')
            )
        return notes

    def _exit_notes(self, cid: str, base_year: int, target_year: int) -> list[Note]:
        notes = self._merge_notes(cid, base_year, target_year)
        twin = self.twin(cid, base_year, target_year)
        if twin:
            source = self.listing(twin, target_year).source
            notes.append(
                Note(
                    SOURCE_CHANGED, f"In {target_year} this name appears with the source {source}."
                )
            )
        return notes

    def twin(self, cid: str, year: int, other_year: int) -> str | None:
        """Another series with the same name in an edition that does not have this one."""
        name = clean_name(self.listing(cid, year).name)
        for other, slots in self.slots.items():
            if other != cid and other_year in slots and year not in slots:
                if clean_name(self.listing(other, other_year).name) == name:
                    return other
        return None

    def listing(self, cid: str, year: int) -> Component:
        return self.components(year)[self.slots[cid][year]]

    def _merge_notes(self, cid: str, base_year: int, target_year: int) -> list[Note]:
        notes = []
        for merge in self.crosswalk.merges:
            if not base_year < merge.year <= target_year:
                continue
            if cid == merge.into:
                parts = " and ".join(f'"{self.name(source)}"' for source in merge.sources)
                notes.append(Note(MERGED, f"Replaces {parts}. {merge.note}"))
            elif cid in merge.sources:
                notes.append(Note(MERGED, f'Merged into "{self.name(merge.into)}". {merge.note}'))
        return notes

    def tenant(self, year: int, code: str) -> str | None:
        """The indicator that holds a published number in one edition."""
        return next((cid for cid, slots in self.slots.items() if slots.get(year) == code), None)

    def name(self, cid: str) -> str:
        slots = self.slots.get(cid)
        if not slots:
            return cid
        year = max(slots)
        return self.components(year)[slots[year]].name

    # -- history -----------------------------------------------------------------------------

    def history(self, iso3: str, cid: str) -> list[HistoryPoint]:
        """One point per stored edition, with the reason for every gap and break."""
        if cid not in self.slots:
            raise UnknownError(f"There is no indicator with the id {cid}.")
        readings = self.readings(iso3)
        arriving = {step.to_year: step for step in self._steps.get(cid, [])}
        points = []
        for year in self.years:
            if year not in self.slots[cid]:
                points.append(HistoryPoint(year, ABSENT, None, None, ()))
                continue
            reading = readings.get((year, cid))
            step = arriving.get(year)
            before = readings.get((step.from_year, cid)) if step else None
            notes: tuple[Note, ...] = ()
            if before and reading:
                notes = judge(before, reading, [step], self.threshold).notes
            elif reading and reading.outdated:
                notes = (outdated_note(reading),)
            points.append(
                HistoryPoint(
                    year,
                    RESULT if reading and reading.has_result else NO_RESULT,
                    reading,
                    step.link if step else None,
                    notes,
                )
            )
        return points


def code_key(code: str) -> tuple[int, ...]:
    return tuple(int(part) for part in code.split(".")) if code[0].isdigit() else (0,)


def _pairs(items: list[int]) -> list[tuple[int, int]]:
    return list(zip(items, items[1:], strict=False))


def _absent(like: Reading, year: int, code: str) -> Reading:
    """Stands in for an economy that was not part of an edition."""
    return replace(
        like,
        year=year,
        code=code,
        score=None,
        rank=None,
        value=None,
        data_year=None,
        outdated=False,
    )
