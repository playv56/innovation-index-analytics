from __future__ import annotations

import pytest

from innovation_index import reports
from innovation_index.answers import advise, explain
from innovation_index.detail import benchmark_indicator, benchmark_pillar
from innovation_index.info import all_info, lower_is_better
from innovation_index.scoring import Framework, competition_ranks

TREE = {"INDEX": None, "IN": "INDEX", "OUT": "INDEX", "1": "IN", "6": "OUT", "7": "OUT"}


def test_missing_scores_leave_the_weight_to_their_siblings():
    tree = Framework(TREE, {"7": 3.0})
    assert tree.aggregate({"1": 10, "6": 20, "7": 40})["OUT"] == pytest.approx(35)
    assert tree.aggregate({"1": 10, "6": 20})["INDEX"] == pytest.approx(15)
    weights = tree.effective_weights({"1": 10, "6": 20, "7": 40})
    assert (weights["1"], weights["6"], weights["7"]) == pytest.approx((0.5, 0.125, 0.375))
    assert "7" not in tree.effective_weights({"1": 10, "6": 20})


def test_equal_scores_share_a_rank():
    assert competition_ranks({"a": 5, "b": 9, "c": 5, "d": 1}) == {"a": 2, "b": 1, "c": 2, "d": 4}


def test_counts_match_the_listed_indicators(analysis):
    result = reports.comparison(analysis, 2024, 2025)
    counts, rows = result["counts"], result["results"]
    assert sum(counts.values()) - counts["stable_comparable"] == len(rows)
    assert counts["stable_comparable"] < counts["stable"]
    for row in rows:
        if not row["comparable"]:
            assert (row["delta_rank"], row["delta_score"]) == (None, None)
    refused = [row for row in rows if "NOT_COMPARABLE" in row["secondary_flags"]]
    assert {row["status"] for row in refused} == {"stable"}


def test_the_overview_shows_the_home_economy_among_its_neighbours(analysis):
    result = reports.overview(analysis, 2024, 2025)
    corridor = result["rank_peer_corridor"]
    assert len(corridor) == 11
    assert [row["is_saudi"] for row in corridor].index(True) == 5
    assert corridor[5]["rank"] == result["overall_rank"]
    assert [row["rank"] for row in corridor] == sorted(row["rank"] for row in corridor)
    members = analysis.profile.peer_groups["G20"]
    scores = analysis.scores(2025)["INDEX"]
    average = sum(scores[member] for member in members) / len(members)
    assert result["g20_average_score"] == pytest.approx(average, abs=0.05)


def test_all_80_indicators_sit_in_seven_pillars(analysis):
    pillars = reports.pillars(analysis, 2024, 2025)["pillars"]
    assert len(pillars) == 7
    subs = [sub for pillar in pillars for sub in pillar["sub_pillars"]]
    assert (len(subs), sum(len(sub["indicators"]) for sub in subs)) == (21, 80)


def test_quick_wins_measure_the_distance_to_rank_30(analysis):
    wins = reports.quick_wins(analysis, 2025)
    scores = analysis.scores(2025)
    for win in wins:
        field = sorted(scores[win["code"]].values(), reverse=True)
        assert win["current_rank"] > 30
        gap = field[29] - scores[win["code"]][analysis.home]
        assert win["pts_to_top_30"] == pytest.approx(max(0.1, gap), abs=0.05)
    gaps = [win["pts_to_top_30"] for win in wins]
    assert gaps == sorted(gaps)


def test_drags_start_with_the_worst_rank(analysis):
    rows = reports.drags(analysis, 2025)
    ranks = [row["rank"] for row in rows]
    assert ranks == sorted(ranks, reverse=True)
    assert all(row["pillar_drag_impact"] >= 0 for row in rows)


def test_the_efficiency_ratio_compares_outputs_with_inputs(analysis):
    result = reports.efficiency(analysis, 2025)
    scores, home = analysis.scores(2025), analysis.home
    assert result["efficiency_ratio"] == round(scores["OUT"][home] / scores["IN"][home], 2)
    assert result["rank_gap"] == result["output_rank"] - result["input_rank"]


def test_the_benchmark_dialog_lists_whole_peer_groups(analysis):
    result = benchmark_indicator(analysis, "1.1.2", 2024, 2025)
    assert len(result["gcc_benchmark"]["countries"]) == 6
    assert len(result["g20_benchmark"]["countries"]) == 19
    assert [row["rank"] for row in result["top_3_leaders"]] == [1, 2, 3]
    pillar = benchmark_pillar(analysis, "Institutions", 2025)
    assert [series["country"] for series in pillar["datasets"]] == [
        "Saudi Arabia",
        "G20",
        "GCC",
        "Top 3",
    ]
    assert pillar["historical_trends"]["years"] == analysis.years


def test_the_direction_of_an_indicator_is_read_from_the_figures(analysis):
    assert lower_is_better(analysis, "2.1.5", 2025)
    assert not lower_is_better(analysis, "2.1.3", 2025)


def test_every_component_is_explained(analysis):
    entries = all_info(analysis, 2025)
    assert len(entries) == 80 + 21 + 7 + 3
    assert all(entry["description_ar"] for entry in entries.values())


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("ما وزن هذا المؤشر؟", "وزنه"),
        ("مَن في المرتبة ٣؟", "#3"),
        ("من هي الدول المتصدرة؟", "الدول المتصدرة في إصدار 2025"),
        ("هل تراجعنا؟", "#16 في إصدار 2025"),
        ("كيف أداء السعودية؟", "متوسط دول الخليج"),
        ("ما المصدر؟", "المصدر:"),
        ("كيف يُحسب؟", "كيف يُحسب"),
        ("مرحبا", "يمكنك السؤال"),
    ],
)
def test_questions_reach_the_right_rule(analysis, question, expected):
    assert expected in explain(analysis, "1.1.2", 2025, question)


def test_a_refused_comparison_is_refused_in_answers_too(analysis):
    code = analysis.slots["environmental_performance"][2025]
    assert "لا يمكن مقارنة" in explain(analysis, code, 2025, "هل تحسن؟")


def test_names_from_a_workbook_are_escaped_in_answers(analysis, monkeypatch):
    monkeypatch.setattr(
        "innovation_index.answers.component_info",
        lambda *_: {
            "level": "indicator",
            "code": "1.1.2",
            "name": "<b>x",
            "description_ar": "<img src=x>",
            "description": "",
        },
    )
    answer = explain(analysis, "1.1.2", 2025, "مرحبا")
    assert "<" not in answer


@pytest.mark.parametrize(
    ("question", "heading"),
    [
        ("تفسير فجوة الكفاءة", "قراءة فجوة الكفاءة"),
        ("ما هي المؤشرات الثلاثة الأسرع رفعاً؟", "أقرب مؤشرات المخرجات"),
        ("المؤشرات ذات التأثير الوزني الأعلى", "المؤشرات المتأخرة"),
    ],
)
def test_the_adviser_answers_the_suggested_questions(analysis, question, heading):
    assert advise(analysis, 2025, question).startswith(f"**{heading}")


def test_an_open_question_gets_the_whole_picture(analysis):
    answer = advise(analysis, 2025, "ماذا نفعل؟")
    assert answer.count("\n\n**") == 2
