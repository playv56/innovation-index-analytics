"""Decide what can be said about one indicator between two editions.

Two rules carry the module. Direction comes from rank, because scores are rescaled inside each
edition and can rise when nothing improved. And a verdict needs a valid comparison: if there is
none, the result is "not comparable" with the reason, never "stable".
"""

from __future__ import annotations

from dataclasses import dataclass

IMPROVED = "improved"
DECLINED = "declined"
STABLE = "stable"
NOT_COMPARABLE = "not_comparable"
NEW = "new"
DISCONTINUED = "discontinued"
STATUSES = (IMPROVED, DECLINED, STABLE, NOT_COMPARABLE, NEW, DISCONTINUED)

# Flags that rule out a verdict.
DEFINITION_CHANGED = "definition_changed"
NEEDS_REVIEW = "needs_review"
NO_DATA = "no_data"
NO_NEW_DATA = "no_new_data"
# Flags that only add context.
RENUMBERED = "renumbered"
RENAMED = "renamed"
SLOT_REUSED = "slot_reused"
MERGED = "merged"
SOURCE_CHANGED = "source_changed"
OUTDATED = "outdated"


@dataclass(frozen=True)
class Reading:
    """One economy's result for one indicator in one edition."""

    year: int
    code: str
    canonical_id: str
    name: str
    source: str
    score: float | None
    rank: int | None
    #: How many economies have a rank for this indicator in this edition.
    ranked: int
    value: float | None
    data_year: int | None
    outdated: bool

    @property
    def has_result(self) -> bool:
        return self.score is not None and self.rank is not None


@dataclass(frozen=True)
class Step:
    """The move from one stored edition to the next one that lists the same indicator."""

    from_year: int
    to_year: int
    #: continues, recorded_break or suspected_break
    link: str
    reason: str = ""


@dataclass(frozen=True)
class Note:
    flag: str
    text: str


@dataclass(frozen=True)
class Verdict:
    status: str
    notes: tuple[Note, ...] = ()
    #: Places gained (positive) or lost, on the scale of the later edition.
    movement: int | None = None
    score_change: float | None = None
    #: Set when the two editions rank a different number of economies.
    percentiles: tuple[float, float] | None = None

    @property
    def flags(self) -> tuple[str, ...]:
        return tuple(note.flag for note in self.notes)


def percentile(rank: int, ranked: int) -> float:
    """Share of the other ranked economies that sit behind this rank."""
    return 100.0 if ranked <= 1 else (ranked - rank) / (ranked - 1) * 100


def rank_movement(base_rank: int, base_ranked: int, target_rank: int, target_ranked: int) -> int:
    """Places gained. Rank 40 of 118 and rank 40 of 122 are different results, so a change in
    the number of economies is measured in percentiles and turned back into places."""
    if base_ranked == target_ranked or 1 in (base_ranked, target_ranked):
        return base_rank - target_rank
    # Whole numbers only. With floats, a change of exactly half a place could round either way.
    base_others, target_others = base_ranked - 1, target_ranked - 1
    gained = (target_ranked - target_rank) * base_others - (base_ranked - base_rank) * target_others
    places = (2 * abs(gained) + base_others) // (2 * base_others)
    return places if gained > 0 else -places


def judge(base: Reading, target: Reading, steps: list[Step], threshold: int) -> Verdict:
    """Compare two readings of the same indicator. `steps` covers the whole span between them."""
    blocking = [
        Note(
            DEFINITION_CHANGED,
            f"Method changed between {s.from_year} and {s.to_year}. {s.reason}".rstrip(),
        )
        for s in steps
        if s.link == "recorded_break"
    ]
    blocking += [
        Note(
            NEEDS_REVIEW,
            f"Possible change of method between {s.from_year} and {s.to_year}. {s.reason}",
        )
        for s in steps
        if s.link == "suspected_break"
    ]
    if not base.has_result or not target.has_result:
        years = [str(r.year) for r in (base, target) if not r.has_result]
        blocking.append(
            Note(NO_DATA, f"No ranked result in {' or '.join(years)} for this economy.")
        )
    elif base.data_year and target.data_year and target.data_year <= base.data_year:
        blocking.append(
            Note(
                NO_NEW_DATA,
                f"The {target.year} edition reuses data from {target.data_year}, "
                f"which the {base.year} edition already had.",
            )
        )
    context = _context_notes(base, target)
    if blocking:
        return Verdict(NOT_COMPARABLE, (*blocking, *context))

    movement = rank_movement(base.rank, base.ranked, target.rank, target.ranked)
    if movement >= threshold:
        status = IMPROVED
    elif movement <= -threshold:
        status = DECLINED
    else:
        status = STABLE
    percentiles = None
    if base.ranked != target.ranked:
        percentiles = (
            round(percentile(base.rank, base.ranked), 1),
            round(percentile(target.rank, target.ranked), 1),
        )
    return Verdict(
        status,
        tuple(context),
        movement=movement,
        score_change=round(target.score - base.score, 2),
        percentiles=percentiles,
    )


def _context_notes(base: Reading, target: Reading) -> list[Note]:
    notes = []
    if base.code != target.code:
        notes.append(
            Note(
                RENUMBERED, f"Listed as {base.code} in {base.year}, {target.code} in {target.year}."
            )
        )
    if base.name != target.name:
        notes.append(Note(RENAMED, f'Called "{base.name}" in {base.year}.'))
    if target.outdated:
        notes.append(outdated_note(target))
    return notes


def outdated_note(reading: Reading) -> Note:
    return Note(OUTDATED, f"Based on {reading.data_year} data, older than for most economies.")
