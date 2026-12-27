from __future__ import annotations

import socket
import sqlite3
from contextlib import closing

import pytest

from innovation_index import __main__ as start


def run(monkeypatch, *arguments: str) -> list[dict]:
    """Start with these arguments, up to the point where the server would block."""
    served = []
    monkeypatch.setattr("sys.argv", ["innovation_index", *arguments])
    monkeypatch.setattr(start, "serve", lambda app, **options: served.append(options))
    start.main()
    return served


@pytest.fixture
def free_port() -> int:
    with socket.socket() as probe:
        probe.bind((start.HOST, 0))
        return probe.getsockname()[1]


def test_the_server_listens_on_this_computer_only(monkeypatch, library, free_port):
    folder = str(library.settings.data_dir)
    served = run(monkeypatch, "--data-dir", folder, "--port", str(free_port))
    assert (served[0]["host"], served[0]["port"]) == ("127.0.0.1", free_port)


def test_a_used_port_is_reported_before_any_work(monkeypatch, tmp_path, capsys):
    with socket.socket() as other:
        other.bind((start.HOST, 0))
        other.listen()
        port = other.getsockname()[1]
        with pytest.raises(SystemExit):
            run(monkeypatch, "--data-dir", str(tmp_path / "data"), "--port", str(port))
    assert "--port" in capsys.readouterr().err
    assert not (tmp_path / "data").exists()


def test_a_damaged_id_stops_the_start_with_a_message(monkeypatch, library, free_port, capsys):
    with closing(sqlite3.connect(library.settings.database)) as db, db:
        db.execute("UPDATE components SET canonical_id = 'x' WHERE year = 2024 AND code = '4.1.1'")
    with pytest.raises(SystemExit) as stopped:
        run(monkeypatch, "--data-dir", str(library.settings.data_dir), "--port", str(free_port))
    assert stopped.value.code == 1
    assert "2024 4.1.1" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["crosswalk.json", "profile.json"])
def test_a_damaged_file_stops_the_start_with_a_message(
    monkeypatch, library, free_port, capsys, name
):
    (library.settings.data_dir / name).write_text("{", encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        run(monkeypatch, "--data-dir", str(library.settings.data_dir), "--port", str(free_port))
    assert stopped.value.code == 1
    assert f"{name} could not be read" in capsys.readouterr().err
