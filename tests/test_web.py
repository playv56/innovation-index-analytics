"""Checks on the interface files that do not need a browser."""

from __future__ import annotations

import re

from innovation_index.api import WEB_FOLDER

SCRIPTS = sorted((WEB_FOLDER / "js").glob("*.js"))
STYLES = sorted(WEB_FOLDER.rglob("*.css"))
PAGE = (WEB_FOLDER / "index.html").read_text(encoding="utf-8")


def test_linked_files_exist():
    links = re.findall(r'(?:src|href)="([^"#]+)"', PAGE)
    assert links
    for link in links:
        assert (WEB_FOLDER / link).is_file(), link
    for style in STYLES:
        for link in re.findall(r"url\(([^)]+)\)", style.read_text(encoding="utf-8")):
            link = link.strip("\"'").split("?")[0].split("#")[0]
            if not link.startswith("data:"):
                assert (style.parent / link).is_file(), link


def test_every_script_is_loaded():
    assert {path.name for path in SCRIPTS} == set(re.findall(r'src="js/([^"]+)"', PAGE))


def test_ids_are_unique():
    ids = re.findall(r'\sid="([^"]+)"', PAGE)
    assert len(ids) == len(set(ids))


def test_no_inline_handlers():
    """The content policy blocks them, so such a button would do nothing."""
    for path in [*SCRIPTS, WEB_FOLDER / "index.html"]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\son(click|change|input|submit|load|error)=[\"']", text), path


def test_nothing_is_loaded_from_another_site():
    for path in [*SCRIPTS, *STYLES, WEB_FOLDER / "index.html"]:
        addresses = re.findall(r"https?://[^\s'\"]+", path.read_text(encoding="utf-8"))
        assert set(addresses) <= {"http://www.w3.org/2000/svg"}, path
