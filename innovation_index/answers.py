"""Answers in Arabic to common questions, written from the stored figures.

There is no language model here. Each rule looks for a few words and fills in a sentence, so an
answer can only contain figures that the dashboard shows. The text is Markdown.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from html import escape

from . import comparison as c
from . import reports
from .analysis import Analysis
from .info import component_info
from .workbook import INDEX, INPUTS, OUTPUTS

HOME, FOR_HOME = "السعودية", "للسعودية"
_ORDINALS = {
    "الأول": 1, "الثاني": 2, "الثالث": 3, "الرابع": 4, "الخامس": 5, "السادس": 6, "السابع": 7,
    "الثامن": 8, "التاسع": 9, "العاشر": 10,
}  # fmt: skip
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_HARAKAT = re.compile("[\u064b-\u0652\u0640]")
_STATUS = {c.IMPROVED: "تحسّن", c.DECLINED: "تراجع", c.STABLE: "مستقر"}


def _clean(text: str) -> str:
    """One spelling for words that people write in several ways."""
    text = _HARAKAT.sub("", text.lower().translate(_DIGITS))
    for letters, letter in (("أإآ", "ا"), ("ة", "ه"), ("ى", "ي")):
        text = re.sub(f"[{letters}]", letter, text)
    return " ".join(text.split())


def _has(question: str, *words: str) -> bool:
    return any(_clean(word) in question for word in words)


def _bullets(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines)


def _place(row: dict) -> str:
    return f"**{escape(row['country'])}**: المرتبة #{row['rank']} بدرجة {row['score']}"


# -- one component -----------------------------------------------------------------------------


def explain(analysis: Analysis, code: str, year: int, question: str) -> str:
    info = component_info(analysis, code, year)
    stored = INDEX if info["level"] == "index" else info["code"]
    text = _clean(question)
    for rule in (_weight, _position, _leaders, _change, _own_result):
        answer = rule(analysis, stored, year, text)
        if answer:
            return answer
    parts = [
        f"**{escape(info['name'])}** ({info['code']})",
        escape(info["description_ar"] or info["description"]) or "لا يوجد وصف في ملف البيانات.",
    ]
    if _has(text, "حساب", "يحسب", "منهجيه", "طريقه", "كيف"):
        parts.append(f"**كيف يُحسب:** {escape(info['how_calculated_ar'])}")
    if _has(text, "مصدر", "source"):
        parts.append(f"**المصدر:** {escape(info['source'])}")
    if len(parts) == 2:
        parts.append(
            "يمكنك السؤال عن الوزن، أو الدول المتصدرة، أو أداء السعودية، أو التغير، أو المصدر."
        )
    return "\n\n".join(parts)


def _weight(analysis: Analysis, code: str, year: int, question: str) -> str | None:
    if not _has(question, "وزن", "اوزان", "weight"):
        return None
    shares = analysis.framework(year).effective_weights(
        analysis.indicator_scores(year, analysis.home)
    )
    if code not in shares:
        return f"لا توجد درجة {FOR_HOME} هنا، لذلك لا يدخل هذا المؤشر في درجتها العامة."
    weight = analysis.profile.weights.get(code, 1.0)
    return (
        f"وزنه داخل المستوى الأعلى **{weight:g}**، ويمثل **{shares[code]:.2%}** "
        f"من الدرجة العامة {FOR_HOME} في إصدار {year}."
    )


def _position(analysis: Analysis, code: str, year: int, question: str) -> str | None:
    if not _has(question, "مركز", "مرتبه", "ترتيب", "دوله", "من هو", "من هي", "rank"):
        return None
    match = re.search(r"(?<!\d)([1-9]\d{0,2})(?!\d)", question)
    position = int(match[1]) if match else None
    if position is None:
        words = re.split(r"\W+", question)
        found = [n for word, n in _ORDINALS.items() if _clean(word) in words]
        position = found[0] if found else None
    if position is None:
        return None
    rows = reports.ranking(analysis, code, year)
    exact = [row for row in rows if row["rank"] == position]
    if exact:
        return _bullets([_place(row) for row in exact])
    if position > len(rows):
        return f"عدد الدول المصنفة في هذا المؤشر {len(rows)} فقط."
    return f"لا توجد دولة في المرتبة #{position} بسبب تعادل في المراتب التي قبلها."


def _leaders(analysis: Analysis, code: str, year: int, question: str) -> str | None:
    if not _has(question, "متصدر", "صداره", "افضل", "اعلي", "اوائل", "top", "lead"):
        return None
    rows = reports.ranking(analysis, code, year)[:5]
    return f"الدول المتصدرة في إصدار {year}:\n\n" + _bullets([_place(row) for row in rows])


def _change(analysis: Analysis, code: str, year: int, question: str) -> str | None:
    if not _has(
        question, "تغير", "تحسن", "تراجع", "تطور", "مقارنه بالسابق", "العام الماضي", "change"
    ):
        return None
    base = reports.previous_year(analysis, year)
    if base is None:
        return "لا يوجد إصدار سابق للمقارنة."
    if code.count(".") < 2:
        before, after = (analysis.ranks(y).get(code, {}).get(analysis.home) for y in (base, year))
        if before is None or after is None:
            return "لا توجد نتيجة في أحد الإصدارين."
        return f"كانت المرتبة #{before} في إصدار {base} وأصبحت #{after} في إصدار {year}."
    cid = analysis.tenant(year, code)
    row = next(r for r in analysis.compare(analysis.home, base, year) if r.canonical_id == cid)
    if row.verdict.status == c.NEW:
        return f"هذا المؤشر جديد في إصدار {year}، ولا توجد له نتيجة سابقة."
    if row.verdict.movement is None:
        return (
            f"لا يمكن مقارنة نتيجة {year} بنتيجة {base}، بسبب تغير المنهجية أو غياب بيانات جديدة."
        )
    return (
        f"**{_STATUS[row.verdict.status]}**: المرتبة #{row.base.rank} في إصدار {base}، "
        f"و#{row.target.rank} في إصدار {year}، وتغيرت الدرجة {row.verdict.score_change:+.1f} نقطة."
    )


def _own_result(analysis: Analysis, code: str, year: int, question: str) -> str | None:
    if not _has(
        question, "السعوديه", "المملكه", "اداء", "ترتيب", "درجه", "خليج", "العشرين", "saudi"
    ):
        return None
    rows = reports.ranking(analysis, code, year)
    own = next((row for row in rows if row["iso3"] == analysis.home), None)
    if own is None:
        return f"لا توجد نتيجة مصنفة {FOR_HOME} في إصدار {year}."
    lines = [
        f"المرتبة: **#{own['rank']}** من {len(rows)} دولة",
        f"الدرجة: **{own['score']}** من 100",
    ]
    if code.count(".") == 2:
        reading = analysis.readings(analysis.home)[year, analysis.tenant(year, code)]
        if reading.value is not None:
            lines.append(f"القيمة الخام: **{reports.report_value(reading)}**")
    for group, name in (("GCC", "دول الخليج"), ("G20", "مجموعة العشرين")):
        mean = reports.group_average(analysis, group, code, year)
        if mean is not None:
            lines.append(f"متوسط {name}: **{mean:.1f}**")
    return f"أداء {HOME} في إصدار {year}:\n\n" + _bullets(lines)


# -- the executive report ------------------------------------------------------------------------


def advise(analysis: Analysis, year: int, question: str) -> str:
    text = _clean(question)
    rules: list[tuple[tuple[str, ...], Callable[[Analysis, int], str]]] = [
        (("فجوه", "كفاءه", "مدخلات والمخرجات", "تحويل"), _gap),
        (("اسرع", "مكاسب", "سريعه", "quick"), _fastest),
        (("وزن", "تاثير", "معوقات", "اضعف", "تراجع", "drag"), _heaviest),
    ]
    for words, rule in rules:
        if _has(text, *words):
            return rule(analysis, year)
    return "\n\n".join(rule(analysis, year) for _, rule in rules)


def _fastest(analysis: Analysis, year: int) -> str:
    wins = reports.quick_wins(analysis, year)
    outputs = [win for win in wins if win["code"][0] in "67"][:3]
    if not outputs:
        return "لا توجد مؤشرات مخرجات قريبة من أول 30 دولة في هذا الإصدار."
    lines = [
        f"**{win['code']} {escape(win['name'])}**: المرتبة #{win['current_rank']}، "
        f"وينقصها {win['pts_to_top_30']} نقطة لدخول أول 30. مجال التدخل المقترح: {win['lever_ar']}."
        for win in outputs
    ]
    return "**أقرب مؤشرات المخرجات إلى أول 30 دولة**\n\n" + _bullets(lines)


def _heaviest(analysis: Analysis, year: int) -> str:
    lines = [
        f"**{row['code']} {escape(row['name'])}**: المرتبة #{row['rank']}. رفع درجته "
        f"{reports.SCENARIO_POINTS} نقطة يضيف {row['pillar_drag_impact']} نقطة إلى ركيزته. "
        f"مجال التدخل المقترح: {row['lever_ar']}."
        for row in sorted(
            reports.drags(analysis, year)[: reports.LIST_LENGTH],
            key=lambda row: -row["pillar_drag_impact"],
        )[:4]
    ]
    return "**المؤشرات المتأخرة الأعلى تأثيراً على ركائزها**\n\n" + _bullets(lines)


def _gap(analysis: Analysis, year: int) -> str:
    result = reports.efficiency(analysis, year)
    if result is None:
        return "لا توجد درجات كافية لحساب معدل التحويل في هذا الإصدار."
    components = analysis.components(year)
    scores = analysis.scores(year)
    weakest = min(
        (code for code, x in components.items() if x.parent == OUTPUTS and code in scores),
        key=lambda code: scores[code].get(analysis.home, 100),
    )
    return (
        "**قراءة فجوة الكفاءة**\n\n"
        + _bullets(
            [
                f"{escape(components[INPUTS].name)}: المرتبة #{result['input_rank']} "
                f"بدرجة {result['input_score']}.",
                f"{escape(components[OUTPUTS].name)}: المرتبة #{result['output_rank']} "
                f"بدرجة {result['output_score']}.",
                f"معدل التحويل {result['efficiency_ratio']}، وترتيبه "
                f"#{result['ratio_rank']} من {result['ranked']} دولة.",
            ]
        )
        + f"\n\nالركيزة الأضعف في المخرجات هي **{escape(components[weakest].name)}** "
        f"بدرجة {scores[weakest][analysis.home]:.1f}."
    )
