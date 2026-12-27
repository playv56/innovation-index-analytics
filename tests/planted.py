"""Compare what the engine reports with what the generator planted."""

from __future__ import annotations

from collections.abc import Callable

from innovation_index import comparison as c
from innovation_index.analysis import CONTINUES, Analysis, ComparisonRow

HIDDEN_BREAK, RECORDED_BREAK = "hidden_break", "recorded_break"
#: A score change that would look like progress if the rank were ignored.
LARGE_SCORE_CHANGE = 10


def check_events(analysis: Analysis, events: list[dict]) -> dict:
    checked = []
    for event in events:
        years = event["from_year"], event["to_year"]
        if not set(years) <= set(analysis.years):
            continue
        rows = {row.canonical_id: row for row in analysis.compare(analysis.home, *years)}
        if event["kind"] == "field_changed":
            judged = [row.verdict for row in rows.values() if row.verdict.movement is not None]
            found = bool(judged) and all(verdict.percentiles for verdict in judged)
            cid, reported = None, "Ranks are compared as percentiles."
        else:
            before = analysis.tenant(event["from_year"], event["from_code"] or "")
            after = analysis.tenant(event["to_year"], event["to_code"] or "")
            cid = after or before
            row = rows.get(cid)
            found = row is not None and _CHECKS[event["kind"]](rows.get(before), rows.get(after))
            if not found and event["kind"] == HIDDEN_BREAK:
                # Once a person has decided, the step is no longer waiting for a review.
                found = cid is not None and _is_decided(analysis, cid, *years)
            reported = _describe(rows.get(before), row)
        checked.append({**event, "canonical_id": cid, "found": found, "reported": reported})
    return {"events": checked, "false_alarms": _false_alarms(analysis, events)}


def _same(*flags: str) -> Callable[[ComparisonRow | None, ComparisonRow | None], bool]:
    """The two numbers belong to one series, and it carries these flags."""

    def check(before: ComparisonRow | None, after: ComparisonRow | None) -> bool:
        return before is not None and before is after and set(flags) <= set(after.verdict.flags)

    return check


def _split(*flags: str) -> Callable[[ComparisonRow | None, ComparisonRow | None], bool]:
    """The two numbers belong to different series: one ends, the other starts."""

    def check(before: ComparisonRow | None, after: ComparisonRow | None) -> bool:
        return (
            before is not None
            and after is not None
            and before.verdict.status == c.DISCONTINUED
            and after.verdict.status == c.NEW
            and set(flags) <= set(after.verdict.flags)
        )

    return check


_CHECKS: dict[str, Callable[[ComparisonRow | None, ComparisonRow | None], bool]] = {
    "source_changed": _split(c.SOURCE_CHANGED),
    "slot_reused": _split(c.SLOT_REUSED),
    "lookalike": _split(),
    "merged": _split(c.MERGED),
    RECORDED_BREAK: _same(c.DEFINITION_CHANGED),
    HIDDEN_BREAK: _same(c.NEEDS_REVIEW),
    "renumbered": _same(c.RENUMBERED),
    "renamed": _same(c.RENAMED),
    "carried_over": _same(c.NO_NEW_DATA),
    "no_data": _same(c.NO_DATA),
    "new": lambda _, after: after is not None and after.verdict.status == c.NEW,
    "discontinued": lambda before, _: (
        before is not None and before.verdict.status == c.DISCONTINUED
    ),
    "rescaled": lambda _, after: (
        after is not None
        and after.verdict.status == c.STABLE
        and (after.verdict.score_change or 0) >= LARGE_SCORE_CHANGE
    ),
}


def _is_decided(analysis: Analysis, cid: str, before: int, after: int) -> bool:
    return any(
        (review.canonical_id, review.from_year, review.to_year) == (cid, before, after)
        for review in analysis.crosswalk.reviews
    )


def _describe(before: ComparisonRow | None, row: ComparisonRow | None) -> str:
    if row is None:
        return "The indicator is not in this comparison."
    verdict = row.verdict
    if verdict.movement is not None:
        base, target = row.base, row.target
        moved = f"Rank {base.rank} to {target.rank}, score {verdict.score_change:+.1f}."
        return " ".join([moved, *(note.text for note in verdict.notes)])
    if verdict.notes:
        return " ".join(note.text for note in verdict.notes)
    if verdict.status == c.NEW and before is not None and before is not row:
        return f'Kept apart: "{before.name}" ends and "{row.name}" starts without a history.'
    return "Listed as new." if verdict.status == c.NEW else "Listed as discontinued."


def _false_alarms(analysis: Analysis, events: list[dict]) -> list[str]:
    planted = {
        (analysis.tenant(event["to_year"], event["to_code"]), event["to_year"])
        for event in events
        if event["kind"] in (HIDDEN_BREAK, RECORDED_BREAK)
    }
    return [
        f"{analysis.name(cid)} ({before} to {after})"
        for (cid, before, after) in analysis.examinations
        if (cid, after) not in planted
        and any(step.link != CONTINUES for step in analysis.steps(cid, before, after))
    ]
