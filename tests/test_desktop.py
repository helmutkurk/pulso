import json
import sys
from pathlib import Path

import pytest

from pulso import desktop
from pulso.cli import main


def test_status_json_shape(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = str(tmp_path / "p.db")
    assert main(["--db", db, "status", "--json"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert set(status) == {"database", "schema", "counts", "hr_range", "collection"}
    assert status["database"] == db
    assert status["counts"]["hr_1hz"] == 0
    assert status["hr_range"] is None


def test_export_json_shape(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = str(tmp_path / "p.db")
    args = ["--db", db, "export", "--json", "--from", "2024-01-01", "--to", "2024-01-07"]
    assert main(args) == 0
    listing = json.loads(capsys.readouterr().out)
    assert set(listing) == {"timezone", "from", "to", "days"}
    assert (listing["from"], listing["to"], listing["days"]) == ("2024-01-01", "2024-01-07", [])


@pytest.mark.parametrize("command", [["status"], ["export"]])
def test_unreadable_database_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    broken = tmp_path / "broken.db"
    broken.write_text("not a database " * 100, encoding="utf-8")
    assert main(["--db", str(broken), *command, "--json"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith(f"pulso {command[0]}:")


def test_export_rejects_bad_date(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--db", str(tmp_path / "p.db"), "export", "--json", "--from", "x"]) == 1
    assert "YYYY-MM-DD" in capsys.readouterr().err


def test_window_prefers_omarchy_launcher(monkeypatch: pytest.MonkeyPatch) -> None:
    present = {"omarchy-launch-webapp", "chromium"}
    monkeypatch.setattr(
        desktop.shutil, "which", lambda name: f"/bin/{name}" if name in present else None
    )
    assert desktop.window_commands("http://127.0.0.1:8765/") == [
        ["/bin/omarchy-launch-webapp", "http://127.0.0.1:8765/"],
        ["/bin/chromium", "--app=http://127.0.0.1:8765/"],
    ]


def test_open_window_falls_back_after_a_failing_launcher(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    marker = tmp_path / "opened"
    ok = [sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"]
    fail = [sys.executable, "-c", "raise SystemExit(1)"]
    monkeypatch.setattr(desktop, "window_commands", lambda url: [fail, ok])
    desktop.open_window("http://127.0.0.1:8765/")
    assert marker.exists()


def test_open_without_browser_reports_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(desktop, "ensure_server", lambda port, db: None)
    monkeypatch.setattr(desktop, "window_commands", lambda url: [])
    monkeypatch.setattr(desktop, "notify", lambda message: None)
    assert main(["--db", str(tmp_path / "p.db"), "open"]) == 1
    assert "install Chromium" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("unit", "db", "spawned"), [(True, None, 0), (False, None, 1), (True, "other.db", 1)]
)
def test_ensure_server_uses_the_unit_only_for_the_defaults(
    monkeypatch: pytest.MonkeyPatch, unit: bool, db: str | None, spawned: int
) -> None:
    monkeypatch.delenv("PULSO_DB", raising=False)
    starts: list[tuple[int, str | None]] = []
    monkeypatch.setattr(desktop, "_start_service", lambda: unit)
    monkeypatch.setattr(desktop, "_spawn_server", lambda port, path: starts.append((port, path)))
    answers = iter([False, True])
    desktop.ensure_server(desktop.DEFAULT_PORT, db, running=lambda port: next(answers))
    assert len(starts) == spawned


def test_ensure_server_gives_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(desktop, "_start_service", lambda: True)
    monkeypatch.delenv("PULSO_DB", raising=False)
    with pytest.raises(desktop.DesktopError, match="journalctl"):
        desktop.ensure_server(desktop.DEFAULT_PORT, None, running=lambda port: False, timeout_s=0)
