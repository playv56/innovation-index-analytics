"""Read endpoints: the dashboard, the benchmark dialogs, explanations and data quality."""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import wraps

from flask import Blueprint, current_app, jsonify, request

from .. import answers, detail, info, quality, reports
from ..analysis import Analysis, UnknownError

routes = Blueprint("results", __name__)


def _reads(view: Callable) -> Callable:
    """Hand the analysis to an endpoint. Its figures belong together, so an upload has to wait."""

    @wraps(view)
    def run(**arguments):
        with current_app.extensions["library"].reading() as analysis:
            return view(analysis, **arguments)

    return run


def _year(analysis: Analysis, value: object, name: str) -> int | None:
    if value in (None, ""):
        return None
    if not re.fullmatch(r"[0-9]{4}", str(value)):
        raise ValueError(f"'{name}' must be a year.")
    if int(value) not in analysis.years:
        raise UnknownError(f"There is no {value} edition.")
    return int(value)


def _target(analysis: Analysis) -> int:
    return _year(analysis, request.args.get("target"), "target") or analysis.years[-1]


def _editions(analysis: Analysis) -> tuple[int | None, int]:
    """Baseline and target. They default to the newest edition and the one before the target."""
    target = _target(analysis)
    base = _year(analysis, request.args.get("base"), "base")
    if base is None:
        base = reports.previous_year(analysis, target)
    elif base >= target:
        raise ValueError("The baseline must be earlier than the target edition.")
    return base, target


def _question() -> tuple[dict, str]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValueError("The request needs a JSON object.")
    question = str(body.get("question") or "").strip()
    if not question:
        raise ValueError("Write a question first.")
    return body, question[:500]


@routes.get("/status")
@_reads
def status(analysis: Analysis):
    return jsonify({**reports.status(analysis), **quality.mass_mint(analysis)})


@routes.get("/overview")
@_reads
def overview(analysis: Analysis):
    return jsonify(reports.overview(analysis, *_editions(analysis)))


@routes.get("/pillars")
@_reads
def pillars(analysis: Analysis):
    return jsonify(reports.pillars(analysis, *_editions(analysis)))


@routes.get("/comparison")
@_reads
def comparison(analysis: Analysis):
    return jsonify(reports.comparison(analysis, *_editions(analysis)))


@routes.get("/indicator-info")
@_reads
def all_info(analysis: Analysis):
    year = _target(analysis)
    indicators = info.all_info(analysis, year)
    return jsonify(year=year, indicators=indicators, count=len(indicators))


@routes.get("/indicator-info/<code>")
@_reads
def component_info(analysis: Analysis, code: str):
    return jsonify(info.component_info(analysis, code, _target(analysis)))


@routes.get("/trend/<code>")
@_reads
def trend(analysis: Analysis, code: str):
    return jsonify(detail.trend(analysis, code, *_editions(analysis)))


@routes.get("/benchmark/indicator/<code>")
@_reads
def benchmark_indicator(analysis: Analysis, code: str):
    return jsonify(detail.benchmark_indicator(analysis, code, *_editions(analysis)))


@routes.get("/benchmark/subpillar/<path:name>")
@_reads
def benchmark_sub_pillar(analysis: Analysis, name: str):
    return jsonify(detail.benchmark_sub_pillar(analysis, name, _target(analysis)))


@routes.get("/benchmark/pillar/<path:name>")
@_reads
def benchmark_pillar(analysis: Analysis, name: str):
    return jsonify(detail.benchmark_pillar(analysis, name, _target(analysis)))


@routes.get("/analytics/executive-report")
@_reads
def executive_report(analysis: Analysis):
    return jsonify(reports.executive_report(analysis, _target(analysis)))


@routes.post("/analytics/advisor-chat")
@_reads
def advisor_chat(analysis: Analysis):
    body, question = _question()
    year = _year(analysis, body.get("target_year"), "target_year") or analysis.years[-1]
    return jsonify(answer=answers.advise(analysis, year, question))


@routes.post("/indicator/explain")
@_reads
def explain(analysis: Analysis):
    body, question = _question()
    year = _year(analysis, body.get("year"), "year") or analysis.years[-1]
    code = str(body.get("indicator_code") or "")
    return jsonify(answer=answers.explain(analysis, code, year, question))


@routes.get("/data-quality")
@_reads
def data_quality(analysis: Analysis):
    return jsonify(quality.audit(analysis))
