from __future__ import annotations

from io import BytesIO

import annex
import pytest

from innovation_index.api import create_app
from innovation_index.config import Settings
from innovation_index.demo.world import NEXT_YEAR
from innovation_index.library import Library

READS = [
    "/api/status",
    "/api/overview",
    "/api/pillars?target=2024&base=2021",
    "/api/comparison",
    "/api/indicator-info",
    "/api/indicator-info/1.1.1",
    "/api/trend/1.1.1",
    "/api/benchmark/indicator/1.1.1",
    "/api/benchmark/subpillar/Education",
    "/api/benchmark/pillar/Institutions",
    "/api/analytics/executive-report",
    "/api/data-quality",
]


@pytest.mark.parametrize("path", ["/", "/js/main.js", *READS])
def test_pages_and_endpoints_answer(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert "script-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_scripts_have_a_type_that_browsers_accept(client):
    assert client.get("/js/main.js").mimetype == "text/javascript"
    assert client.get("/css/styles.css").mimetype == "text/css"


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/api/overview?base=2025&target=2024", 400),
        ("/api/overview?base=soon", 400),
        ("/api/overview?base=%C2%B2", 400),
        ("/api/overview?target=1999", 404),
        ("/api/trend/9.9.9", 404),
        ("/api/benchmark/pillar/Nothing", 404),
        ("/api/nothing", 404),
        ("/../pyproject.toml", 404),
    ],
)
def test_wrong_requests_get_a_reason(client, path, status):
    response = client.get(path)
    assert response.status_code == status
    assert response.get_json()["error"]


@pytest.mark.parametrize("path", ["/api/analytics/advisor-chat", "/api/indicator/explain"])
def test_questions_are_answered_and_empty_ones_refused(client, path):
    question = {"question": "كيف يُحسب؟", "indicator_code": "1.1.1"}
    assert client.post(path, json=question).get_json()["answer"]
    for body in (None, {}, {"question": " "}):
        response = client.post(path, json=body)
        assert response.status_code == 400
        assert response.get_json()["error"]


def test_other_sites_cannot_change_data(own_client):
    headers = {"Origin": "https://example.com"}
    assert own_client.delete("/api/editions/2021", headers=headers).status_code == 403
    assert own_client.get("/api/status", headers={"Host": "example.com"}).status_code == 400
    assert (
        own_client.delete("/api/editions/2021", headers={"Origin": "http://localhost"}).status_code
        == 200
    )


def upload(client, content: bytes, name: str, **fields):
    data = {"file": (BytesIO(content), name), **fields}
    return client.post("/api/upload", data=data, content_type="multipart/form-data")


def test_the_sample_edition_can_be_uploaded(own_client):
    sample = own_client.get("/api/editions/sample")
    assert str(NEXT_YEAR) in sample.headers["Content-Disposition"]
    # Browsers may send a path. Only the last part is used, and never as a place to write to.
    response = upload(own_client, sample.data, f"..\\..\\demo-{NEXT_YEAR}.xlsx")
    assert response.status_code == 201
    assert own_client.get("/api/status").get_json()["active_year"] == NEXT_YEAR
    assert own_client.get("/api/overview").get_json()["total_indicators"] == 80
    assert own_client.delete(f"/api/editions/{NEXT_YEAR}").status_code == 200
    assert own_client.get("/api/status").get_json()["active_year"] == NEXT_YEAR - 1


def test_a_deleted_edition_shows_as_a_gap_until_the_reset(own_client):
    assert own_client.delete("/api/editions/2022").status_code == 200
    assert own_client.get("/api/status").get_json()["years_missing"] == [2022]
    assert own_client.post("/api/reset").status_code == 200
    assert own_client.get("/api/status").get_json()["years_missing"] == []


def test_another_index_asks_before_replacing(own_client, tmp_path):
    economies = [f"Q{e[1:]}" for e in annex.ECONOMIES]
    content = annex.write(tmp_path / "a.xlsx", economies=economies).read_bytes()
    refused = upload(own_client, content, "2024.xlsx")
    assert refused.status_code == 409
    assert refused.get_json()["needs_confirmation"]
    assert upload(own_client, content, "2024.xlsx", replace_all="yes").status_code == 201
    # One edition has nothing to compare with, and every section still opens.
    assert own_client.get("/api/status").get_json()["years_found"] == [2024]
    for path in ("overview", "pillars", "comparison", "analytics/executive-report", "data-quality"):
        assert own_client.get(f"/api/{path}").status_code == 200, path


@pytest.mark.parametrize(
    ("name", "fields"),
    [("notes.txt", {}), ("2024.xlsx", {}), ("index.xlsx", {}), ("", {})],
)
def test_wrong_uploads_are_refused(own_client, name, fields):
    response = upload(own_client, b"not a workbook", name, **fields)
    assert response.status_code == 400
    assert response.get_json()["error"]


def test_a_damaged_workbook_is_refused_with_a_reason(own_client, tmp_path):
    content = annex.write(tmp_path / "a.xlsx").read_bytes()
    middle = len(content) // 2
    damaged = content[:middle] + b"damaged" + content[middle + 7 :]
    response = upload(own_client, damaged, "2024.xlsx")
    assert response.status_code == 400
    assert "not a readable" in response.get_json()["error"]


def test_large_uploads_are_refused(demo_folder):
    app = create_app(Library(Settings(data_dir=demo_folder, max_upload_mb=1)))
    response = upload(app.test_client(), b"0" * (2 * 1024 * 1024), "2024.xlsx")
    assert response.status_code == 413
    assert "1 MB" in response.get_json()["error"]


def test_an_unexpected_error_does_not_leak_details(own_client, monkeypatch):
    def fail(*_):
        raise RuntimeError("secret detail")

    monkeypatch.setattr("innovation_index.api.results.quality.audit", fail)
    response = own_client.get("/api/data-quality")
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)
