"""What each component of the index measures and how its score is worked out, for the info panel."""

from __future__ import annotations

from .analysis import Analysis, UnknownError
from .breaks import spearman
from .workbook import INDEX, Component

#: The interface calls the whole index by this code.
INDEX_LABEL = "GII"
_SCALE = {
    False: "(القيمة − أدنى قيمة) ÷ (أعلى قيمة − أدنى قيمة) × 100",
    True: "(أعلى قيمة − القيمة) ÷ (أعلى قيمة − أدنى قيمة) × 100، لأن القيمة الأقل أفضل",
}


def component_info(analysis: Analysis, code: str, year: int) -> dict:
    code = INDEX if code == INDEX_LABEL else code
    component = analysis.components(year).get(code)
    if component is None:
        raise UnknownError(f"There is no component {code} in the {year} edition.")
    return _info(analysis, component, year)


def all_info(analysis: Analysis, year: int) -> dict[str, dict]:
    rows = (_info(analysis, component, year) for component in analysis.components(year).values())
    return {row["code"]: row for row in rows}


def _info(analysis: Analysis, component: Component, year: int) -> dict:
    demo = any(e.is_demo for e in analysis.store.editions() if e.year == year)
    return {
        "code": INDEX_LABEL if component.code == INDEX else component.code,
        "name": component.name,
        "level": component.level,
        "description": component.description,
        "description_ar": component.description_ar,
        "how_calculated_ar": how_calculated(analysis, component, year),
        "source": component.source or "Worked out from the scores one level below",
        "gii_edition": f"Edition {year}" + (", invented demo data" if demo else ""),
        "weight_in_parent": analysis.profile.weights.get(component.code, 1.0),
    }


def how_calculated(analysis: Analysis, component: Component, year: int) -> str:
    if component.level == "indicator":
        scale = _SCALE[lower_is_better(analysis, component.code, year)]
        return f"تحوّل القيمة الخام إلى درجة من 100 داخل كل إصدار: {scale}."
    children = [c for c in analysis.components(year).values() if c.parent == component.code]
    weights = {c.code: analysis.profile.weights.get(c.code, 1.0) for c in children}
    kind = "متوسط بسيط" if len(set(weights.values())) == 1 else "متوسط مرجّح"
    parts = "، ".join(
        f"«{c.name}»" + (f" بوزن {weights[c.code]:g}" if weights[c.code] != 1 else "")
        for c in children
    )
    return f"{kind} للدرجات التالية: {parts}. وإذا غابت درجة توزع وزنها على البقية."


def lower_is_better(analysis: Analysis, code: str, year: int) -> bool:
    """Workbooks do not say which way an indicator points, but values and ranks show it."""
    results = [r for r in analysis.store.results(year, code) if r.rank and r.value is not None]
    rho = spearman([r.value for r in results], [r.rank for r in results]) if results else None
    return rho is not None and rho > 0
