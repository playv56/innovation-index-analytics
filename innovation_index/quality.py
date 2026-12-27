"""What a person should check: reused numbers, uncertain matches and editions full of new names."""

from __future__ import annotations

from collections import Counter

from .analysis import SUSPECTED_BREAK, Analysis
from .identity import MASS_NEW_SHARE, clean_name


def audit(analysis: Analysis) -> dict:
    reuses = _slot_reuses(analysis)
    unresolved = _unresolved(analysis)
    duplicates = _duplicates(analysis)
    return {
        "summary": {
            "total_canonical_ids": len(analysis.slots),
            "slot_reuses_count": len(reuses),
            "unresolved_rows_count": len(unresolved),
            "duplicate_canonical_count": len(duplicates),
        },
        **mass_mint(analysis),
        "slot_reuses": reuses,
        "unresolved_rows": unresolved,
        "duplicate_canonical_in_edition": duplicates,
        "suspected_breaks": _suspected_breaks(analysis),
        "unknown_ids": _unknown_ids(analysis),
    }


def mass_mint(analysis: Analysis) -> dict:
    """The first later edition in which too many indicators could not be matched to earlier ones."""
    counts: dict[int, Counter[bool]] = {year: Counter() for year in analysis.years}
    for (year, _), resolution in analysis.store.identities().items():
        counts[year][resolution.method == "new"] += 1
    for year in analysis.years[1:]:
        share = counts[year][True] / counts[year].total()
        if share > MASS_NEW_SHARE:
            return {
                "mass_mint_detected": True,
                "mass_mint_edition": year,
                "minted_share": round(share, 3),
            }
    return {"mass_mint_detected": False, "mass_mint_edition": None, "minted_share": 0}


def _slot_reuses(analysis: Analysis) -> list[dict]:
    """Numbers that went to a new indicator, which a join on the number would splice together."""
    reuses = []
    for before, after in zip(analysis.years, analysis.years[1:], strict=False):
        for cid, slots in analysis.slots.items():
            if after not in slots or before in slots or analysis.twin(cid, after, before):
                continue
            previous = analysis.tenant(before, slots[after])
            if previous is not None:
                reuses.append(
                    {
                        "code": slots[after],
                        "previous_year": before,
                        "previous_name": analysis.listing(previous, before).name,
                        "previous_canonical_id": previous,
                        "current_year": after,
                        "current_name": analysis.listing(cid, after).name,
                        "current_canonical_id": cid,
                    }
                )
    return reuses


def _unresolved(analysis: Analysis) -> list[dict]:
    """New ids that share their name with another series, so a person has to say if they match."""
    names = Counter(clean_name(analysis.name(cid)) for cid in analysis.slots)
    first = analysis.years[0]
    return [
        {
            "edition": year,
            "code": code,
            "name": component.name,
            "source": component.source,
            "minted_id": resolution.canonical_id,
        }
        for (year, code), resolution in analysis.store.identities().items()
        if year != first
        and resolution.method == "new"
        and names[clean_name((component := analysis.components(year)[code]).name)] > 1
    ]


def _duplicates(analysis: Analysis) -> list[dict]:
    """An id used twice in one edition. The resolver rules it out, so this should stay empty."""
    codes: dict[tuple[int, str], list[str]] = {}
    for (year, code), resolution in analysis.store.identities().items():
        codes.setdefault((year, resolution.canonical_id), []).append(code)
    return [
        {"year": year, "canonical_id": cid, "codes": used}
        for (year, cid), used in codes.items()
        if len(used) > 1
    ]


def _suspected_breaks(analysis: Analysis) -> list[dict]:
    return [
        {
            "canonical_id": cid,
            "name": analysis.name(cid),
            "from_year": before,
            "to_year": after,
            "reasons": list(examination.reasons),
        }
        for (cid, before, after), examination in analysis.examinations.items()
        if any(step.link == SUSPECTED_BREAK for step in analysis.steps(cid, before, after))
    ]


def _unknown_ids(analysis: Analysis) -> list[str]:
    """Ids that the crosswalk mentions but no stored edition uses, often a typing mistake."""
    crosswalk = analysis.crosswalk
    mentioned = {entry.canonical_id for entry in (*crosswalk.breaks, *crosswalk.reviews)}
    mentioned |= {cid for merge in crosswalk.merges for cid in (merge.into, *merge.sources)}
    return sorted(mentioned - analysis.slots.keys())
