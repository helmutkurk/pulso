"""Private exports: re-importable JSON and a complete database copy (synthetic data only)."""

import json
import sqlite3
import stat
from pathlib import Path

import pytest

from pulso.cli import main
from pulso.store import connect
from tests.test_health_import import event, record, write


@pytest.fixture(autouse=True)
def isolated_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))


def filled(tmp_path: Path) -> Path:
    db = tmp_path / "a.db"
    source = write(
        tmp_path / "in.json",
        [event(1), event(2, kind="car", habit=None, end_ts=1_700_000_600, revision=4)],
        [record(3, kind="question", resolved=True), record(4, note="Synthetic ü")],
    )
    assert main(["--db", str(db), "import-health", source]) == 0
    return db


def test_json_export_restores_into_an_empty_database(tmp_path: Path) -> None:
    db = filled(tmp_path)
    first = tmp_path / "out.json"
    assert main(["--db", str(db), "export-health", str(first)]) == 0
    assert stat.S_IMODE(first.stat().st_mode) == 0o600
    restored = tmp_path / "b.db"
    assert main(["--db", str(restored), "import-health", str(first)]) == 0
    second = tmp_path / "again.json"
    assert main(["--db", str(restored), "export-health", str(second)]) == 0
    assert json.loads(second.read_text()) == json.loads(first.read_text())
    assert [e["revision"] for e in json.loads(first.read_text())["events"]] == [1, 4]


def test_full_copy_includes_committed_wal(tmp_path: Path) -> None:
    db = filled(tmp_path)
    writer = connect(db)  # stays open so the change remains in the WAL
    writer.execute("INSERT INTO manual_naps VALUES ('2024-03-05', 1, 2)")
    copy = tmp_path / "copy.db"
    assert main(["--db", str(db), "export-full", str(copy)]) == 0
    writer.close()
    assert stat.S_IMODE(copy.stat().st_mode) == 0o600
    assert not list(tmp_path.glob("copy.db-*")) and not list(tmp_path.glob(".pulso-export-*"))
    conn = sqlite3.connect(copy)
    for table, count in (("day_events", 2), ("health_records", 2), ("manual_naps", 1)):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == count
    conn.close()


@pytest.mark.parametrize("command", ["export-health", "export-full"])
def test_exports_never_overwrite_or_create_a_database(tmp_path: Path, command: str) -> None:
    db = filled(tmp_path)
    existing = tmp_path / "keep"
    existing.write_text("untouched")
    assert main(["--db", str(db), command, str(existing)]) == 1
    assert existing.read_text() == "untouched"
    missing = tmp_path / "missing.db"
    assert main(["--db", str(missing), command, str(tmp_path / "new")]) == 1
    assert not missing.exists() and not (tmp_path / "new").exists()
    assert not list(tmp_path.glob(".pulso-export-*"))
