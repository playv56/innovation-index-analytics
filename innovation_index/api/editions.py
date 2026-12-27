"""Endpoints that change stored data: upload, delete and reset."""

from __future__ import annotations

from io import BytesIO
from pathlib import PurePosixPath

from flask import Blueprint, current_app, jsonify, request, send_file

from ..library import DifferentDataError, Library

routes = Blueprint("editions", __name__)


def _library() -> Library:
    return current_app.extensions["library"]


@routes.post("/upload")
def upload_edition():
    file = request.files.get("file")
    # Only the last part of the name is kept, and only to find the edition year.
    name = PurePosixPath((file.filename or "").replace("\\", "/")).name if file else ""
    if not file or not name:
        raise ValueError("Choose a workbook first.")
    if not name.lower().endswith(".xlsx"):
        raise ValueError("The file must be an .xlsx workbook.")
    try:
        report = _library().ingest(
            BytesIO(file.read()), name, replace_all=request.form.get("replace_all") == "yes"
        )
    except DifferentDataError:
        message = "This workbook covers other economies than the stored editions."
        return jsonify(error=message, needs_confirmation=True), 409
    done = "replaced" if report.replaced else "appended"
    return jsonify(message=f"Edition {report.year} {done} successfully!", year=report.year), 201


@routes.delete("/editions/<int:year>")
def delete_edition(year: int):
    _library().delete_edition(year)
    return jsonify(message=f"GII {year} deleted.")


@routes.post("/reset")
def reset():
    _library().reset()
    return jsonify(message="The demo data is back.")


@routes.get("/editions/sample")
def sample_edition():
    """The next demo edition, which the stored crosswalk knows nothing about."""
    from ..demo.workbooks import write_editions
    from ..demo.world import NEXT_YEAR, World, sample_name

    book = BytesIO()
    write_editions([World().edition(NEXT_YEAR)], book)
    book.seek(0)
    return send_file(book, as_attachment=True, download_name=sample_name(NEXT_YEAR))
