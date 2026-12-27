"""The payloads behind the dashboard: status, overview, pillars, counts and the executive report."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping
from statistics import mean

from . import comparison as c
from .analysis import Analysis, ComparisonRow, UnknownError
from .comparison import Reading, Verdict, rank_movement
from .scoring import competition_ranks
from .workbook import INDEX, INPUTS, OUTPUTS

#: The group that the executive report measures distance to.
TOP = 30
#: A quick win is close to that group, either in places or in points.
CLOSE_RANK, CLOSE_POINTS = 50, 15
LIST_LENGTH = 6
NEIGHBOURS = 5
#: How many points an indicator gains when the report works out what it costs its pillar.
SCENARIO_POINTS = 20
BALANCED, ACCEPTABLE = 0.75, 0.55

REGION_SHORT = {"Northern Africa and Western Asia": "NAWA"}

#: Flags as the interface knows them. A suspected break is shown like a recorded one.
FLAGS = {
    c.NO_DATA: "NO_DATA",
    c.NO_NEW_DATA: "NO_NEW_DATA",
    c.DEFINITION_CHANGED: "DEFINITION_CHANGED",
    c.NEEDS_REVIEW: "DEFINITION_CHANGED",
    c.RENUMBERED: "RENUMBERED",
    c.SLOT_REUSED: "SLOT_REUSE",
    c.OUTDATED: "OUTDATED",
}

#: A general direction for each sub-pillar: a short English label and an Arabic one.
LEVERS = {
    "1.1": ("Service delivery", "كفاءة الخدمات الحكومية"),
    "1.2": ("Regulation", "تطوير الأنظمة"),
    "1.3": ("Ease of business", "تسهيل ممارسة الأعمال"),
    "2.1": ("Schooling", "الإنفاق على التعليم"),
    "2.2": ("Universities", "التعليم الجامعي"),
    "2.3": ("R&D capacity", "القدرات البحثية"),
    "3.1": ("Digital services", "الخدمات الرقمية"),
    "3.2": ("Logistics", "البنية التحتية واللوجستية"),
    "3.3": ("Energy", "كفاءة الطاقة والبيئة"),
    "4.1": ("Access to credit", "التمويل والائتمان"),
    "4.2": ("Venture capital", "رأس المال الجريء"),
    "4.3": ("Trade", "تنويع التجارة"),
    "5.1": ("Skills", "المهارات والكفاءات"),
    "5.2": ("Partnerships", "شراكات الجامعات والقطاع الخاص"),
    "5.3": ("Technology transfer", "نقل المعرفة والتقنية"),
    "6.1": ("Patents and research", "البراءات والنشر العلمي"),
    "6.2": ("Productivity", "الإنتاجية وريادة الأعمال"),
    "6.3": ("Technology exports", "صادرات التقنية"),
    "7.1": ("Brands and designs", "العلامات التجارية والتصاميم"),
    "7.2": ("Creative exports", "الصادرات الإبداعية"),
    "7.3": ("Digital content", "المحتوى الرقمي والتطبيقات"),
}
ANY_LEVER = ("Suggested lever", "مجال تدخل مقترح")


def rounded(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(value, digits)


def previous_year(analysis: Analysis, year: int) -> int | None:
    return max((y for y in analysis.years if y < year), default=None)


def basis_label(target: int, base: int | None) -> str:
    return f"GII {target} vs GII {base}" if base else f"GII {target}"


# -- comparing ---------------------------------------------------------------------------------


def compare(analysis: Analysis, iso3: str, base: int | None, target: int) -> list[ComparisonRow]:
    """Verdicts for two editions. Without a baseline every indicator is listed without a verdict."""
    if base is not None:
        return analysis.compare(iso3, base, target)
    return [
        ComparisonRow(cid, reading.code, reading.name, None, reading, Verdict(c.NOT_COMPARABLE))
        for (year, cid), reading in analysis.readings(iso3).items()
        if year == target
    ]


def status_fields(verdict: Verdict) -> dict:
    """A verdict in the words of the interface.

    The interface has five statuses. A comparison that was refused is shown as stable with a mark
    and never gets a change in rank or score.
    """
    comparable = verdict.movement is not None
    refused = verdict.status == c.NOT_COMPARABLE
    status = c.STABLE if refused else verdict.status
    flags = ["NOT_COMPARABLE"] if refused else []
    flags += [FLAGS[flag] for flag in verdict.flags if flag in FLAGS]
    changed = "DEFINITION_CHANGED" in flags
    return {
        "status": status,
        "primary_status": status,
        "comparison_status": status,
        "comparable": comparable,
        "comparison_available": comparable,
        "secondary_flags": list(dict.fromkeys(flags)),
        "definition_changed": changed,
        "definition_change_tag": "انقطاع السلسلة وتغيّر المنهجية" if changed else None,
        "delta_rank": verdict.movement,
        "delta_score": rounded(verdict.score_change),
    }


def comparison(analysis: Analysis, base: int | None, target: int) -> dict:
    rows = compare(analysis, analysis.home, base, target)
    counts = Counter(row.verdict.status for row in rows)
    return {
        "base_year": base,
        "target_year": target,
        "rank_threshold": analysis.threshold,
        "counts": {
            "improved": counts[c.IMPROVED],
            "declined": counts[c.DECLINED],
            "stable": counts[c.STABLE] + counts[c.NOT_COMPARABLE],
            "stable_comparable": counts[c.STABLE],
            "new": counts[c.NEW],
            "discontinued": counts[c.DISCONTINUED],
        },
        "results": [
            {
                "canonical_id": row.canonical_id,
                "code": row.code,
                "name": row.name,
                **status_fields(row.verdict),
            }
            for row in rows
        ],
    }


# -- dashboard ---------------------------------------------------------------------------------


def status(analysis: Analysis) -> dict:
    years = analysis.years
    active = years[-1]
    base = previous_year(analysis, active)
    files = list(dict.fromkeys(edition.source_file for edition in analysis.store.editions()))
    more = f" + {len(files) - 1}" if len(files) > 1 else ""
    return {
        "ready": True,
        "file_exists": True,
        "file_name": files[0] + more,
        "years_found": years,
        "years_missing": [y for y in range(years[0], active) if y not in years],
        "active_year": active,
        "baseline_year": base,
        "comparison_basis": basis_label(active, base),
        "demo": all(edition.is_demo for edition in analysis.store.editions()),
    }


def overview(analysis: Analysis, base: int | None, target: int) -> dict:
    home = analysis.home
    me = analysis.economies(target).get(home)
    if me is None:
        raise UnknownError(f"{analysis.economy(home).name} is not part of the {target} edition.")
    scores, ranks = analysis.scores(target), analysis.ranks(target)

    def place(code: str) -> tuple[float | None, int | None]:
        return scores.get(code, {}).get(home), ranks.get(code, {}).get(home)

    score, rank = place(INDEX)
    indicators = [x for x in analysis.components(target).values() if x.level == "indicator"]
    newest = analysis.years[-1]
    return {
        "overall_rank": rank,
        "overall_score": rounded(score),
        "g20_average_score": rounded(group_average(analysis, "G20", INDEX, target)),
        "input_rank": place(INPUTS)[1],
        "output_rank": place(OUTPUTS)[1],
        "income_group": me.income_group or None,
        "region": REGION_SHORT.get(me.region, me.region) or None,
        "region_name": me.region or None,
        "population_millions": me.population,
        "gdp_billions": me.gdp,
        "gdp_per_capita": me.gdp_per_person,
        "total_economies": len(ranks.get(INDEX, {})),
        "total_indicators": len(indicators),
        "latest_year": target,
        "previous_year": base,
        "active_year": target,
        "newest_stored_year": newest,
        "is_newest_edition": target == newest,
        "comparison_basis": basis_label(target, base),
        "stored_years": analysis.years,
        "rank_threshold": analysis.threshold,
        "rank_peer_corridor": [
            {**row, "is_saudi": row["iso3"] == home} for row in _neighbours(analysis, INDEX, target)
        ],
        "dataset_ready": True,
    }


def ranking(analysis: Analysis, code: str, year: int) -> list[dict]:
    """All ranked economies for one component, best first."""
    scores, ranks = analysis.scores(year).get(code, {}), analysis.ranks(year).get(code, {})
    economies = analysis.economies(year)
    rows = [
        {
            "iso3": iso3,
            "country": economies[iso3].name,
            "rank": rank,
            "score": rounded(scores[iso3]),
        }
        for iso3, rank in ranks.items()
    ]
    return sorted(rows, key=lambda row: (row["rank"], row["country"]))


def _neighbours(analysis: Analysis, code: str, year: int) -> list[dict]:
    rows = ranking(analysis, code, year)
    position = next((i for i, row in enumerate(rows) if row["iso3"] == analysis.home), None)
    if position is None:
        return []
    return rows[max(0, position - NEIGHBOURS) : position + NEIGHBOURS + 1]


def group_average(analysis: Analysis, group: str, code: str, year: int) -> float | None:
    return average(analysis.scores(year).get(code, {}), analysis.profile.peer_groups.get(group, []))


def average(scores: Mapping[str, float], members: Collection[str]) -> float | None:
    present = [scores[member] for member in members if member in scores]
    return mean(present) if present else None


def rank_or_none(scores: Mapping[str, float], iso3: str) -> int | None:
    return competition_ranks(scores).get(iso3)


def pillars(analysis: Analysis, base: int | None, target: int) -> dict:
    components = analysis.components(target)
    rows = {row.code: row for row in compare(analysis, analysis.home, base, target) if row.target}

    def children(code: str) -> list[str]:
        return [child for child, component in components.items() if component.parent == code]

    result = [
        {
            **_aggregate(analysis, pillar, base, target),
            "sub_pillars": [
                {
                    **_aggregate(analysis, sub_pillar, base, target),
                    "indicators": [
                        _indicator(rows[code], base)
                        for code in children(sub_pillar)
                        if code in rows
                    ],
                }
                for sub_pillar in children(pillar)
            ],
        }
        for pillar, component in components.items()
        if component.level == "pillar"
    ]
    return {
        "pillars": result,
        "latest_year": target,
        "previous_year": base,
        "total_economies": len(analysis.ranks(target).get(INDEX, {})),
    }


def _aggregate(analysis: Analysis, code: str, base: int | None, target: int) -> dict:
    """A pillar or sub-pillar. Their numbers have stayed the same in every edition so far."""

    def place(year: int) -> tuple[float | None, int | None, int]:
        ranks = analysis.ranks(year).get(code, {})
        score = analysis.scores(year).get(code, {}).get(analysis.home)
        return score, ranks.get(analysis.home), len(ranks)

    score, rank, ranked = place(target)
    old_score, old_rank, old_ranked = place(base) if base else (None, None, 0)
    compared = rank is not None and old_rank is not None
    return {
        "code": code,
        "name": analysis.components(target)[code].name,
        "score": rounded(score),
        "rank": rank,
        "prev_score": rounded(old_score),
        "prev_rank": old_rank,
        "delta_score": rounded(score - old_score) if compared else None,
        "delta_rank": rank_movement(old_rank, old_ranked, rank, ranked) if compared else None,
    }


def _indicator(row: ComparisonRow, base: int | None) -> dict:
    now, before = row.target, row.base
    return {
        "code": row.code,
        "canonical_id": row.canonical_id,
        "name": row.name,
        "value": rounded(now.score),
        "score": rounded(now.score),
        "rank": now.rank,
        "raw_value": now.value,
        "report_value": report_value(now),
        "data_year": now.data_year,
        "source": now.source,
        "baseline_year": base,
        "prev_score": rounded(before.score) if before else None,
        "prev_rank": before.rank if before else None,
        **status_fields(row.verdict),
    }


def report_value(reading: Reading) -> str | None:
    """The raw value the way an annual report prints it."""
    if reading.value is None:
        return None
    return f"{reading.value:,.{2 if abs(reading.value) < 1 else 1}f}"


# -- executive report ---------------------------------------------------------------------------


def executive_report(analysis: Analysis, target: int) -> dict:
    return {
        "target_year": target,
        "efficiency_ratio": efficiency(analysis, target),
        "quick_wins": quick_wins(analysis, target)[:LIST_LENGTH],
        "high_impact_drags": drags(analysis, target)[:LIST_LENGTH],
    }


def efficiency(analysis: Analysis, year: int) -> dict | None:
    """Output score for each point of input score, and how far apart the two ranks are."""
    scores, home = analysis.scores(year), analysis.home
    inputs, outputs = scores.get(INPUTS, {}), scores.get(OUTPUTS, {})
    if home not in outputs or not inputs.get(home):
        return None
    ratios = {e: outputs[e] / inputs[e] for e in inputs if e in outputs and inputs[e] > 0}
    ratio = ratios[home]
    input_rank = competition_ranks(inputs)[home]
    output_rank = competition_ranks(outputs)[home]
    if ratio >= BALANCED:
        level = "كفاءة متوازنة (Balanced Efficiency)"
    elif ratio >= ACCEPTABLE:
        level = "كفاءة مقبولة (Moderate Conversion)"
    else:
        level = "فجوة تحويل تتطلب التدخل (Conversion Gap)"
    if output_rank > input_rank:
        output_note = "تستلزم تسريع المخرجات"
    else:
        output_note = "تواكب مستوى المدخلات"
    return {
        "input_rank": input_rank,
        "input_score": rounded(inputs[home]),
        "output_rank": output_rank,
        "output_score": rounded(outputs[home]),
        "efficiency_ratio": rounded(ratio, 2),
        "ratio_rank": competition_ranks(ratios)[home],
        "ranked": len(ratios),
        "rank_gap": output_rank - input_rank,
        "efficiency_level": level,
        "input_chip": (
            f"الإنفاق والاستثمار (Inputs): المرتبة #{input_rank} ({inputs[home]:.1f} نقطة) "
            f"{_quarter(input_rank, len(inputs))}"
        ),
        "output_chip": (
            f"الإنتاجية والمعرفة (Outputs): المرتبة #{output_rank} ({outputs[home]:.1f} نقطة) "
            f"{output_note}"
        ),
    }


def _quarter(rank: int, ranked: int) -> str:
    names = ("الأول", "الثاني", "الثالث", "الأخير")
    return f"ضمن الربع {names[min(3, (rank - 1) * 4 // ranked)]} عالمياً"


def quick_wins(analysis: Analysis, year: int) -> list[dict]:
    """Indicators just outside the top group, fewest missing points first."""
    wins = []
    for code, score in analysis.indicator_scores(year, analysis.home).items():
        rank = analysis.ranks(year)[code][analysis.home]
        field = sorted(analysis.scores(year)[code].values(), reverse=True)
        if rank <= TOP or len(field) < TOP:
            continue
        gap = field[TOP - 1] - score
        if rank <= CLOSE_RANK or gap <= CLOSE_POINTS:
            wins.append(
                {
                    **_labels(analysis, code, year),
                    "current_score": rounded(score),
                    "current_rank": rank,
                    # A gap below one decimal still shows as a gap.
                    "pts_to_top_30": max(0.1, rounded(gap)),
                }
            )
    return sorted(wins, key=lambda win: (win["pts_to_top_30"], win["current_rank"], win["code"]))


def drags(analysis: Analysis, year: int) -> list[dict]:
    """Full-weight indicators with the worst ranks, and what a fixed gain adds to their pillar."""
    own = analysis.indicator_scores(year, analysis.home)
    tree = analysis.framework(year)
    now = tree.aggregate(own)
    rows = []
    for code, score in own.items():
        weight = analysis.profile.weights.get(code, 1.0)
        if weight < 1:
            continue
        pillar = code.split(".")[0]
        raised = tree.aggregate({**own, code: min(100.0, score + SCENARIO_POINTS)})
        rows.append(
            {
                **_labels(analysis, code, year),
                "score": rounded(score),
                "rank": analysis.ranks(year)[code][analysis.home],
                "weight": weight,
                "pillar_drag_impact": rounded(raised[pillar] - now[pillar], 2),
            }
        )
    return sorted(rows, key=lambda row: (-row["rank"], row["code"]))


def _labels(analysis: Analysis, code: str, year: int) -> dict:
    components = analysis.components(year)
    sub_pillar = components[components[code].parent]
    pillar = components[sub_pillar.parent]
    lever, lever_ar = LEVERS.get(sub_pillar.code, ANY_LEVER)
    return {
        "code": code,
        "name": components[code].name,
        "pillar": pillar.name,
        "sub_pillar": sub_pillar.name,
        "lever": lever,
        "lever_ar": lever_ar,
    }
