"""Generate the demo figures and the events the engine has to find.

Everything follows from one seed. Raw values come from hidden development levels that drift from
year to year. Scores are the raw values rescaled to 0-100 inside each edition, and every
aggregate is computed from its children, so the numbers in a workbook always add up.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from random import Random

from ..crosswalk import Crosswalk, Merge, RecordedBreak
from ..identity import Listing, resolve
from ..scoring import Framework, competition_ranks
from ..workbook import INDEX, INPUTS, OUTPUTS, Component, Economy, Edition, Observation
from . import framework
from .arabic import INDICATORS as INDICATORS_AR
from .arabic import STRUCTURE as STRUCTURE_AR
from .economies import ECONOMIES, HOME, LATE_JOINERS, economy_codes

SEED = 24
FIRST_YEAR = 2021
YEARS = (2021, 2022, 2023, 2024, 2025)
#: Offered as a download, so the upload can be tried with an edition the app has never seen.
NEXT_YEAR = 2026
JOIN_YEAR = 2023

INCOME = {"H": "High", "U": "Upper middle", "M": "Lower middle", "L": "Low"}
_LEVEL = {"H": 0.95, "U": 0.2, "M": -0.5, "L": -1.2}
_MISSING = {"H": 0.02, "U": 0.05, "M": 0.09, "L": 0.14}
_EARLIEST = FIRST_YEAR - 4

#: Series that the source updates every second year. The other edition repeats the old data.
_BIENNIAL = {"logistics": 1, "online_government": 0, "clusters": 0}
#: The method behind these series changes in the given year, which reshuffles the economies.
_REDRAWN = {"operating_stability": 2023, "environment": 2025}
#: The unit of this series changes in the given year, which keeps the order of economies.
_REBASED = {"market_size": (2023, 0.45)}
#: Two published series that continue one another, with a change of method in between.
_CONTINUES = {"operating_stability": "political_stability"}

_OUTLIER = "Finland"
_HOME_LEVEL = 0.82
_HOME_PILLARS = {"1": 0.1, "2": 0.1, "3": 0.25, "4": 0.05, "5": -0.15, "6": -0.35, "7": -0.3}
_HOME_DRIFT = {"1": -0.01, "2": 0.02, "3": 0.04, "4": -0.03, "5": 0.05, "6": 0.04, "7": 0.035}


@dataclass(frozen=True)
class PlantedEvent:
    """Something the generator did on purpose, stated in terms of what the workbooks show."""

    kind: str
    title: str
    from_year: int
    to_year: int
    from_code: str | None = None
    to_code: str | None = None


@dataclass(frozen=True)
class _Schedule:
    every: int = 1
    phase: int = 0
    lag: int = 0

    def last_update(self, year: int) -> int:
        return year - (year - self.phase) % self.every


class World:
    def __init__(self, seed: int = SEED) -> None:
        self._seed = seed
        self.iso3 = economy_codes()
        self.home = self.iso3[HOME]
        self.economies = self._make_economies()
        self._latent = {spec.key: self._make_latent(spec) for spec in framework.SPECS}
        self._editions: dict[int, Edition] = {}
        self._schedules: dict[tuple[str, str], _Schedule] = {}

    # -- economies ---------------------------------------------------------------------------

    def _make_economies(self) -> dict[str, Economy]:
        random = Random(f"{self._seed}:economies")
        economies = {}
        self._level: dict[str, float] = {}
        self._income: dict[str, str] = {}
        for name, (iso3, income, region) in ECONOMIES.items():
            level = _LEVEL[income] + random.gauss(0, 0.32)
            if name == HOME:
                level = _HOME_LEVEL
            # Population in millions and output in billions, both as made up as the scores.
            population = round(math.exp(random.gauss(2.6, 0.9)), 1)
            per_person = round(24000 * math.exp(0.95 * level + random.gauss(0, 0.12)))
            self._level[name], self._income[name] = level, income
            economies[name] = Economy(
                iso3=iso3,
                name=name,
                region=region,
                income_group=INCOME[income],
                population=population,
                gdp=round(population * per_person / 1e3, 1),
                gdp_per_person=per_person,
            )
        return economies

    def members(self, year: int) -> list[str]:
        return [name for name in self.economies if year >= JOIN_YEAR or name not in LATE_JOINERS]

    # -- raw values --------------------------------------------------------------------------

    def _make_latent(self, spec: framework.Spec) -> dict[str, dict[int, float]]:
        """The hidden position of every economy on one series, year by year."""
        random = Random(f"{self._seed}:{spec.key}")
        pillar = self._pillar(spec.key)
        steady = spec.key == "university_quality"
        latent = {}
        for name, level in self._level.items():
            pillar_random = Random(f"{self._seed}:{name}:{pillar}")
            offset, drift = pillar_random.gauss(0, 0.3), pillar_random.gauss(0, 0.035)
            if name == HOME:
                offset, drift = _HOME_PILLARS[pillar], _HOME_DRIFT[pillar]
            if steady:
                drift = 0
            position = 0.85 * level + offset + random.gauss(0, 0.5)
            path = {}
            for year in range(_EARLIEST, NEXT_YEAR + 1):
                path[year] = position + drift * (year - FIRST_YEAR)
                position += random.gauss(0, 0.004 if steady else 0.065)
            if spec.key in _REDRAWN:
                shift = random.gauss(0, 1.0)
                for year in range(_REDRAWN[spec.key], NEXT_YEAR + 1):
                    path[year] = 0.35 * path[year] + shift
            latent[name] = path
        return latent

    @staticmethod
    def _pillar(key: str) -> str:
        for changes in (framework.FIRST_LAYOUT, framework.layout(NEXT_YEAR, FIRST_YEAR)):
            for sub_pillar, keys in changes.items():
                if key in keys:
                    return sub_pillar[0]
        # Series that come and go between the two layouts above.
        return {"research_staff": "5"}.get(key, "3")

    def _schedule(self, name: str, key: str) -> _Schedule:
        if (name, key) not in self._schedules:
            self._schedules[name, key] = self._make_schedule(name, key)
        return self._schedules[name, key]

    def _make_schedule(self, name: str, key: str) -> _Schedule:
        if key in _BIENNIAL:
            return _Schedule(every=2, phase=_BIENNIAL[key])
        if name == HOME:
            return {
                "women_degrees": _Schedule(lag=2),
                "rd_spending": _Schedule(every=2, phase=0),
            }.get(key, _Schedule())
        random = Random(f"{self._seed}:schedule:{name}:{key}")
        if random.random() < 0.05:
            return _Schedule(every=3, phase=random.randrange(3))
        return _Schedule()

    def _is_missing(self, name: str, key: str, year: int) -> bool:
        if name == HOME:
            return key == "microfinance" or (key == "test_scores" and year >= 2025)
        random = Random(f"{self._seed}:missing:{name}:{key}")
        return random.random() < _MISSING[self._income[name]]

    def _value(self, spec: framework.Spec, name: str, updated: int) -> float:
        share = 1 / (1 + math.exp(-self._latent[spec.key][name][updated]))
        if spec.lower_is_better:
            share = 1 - share
        if spec.log:
            value = spec.low * (spec.high / spec.low) ** share
        else:
            value = spec.low + (spec.high - spec.low) * share
        if spec.key in _REBASED:
            changed_in, factor = _REBASED[spec.key]
            value *= factor if updated >= changed_in else 1
        if spec.key == "university_quality":
            # One runaway leader squeezes every other score until 2025, when it falls back.
            value = 12 + (value - 12) * 0.45
            if name == _OUTLIER:
                value = 94 if updated < 2025 else 52
        return round(value, 4)

    # -- editions ----------------------------------------------------------------------------

    def edition(self, year: int) -> Edition:
        if year not in self._editions:
            self._editions[year] = self._make_edition(year)
        return self._editions[year]

    def _make_edition(self, year: int) -> Edition:
        members = self.members(year)
        codes = framework.codes(year, FIRST_YEAR)
        components = _components(codes, year)
        by_economy: dict[str, dict[str, float]] = {name: {} for name in members}
        observations = []
        for key, code in codes.items():
            spec = framework.SPEC_BY_KEY[key]
            values, data_years = {}, {}
            for name in members:
                if self._is_missing(name, key, year):
                    continue
                schedule = self._schedule(name, key)
                updated = schedule.last_update(year)
                values[name] = self._value(spec, name, updated)
                data_years[name] = updated - 1 - schedule.lag
            scores = _rescale(values, spec.lower_is_better)
            ranks = competition_ranks(scores)
            usual = max(sorted(set(data_years.values())), key=list(data_years.values()).count)
            for name in members:
                present = name in values
                if present:
                    by_economy[name][code] = scores[name]
                observations.append(
                    Observation(
                        code=code,
                        iso3=self.iso3[name],
                        score=scores.get(name),
                        rank=ranks.get(name),
                        value=values.get(name),
                        data_year=data_years.get(name),
                        outdated=present and data_years[name] < usual,
                    )
                )
        observations += self._aggregates(components, by_economy)
        return Edition(
            year=year,
            year_evidence=f"sheets of {year}",
            components=components,
            economies=[self.economies[name] for name in members],
            observations=observations,
            is_demo=True,
        )

    def _aggregates(
        self, components: list[Component], by_economy: dict[str, dict[str, float]]
    ) -> list[Observation]:
        tree = Framework({c.code: c.parent for c in components}, framework.WEIGHTS)
        totals = {name: tree.aggregate(scores) for name, scores in by_economy.items()}
        observations = []
        for component in components:
            if component.level == "indicator":
                continue
            code = component.code
            scores = {name: round(t[code], 4) for name, t in totals.items() if code in t}
            ranks = competition_ranks(scores)
            observations += [
                Observation(code, self.iso3[name], scores.get(name), ranks.get(name), None, None)
                for name in totals
            ]
        return observations

    # -- ground truth ------------------------------------------------------------------------

    def series_by_slot(self, years: tuple[int, ...] = YEARS) -> dict[tuple[int, str], str]:
        """The true series behind every published number."""
        return {
            (year, code): _CONTINUES.get(key, key)
            for year in years
            for key, code in framework.codes(year, FIRST_YEAR).items()
        }

    def crosswalk(self) -> Crosswalk:
        """What a maintainer would have written down after reading the notes of each edition.

        The other planted events are left out on purpose.
        """
        slots = {year: framework.codes(year, FIRST_YEAR) for year in YEARS}
        identities = {
            2023: {slots[2023]["operating_stability"]: "political_and_operational_stability"},
            2024: {slots[2024]["citations"]: "citable_documents_h_index"},
        }
        listings = [
            Listing(year, c.code, c.name, c.source)
            for year in YEARS
            for c in self.edition(year).components
            if c.level == "indicator"
        ]
        ids = resolve(listings, Crosswalk(identities=identities))

        def cid(year: int, key: str) -> str:
            return ids[(year, slots[year][key])].canonical_id

        return Crosswalk(
            identities=identities,
            breaks=[
                RecordedBreak(
                    canonical_id=cid(2023, "operating_stability"),
                    from_year=2022,
                    to_year=2023,
                    reason="The source replaced its scoring model and narrowed the scope to firms.",
                )
            ],
            merges=[
                Merge(
                    into=cid(2024, "all_domains"),
                    sources=(cid(2023, "generic_domains"), cid(2023, "country_domains")),
                    year=2024,
                    note="Generic and country-code domains are counted together from 2024.",
                )
            ],
        )

    def events(self) -> list[PlantedEvent]:
        slot = {year: framework.codes(year, FIRST_YEAR) for year in YEARS}

        def event(kind: str, year: int, before: str | None, after: str | None, title: str):
            return PlantedEvent(
                kind=kind,
                title=title,
                from_year=year - 1,
                to_year=year,
                from_code=slot[year - 1][before] if before else None,
                to_code=slot[year][after] if after else None,
            )

        return [
            event(
                "source_changed", 2022, "participation_official", "participation_panel",
                "Same name, different source",
            ),
            event(
                "recorded_break", 2023, "political_stability", "operating_stability",
                "Method change on record, with a new name",
            ),
            event("slot_reused", 2023, "credit_access", "startup_finance", "Number given to a new indicator"),
            event("renumbered", 2023, "research_staff", "research_staff", "Moved to another sub-pillar"),
            event("hidden_break", 2023, "market_size", "market_size", "Unit changed without notice"),
            PlantedEvent("field_changed", "Four economies join the index", 2022, 2023),
            event("merged", 2024, "generic_domains", "all_domains", "Two indicators merged into one"),
            event("merged", 2024, "country_domains", "all_domains", "Second half of the same merger"),
            event("renamed", 2024, "citations", "citations", "New name that needs a crosswalk entry"),
            event("lookalike", 2024, "ict_exports", "ict_imports", "Near-identical name, opposite meaning"),
            event("carried_over", 2024, "logistics", "logistics", "Source skipped a year"),
            event("hidden_break", 2025, "environment", "environment", "Method changed without notice"),
            event("new", 2025, None, "low_carbon", "New indicator, which pushes two others down"),
            event("renumbered", 2025, "green_certificates", "green_certificates", "Pushed down by a new indicator"),
            event("discontinued", 2025, "insolvency", None, "Dropped from the index"),
            event("renamed", 2025, "staff_training", "staff_training", "Name reworded slightly"),
            event("rescaled", 2025, "university_quality", "university_quality", "Score jumps, rank does not"),
            event("carried_over", 2025, "rd_spending", "rd_spending", "Home economy sent no new data"),
            event("no_data", 2025, "test_scores", "test_scores", "Home economy has no result"),
        ]  # fmt: skip

    def truth(self) -> list[dict]:
        return [asdict(event) for event in self.events()]


def sample_name(year: int) -> str:
    return f"demo_index_{year}.xlsx"


def _rescale(values: dict[str, float], lower_is_better: bool) -> dict[str, float]:
    low, high = min(values.values()), max(values.values())
    scores = {name: (value - low) / (high - low) * 100 for name, value in values.items()}
    return {
        name: round(100 - score if lower_is_better else score, 4) for name, score in scores.items()
    }


def _components(codes: dict[str, str], year: int) -> list[Component]:
    components = [
        Component(code, parent, level, name, description, "", STRUCTURE_AR[code])
        for code, parent, level, name, description in (
            (INDEX, None, "index", "Global Innovation Index", "Mean of inputs and outputs."),
            (INPUTS, INDEX, "sub_index", "Innovation Input Sub-Index", "Mean of pillars 1 to 5."),
            (
                OUTPUTS,
                INDEX,
                "sub_index",
                "Innovation Output Sub-Index",
                "Mean of pillars 6 and 7.",
            ),
        )
    ]
    for code, name in framework.PILLARS.items():
        parent = INPUTS if int(code) <= 5 else OUTPUTS
        components.append(Component(code, parent, "pillar", name, "", "", STRUCTURE_AR[code]))
        for sub_code, sub_name in framework.SUB_PILLARS.items():
            if not sub_code.startswith(f"{code}."):
                continue
            components.append(
                Component(sub_code, code, "sub_pillar", sub_name, "", "", STRUCTURE_AR[sub_code])
            )
            for key, indicator_code in codes.items():
                if indicator_code.startswith(f"{sub_code}."):
                    spec = framework.SPEC_BY_KEY[key]
                    components.append(
                        Component(
                            indicator_code,
                            sub_code,
                            "indicator",
                            framework.published_name(key, year),
                            spec.description,
                            framework.SOURCES[spec.source],
                            INDICATORS_AR[key],
                        )
                    )
    return components
