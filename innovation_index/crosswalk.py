"""The hand-kept record of what a workbook cannot say about its own indicators.

It holds exceptions only. An indicator that keeps its name and source needs no entry.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import DataFileError, write_json

ID_PATTERN = re.compile(r"^[a-z0-9_]+$")
DECISIONS = ("break", "continue")


class CrosswalkError(DataFileError):
    pass


@dataclass(frozen=True)
class RecordedBreak:
    """The method changed between two editions, so results on either side do not compare."""

    canonical_id: str
    from_year: int
    to_year: int
    reason: str


@dataclass(frozen=True)
class Merge:
    """Several indicators were replaced by one. The new one starts without a history."""

    into: str
    sources: tuple[str, ...]
    year: int
    note: str


@dataclass(frozen=True)
class Review:
    """A person looked at a suspected break and decided."""

    canonical_id: str
    from_year: int
    to_year: int
    decision: str
    decided_on: str = ""


@dataclass
class Crosswalk:
    identities: dict[int, dict[str, str]] = field(default_factory=dict)
    breaks: list[RecordedBreak] = field(default_factory=list)
    merges: list[Merge] = field(default_factory=list)
    reviews: list[Review] = field(default_factory=list)

    def __post_init__(self) -> None:
        ids = [cid for codes in self.identities.values() for cid in codes.values()]
        ids += [entry.canonical_id for entry in (*self.breaks, *self.reviews)]
        ids += [cid for merge in self.merges for cid in (merge.into, *merge.sources)]
        for cid in ids:
            if not ID_PATTERN.match(cid):
                raise CrosswalkError(f"'{cid}' is not a valid id. Use a-z, 0-9 and underscores.")
        for year, codes in self.identities.items():
            for cid, uses in Counter(codes.values()).items():
                if uses > 1:
                    raise CrosswalkError(f"{uses} indicators of {year} have the id '{cid}'.")
        for entry in (*self.breaks, *self.reviews):
            if entry.from_year >= entry.to_year:
                raise CrosswalkError(f"{entry.canonical_id}: from_year must be before to_year.")
        for review in self.reviews:
            if review.decision not in DECISIONS:
                raise CrosswalkError(f"{review.canonical_id}: decision must be break or continue.")

    @classmethod
    def load(cls, path: Path) -> Crosswalk:
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(
                identities={int(y): dict(codes) for y, codes in data.get("identities", {}).items()},
                breaks=[RecordedBreak(**entry) for entry in data.get("breaks", [])],
                merges=[
                    Merge(**{**entry, "sources": tuple(entry["sources"])})
                    for entry in data.get("merges", [])
                ],
                reviews=[Review(**entry) for entry in data.get("reviews", [])],
            )
        except (TypeError, KeyError, AttributeError, ValueError) as error:
            raise CrosswalkError(f"{path.name} could not be read: {error}") from error

    def save(self, path: Path) -> None:
        write_json(path, asdict(self))

    def fingerprint(self) -> str:
        """Changes only when an identity entry changes, which is what forces ids to be redone."""
        text = json.dumps(self.identities, sort_keys=True)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def recorded_break(self, cid: str, from_year: int, to_year: int) -> str | None:
        """The reason for a break that can lie between the two editions, if there is one.

        A break recorded over several editions rules out every step inside it, because the record
        does not say which of them it was.
        """
        for entry in self.breaks:
            if entry.canonical_id == cid and _overlaps(entry, from_year, to_year):
                return entry.reason
        for review in self.reviews:
            if (
                review.canonical_id == cid
                and review.decision == "break"
                and _overlaps(review, from_year, to_year)
            ):
                return "A reviewer confirmed that the method changed."
        return None

    def is_cleared(self, cid: str, from_year: int, to_year: int) -> bool:
        """True when a reviewer decided that this exact step is a real change in the results."""
        return any(
            review.canonical_id == cid
            and review.decision == "continue"
            and (review.from_year, review.to_year) == (from_year, to_year)
            for review in self.reviews
        )


def _overlaps(entry: RecordedBreak | Review, from_year: int, to_year: int) -> bool:
    return from_year < entry.to_year and entry.from_year < to_year
