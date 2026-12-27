"""The web application: JSON endpoints and the static interface."""

from __future__ import annotations

import logging
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from ..analysis import UnknownError
from ..library import Library
from . import editions, results

logger = logging.getLogger(__name__)

WEB_FOLDER = Path(__file__).resolve().parent.parent / "web"
CONTENT_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)


# Windows takes file types from the registry, which often labels scripts as plain text. Browsers
# refuse to run a module that is served that way.
for _type, _suffix in (("text/javascript", ".js"), ("text/css", ".css"), ("font/woff2", ".woff2")):
    mimetypes.add_type(_type, _suffix)


def create_app(library: Library) -> Flask:
    app = Flask(__name__, static_folder=str(WEB_FOLDER), static_url_path="/")
    app.config.update(
        MAX_CONTENT_LENGTH=library.settings.max_upload_mb * 1024 * 1024,
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    app.json.sort_keys = False
    app.extensions["library"] = library
    app.register_blueprint(results.routes, url_prefix="/api")
    app.register_blueprint(editions.routes, url_prefix="/api")

    @app.get("/")
    def index() -> Response:
        return app.send_static_file("index.html")

    @app.before_request
    def refuse_other_sites() -> tuple[Response, int] | None:
        """The app has no login, so another site open in the browser must not change its data."""
        origin = request.headers.get("Origin")
        if request.method not in ("GET", "HEAD") and origin:
            if urlsplit(origin).netloc != request.host:
                return _error("Requests from other sites are not accepted.", 403)
        return None

    @app.after_request
    def add_headers(response: Response) -> Response:
        response.headers["Content-Security-Policy"] = CONTENT_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        # Files change when the app is updated, so the browser asks again each time.
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.errorhandler(UnknownError)
    def unknown(error: UnknownError):
        return _error(str(error), 404)

    @app.errorhandler(ValueError)
    def invalid(error: ValueError):
        return _error(str(error), 400)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_: RequestEntityTooLarge):
        return _error(f"The file is larger than {library.settings.max_upload_mb} MB.", 413)

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        return _error(error.description or error.name, error.code or 500)

    @app.errorhandler(Exception)
    def unexpected(error: Exception):
        logger.exception("Unhandled error on %s", request.path, exc_info=error)
        return _error("Something went wrong. The server log has the details.", 500)

    return app


def _error(message: str, status: int) -> tuple[Response, int]:
    return jsonify(error=message), status
