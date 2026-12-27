"""Everything behind the benchmark dialogs of an indicator, a sub-pillar and a pillar."""

from __future__ import annotations

from collections.abc import Callable
from statistics import mean

from . import comparison as c
from .analysis import (
    ABSENT,
    CONTINUES,
    SUSPECTED_BREAK,
    Analysis,
    ComparisonRow,
    HistoryPoint,
    UnknownError,
)
from .comparison import Reading
from .reports import average, compare, rank_or_none, ranking, report_value, rounded, status_fields

BREAK_TAG = "انقطاع السلسلة وتغيّر المنهجية"
BREAK_REASON = "تغيرت منهجية القياس بين الإصدارين، لذلك لا تقارن النتائج زمنياً بشكل مباشر."
SUSPECTED_REASON = (
    "تشير نتائج جميع الدول إلى احتمال تغير المنهجية بين الإصدارين، لذلك أوقفت المقارنة حتى تراجع."
)


def indicator_id(analysis: Analysis, code: str, year: int) -> str:
    cid = analysis.tenant(year, code)
    if cid is None:
        raise UnknownError(f"There is no indicator {code} in the {year} edition.")
    return cid


def _names(analysis: Analysis, code: str, year: int) -> dict:
    components = analysis.components(year)
    sub_pillar = components[components[code].parent]
    return {
        "indicator_code": code,
        "indicator_name": components[code].name,
        "sub_pillar": sub_pillar.name,
        "pillar": components[sub_pillar.parent].name,
    }


# -- one indicator over time ---------------------------------------------------------------------


def trend(analysis: Analysis, code: str, base: int | None, target: int) -> dict:
    cid = indicator_id(analysis, code, target)
    # The verdict comes from the list that the dashboard shows, so the two cannot disagree.
    rows = compare(analysis, analysis.home, base, target)
    row = next((row for row in rows if row.canonical_id == cid), None)
    if row is None or row.target is None:
        raise UnknownError(f"There are no results for {code} in the {target} edition.")

    points = [p for p in analysis.history(analysis.home, cid) if p.year >= min(analysis.slots[cid])]
    history = _history(points)
    occupants = _prior_occupants(analysis, cid)
    fields = status_fields(row.verdict)
    if occupants and "SLOT_REUSE" not in fields["secondary_flags"]:
        fields["secondary_flags"].append("SLOT_REUSE")
    renumbered = [point["renumbered_note"] for point in history if point["renumbered_note"]]
    years = [point["year"] for point in history]
    return {
        **_names(analysis, code, target),
        **fields,
        "canonical_id": cid,
        "score": rounded(row.target.score, 2),
        "rank": row.target.rank,
        "value": row.target.value,
        "report_value": report_value(row.target),
        "years": years,
        "plot_metric": "score",
        "plot_values": [point["score"] for point in history],
        "horizon_range": f"{years[0]}–{years[-1]}" if len(years) > 1 else str(years[0]),
        "history_details": history,
        "latest_year": target,
        "baseline_year": base,
        "verdict_basis": _basis(row, base, target),
        "missing_years": [point["year"] for point in history if not point["has_data"]],
        "event_type": "SLOT_REUSE" if occupants else "RENUMBERED" if renumbered else None,
        "renumbered_caption": "، ".join(renumbered) or None,
        "slot_reuse_detected": bool(occupants),
        "slot_reuse_info": {"prior_occupants": occupants},
    }


def _basis(row: ComparisonRow, base: int | None, target: int) -> str:
    flags = row.verdict.flags
    if base is None:
        return "لا يوجد إصدار سابق للمقارنة"
    if row.verdict.status == c.NEW:
        return "مؤشر جديد في هذا الإصدار"
    if c.NEEDS_REVIEW in flags:
        return "يتطلب مراجعة بشرية (اشتباه في انقطاع المنهجية)"
    if c.NO_NEW_DATA in flags:
        return f"بيانات سنة {row.target.data_year} مكررة"
    if row.verdict.movement is None:
        return "غير قابل للمقارنة المباشرة"
    return f"مقارنة {target} بـ{base}"


def _history(points: list[HistoryPoint]) -> list[dict]:
    result = []
    previous: Reading | None = None
    for point in points:
        reading = point.reading
        flags = {note.flag for note in point.notes}
        changed = bool(point.link and point.link != CONTINUES)
        renumbered = bool(previous and reading and previous.code != reading.code)
        if point.state == ABSENT:
            status, label = "discontinued", "خارج هذا الإصدار"
        elif reading is None or not reading.has_result:
            status, label = "no_data", "لا توجد بيانات"
        elif c.NO_NEW_DATA in flags:
            status, label = "reused_data", "بيانات مكررة"
        else:
            status, label = "actual_data", "بيانات فعلية"
        reason = (
            (SUSPECTED_REASON if point.link == SUSPECTED_BREAK else BREAK_REASON)
            if changed
            else None
        )
        result.append(
            {
                "year": point.year,
                "status": status,
                "status_ar": label,
                "has_data": bool(reading and reading.has_result),
                "code": reading.code if reading else None,
                "name": reading.name if reading else None,
                "source": reading.source if reading else None,
                "score": rounded(reading.score, 2) if reading else None,
                "rank": reading.rank if reading else None,
                "raw_value": reading.value if reading else None,
                "report_value": report_value(reading) if reading else None,
                "data_year": reading.data_year if reading else None,
                "outdated": int(bool(reading and reading.outdated)),
                "definition_changed": changed,
                "definition_change_tag": BREAK_TAG if changed else None,
                "definition_change_reason_ar": reason,
                "change_note": reason,
                "series_action": "break" if changed else None,
                "previous_year": previous.year if previous else None,
                "previous_code": previous.code if previous else None,
                "previous_name": previous.name if previous else None,
                "previous_source": previous.source if previous else None,
                "renumbered": renumbered,
                "renumbered_note": (
                    f"الرمز {previous.code} في {previous.year} أصبح {reading.code} "
                    f"في {reading.year}"
                    if renumbered
                    else None
                ),
            }
        )
        previous = reading or previous
    return result


def _prior_occupants(analysis: Analysis, cid: str) -> list[dict]:
    """Who held the number before this indicator first appeared under it."""
    first = min(analysis.slots[cid])
    code = analysis.slots[cid][first]
    occupants = []
    for year in analysis.years:
        tenant = analysis.tenant(year, code) if year < first else None
        if tenant and not analysis.twin(cid, first, year):
            occupants.append(
                {
                    "year": year,
                    "name": analysis.listing(tenant, year).name,
                    "code": code,
                    "canonical_id": tenant,
                }
            )
    return occupants


# -- benchmarks ----------------------------------------------------------------------------------


def benchmark_indicator(analysis: Analysis, code: str, base: int | None, target: int) -> dict:
    indicator_id(analysis, code, target)
    return {
        **_names(analysis, code, target),
        "status": "active",
        **_peers(analysis, code, target),
        "historical_trend": trend(analysis, code, base, target),
    }


def benchmark_sub_pillar(analysis: Analysis, name: str, year: int) -> dict:
    code = _by_name(analysis, name, "sub_pillar", year)
    peers = _peers(analysis, code, year)
    top = [row["score"] for row in peers["top_3_leaders"]]
    history = [y for y in analysis.years if y <= year and code in analysis.scores(y)]
    return {
        "sub_pillar": analysis.components(year)[code].name,
        "indicator_code": code,
        "current_scores": {
            "Saudi Arabia": peers["gcc_benchmark"]["saudi_score"],
            "GCC": peers["gcc_benchmark"]["gcc_avg"],
            "G20": peers["g20_benchmark"]["g20_avg"],
            "Top 3": rounded(mean(top)) if top else None,
        },
        "years": history,
        "trends": {
            "Saudi Arabia": [
                rounded(analysis.scores(y)[code].get(analysis.home), 2) for y in history
            ]
        },
        **peers,
    }


def benchmark_pillar(analysis: Analysis, name: str, year: int) -> dict:
    code = _by_name(analysis, name, "pillar", year)
    components = analysis.components(year)
    subs = [sub for sub, component in components.items() if component.parent == code]
    scores = analysis.scores(year)
    groups = analysis.profile.peer_groups

    def top(sub: str) -> float | None:
        best = sorted(scores.get(sub, {}).values(), reverse=True)[:3]
        return mean(best) if best else None

    series: dict[str, Callable[[str], float | None]] = {
        "Saudi Arabia": lambda sub: scores.get(sub, {}).get(analysis.home),
        "G20": lambda sub: average(scores.get(sub, {}), groups.get("G20", [])),
        "GCC": lambda sub: average(scores.get(sub, {}), groups.get("GCC", [])),
        "Top 3": top,
    }
    history = [y for y in analysis.years if y <= year]
    rows = ranking(analysis, code, year)
    position = _position(analysis, rows)
    return {
        "pillar": components[code].name,
        "year": year,
        "categories": [f"{sub} {components[sub].name}" for sub in subs],
        "datasets": [
            {"country": label, "data": [rounded(score(sub)) for sub in subs]}
            for label, score in series.items()
        ],
        "historical_trends": {
            "years": history,
            "sub_pillars": [
                {
                    "code": sub,
                    "name": components[sub].name,
                    "scores": [
                        rounded(analysis.scores(y).get(sub, {}).get(analysis.home)) for y in history
                    ],
                }
                for sub in subs
            ],
        },
        "key_benchmark_countries": {
            "top3": rows[:3],
            "ksa": rows[position] if position is not None else {},
            "ahead": rows[max(0, position - 2) : position] if position is not None else [],
            "behind": rows[position + 1 : position + 3] if position is not None else [],
        },
    }


def _by_name(analysis: Analysis, name: str, level: str, year: int) -> str:
    for code, component in analysis.components(year).items():
        if component.level == level and component.name == name:
            return code
    raise UnknownError(f"The {year} edition has no {level.replace('_', '-')} named {name}.")


def _position(analysis: Analysis, rows: list[dict]) -> int | None:
    return next((i for i, row in enumerate(rows) if row["iso3"] == analysis.home), None)


def _peers(analysis: Analysis, code: str, year: int) -> dict:
    rows = ranking(analysis, code, year)
    position = _position(analysis, rows)
    own = rows[position] if position is not None else None
    scores = analysis.scores(year).get(code, {})

    def group(name: str) -> tuple[list[dict], float | None, int | None]:
        members = analysis.profile.peer_groups.get(name, [])
        listed = [row for row in rows if row["iso3"] in members]
        place = rank_or_none({row["iso3"]: scores[row["iso3"]] for row in listed}, analysis.home)
        return listed, rounded(average(scores, members)), place

    gcc, gcc_average, _ = group("GCC")
    g20, g20_average, g20_place = group("G20")
    saudi = {"saudi_score": own and own["score"], "saudi_rank": own and own["rank"]}
    sharing = [row["rank"] for row in rows]
    leaders = [row for row in rows if row["rank"] <= 3]
    return {
        "gcc_benchmark": {"countries": gcc, "gcc_avg": gcc_average, **saudi},
        "g20_benchmark": {
            "countries": g20,
            "g20_avg": g20_average,
            "saudi_rank_in_g20": g20_place,
            **saudi,
        },
        "top_3_leaders": [{**row, "is_tied": sharing.count(row["rank"]) > 1} for row in leaders],
        "close_competitors": {
            "ahead": rows[position - 1] if position else None,
            "behind": rows[position + 1]
            if position is not None and position + 1 < len(rows)
            else None,
        },
    }
