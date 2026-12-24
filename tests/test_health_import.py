"""Health import: all or nothing, dry run and private messages (synthetic data only)."""

import json
import sqlite3
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from pulso.cli import main
from pulso.store import connect

SECRET = "synthetic-secret-text"


@pytest.fixture(autouse=True)
def isolated_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))


def uid(number: int) -> str:
    return str(UUID(int=number))


def event(number: int, **changes: Any) -> dict[str, Any]:
    base = {"id": uid(number), "kind": "habit", "habit": "Example habit", "start_ts": 1_700_000_000}
    return {**base, **changes}


def record(number: int, **changes: Any) -> dict[str, Any]:
    base = {
        "id": uid(number),
        "kind": "condition",
        "name": "Example condition",
        "source": "Synthetic card",
        "information_date": "2024-01-02",
        "verification": "documented",
    }
    return {**base, **changes}


def write(path: Path, events: list[Any], records: list[Any]) -> str:
    path.write_text(json.dumps({"version": 1, "events": events, "records": records}))
    return str(path)


def rows(db: Path) -> tuple[int, int, int]:
    conn = connect(db)
    out = tuple(
        conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("day_events", "health_records", "journal_habits")
    )
    conn.close()
    return out[0], out[1], out[2]


def test_import_twice_resolves_habits_by_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "a.db"
    conn = connect(db)
    before = conn.execute("SELECT COUNT(*) FROM journal_habits").fetchone()[0]
    conn.close()
    source = write(
        tmp_path / "in.json",
        [event(1), event(2, habit="EXAMPLE HABIT"), event(1)],
        [record(3, note=SECRET)],
    )
    args = ["--db", str(db), "import-health", source]
    assert main(args) == 0
    assert "events new 2, skipped 1; records new 1" in capsys.readouterr().out
    assert rows(db) == (2, 1, before + 1)
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "events new 0, skipped 3; records new 0, skipped 1; habits created 0" in out
    assert SECRET not in out
    assert rows(db) == (2, 1, before + 1)


def test_zero_events_are_accepted(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    assert main(["--db", str(db), "import-health", write(tmp_path / "in.json", [], [])]) == 0
    assert rows(db)[:2] == (0, 0)


@pytest.mark.parametrize(
    ("events", "records", "message"),
    [
        ([event(1), event(1, note=SECRET)], [], "events[1].id"),
        ([event(1)], [record(2, information_date="2999-01-01")], "records[0].information_date"),
        ([event(1, start_ts=4_000_000_000)], [], "events[0].start_ts"),
        ([event(1, habit_id=1)], [], "events[0].habit_id"),
        ([event(1, habit=None)], [], "events[0].habit"),
        ([event(1, kind="car")], [], "events[0].habit"),
        ([], [record(1, **{SECRET: SECRET})], "records[0].unexpected field"),
        ([], [record(1, event_date=SECRET)], "records[0].event_date"),
        ([], [{k: v for k, v in record(1).items() if k != "id"}], "records[0].id"),
        ([SECRET], [], "events[0].expected an object"),
    ],
)
def test_one_bad_entry_rolls_back_the_whole_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    events: list[Any],
    records: list[Any],
    message: str,
) -> None:
    db = tmp_path / "a.db"
    before = rows(db)
    source = write(tmp_path / "in.json", events, records)
    assert main(["--db", str(db), "import-health", source]) == 1
    err = capsys.readouterr().err
    assert message in err and SECRET not in err
    assert rows(db) == before


def test_divergent_stored_uuid_aborts(tmp_path: Path) -> None:
    db = tmp_path / "a.db"
    assert main(["--db", str(db), "import-health", write(tmp_path / "1", [], [record(1)])]) == 0
    second = write(tmp_path / "2", [], [record(2), record(1, name="Other example")])
    assert main(["--db", str(db), "import-health", second]) == 1
    assert rows(db)[1] == 1


@pytest.mark.parametrize(
    "content",
    ["{", '{"version":2,"events":[],"records":[]}', '{"version":true,"events":[],"records":[]}'],
)
def test_bad_files_are_refused(tmp_path: Path, content: str) -> None:
    source = tmp_path / "in.json"
    source.write_text(content)
    assert main(["--db", str(tmp_path / "a.db"), "import-health", str(source)]) == 1


def test_dry_run_neither_creates_nor_migrates(tmp_path: Path) -> None:
    source = write(tmp_path / "in.json", [event(1)], [record(2)])
    missing = tmp_path / "none" / "a.db"
    assert main(["--db", str(missing), "import-health", source, "--dry-run"]) == 0
    assert not missing.parent.exists()

    old = tmp_path / "old.db"
    conn = connect(old)
    conn.execute("DROP TABLE day_events")
    conn.execute("DROP TABLE health_records")
    conn.execute("PRAGMA user_version = 16")
    conn.close()
    before = old.read_bytes()
    assert main(["--db", str(old), "import-health", source, "--dry-run"]) == 0
    assert old.read_bytes() == before
    check = sqlite3.connect(old)
    assert check.execute("PRAGMA user_version").fetchone()[0] == 16
    check.close()
