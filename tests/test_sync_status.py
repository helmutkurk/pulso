"""/api/sync/status stays fast on a two-year database and its coverage cache stays exact."""

import sqlite3
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pulso.api import create_app
from pulso.operations import collection_status
from pulso.store import connect
from tests.test_api import SCHEMAS, check

START = 1_672_531_200  # 2023-01-01T00:00:00Z
TWO_YEARS_S = 2 * 365 * 86400
STEP_S = 30  # 2.1 M invented rows; the old full scan over them already cost seconds


def _fill(conn: sqlite3.Connection, first: int, last: int, step: int) -> None:
    conn.execute("INSERT OR IGNORE INTO devices (id, label) VALUES (1, 'ble:00:00:00:00:00:01')")
    conn.execute(
        "WITH RECURSIVE s(u) AS (SELECT ? UNION ALL SELECT u + ? FROM s WHERE u + ? < ?)"
        " INSERT INTO hr_1hz (device_id, unix, hr) SELECT 1, u, 60 + u % 40 FROM s",
        (first, step, step, last),
    )
    conn.commit()


@pytest.fixture(scope="module")
def two_years(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("status") / "two_years.db"
    conn = connect(path)
    _fill(conn, START, START + TWO_YEARS_S, STEP_S)
    conn.close()
    return path


def test_sync_status_is_fast_and_never_scans_heart_rate(
    two_years: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(two_years.parent))
    monkeypatch.setenv("XDG_STATE_HOME", str(two_years.parent))
    client = TestClient(create_app(two_years), base_url="http://127.0.0.1")
    client.get("/api/sync/status")  # first request opens the pool and loads imports
    seen: list[str] = []
    conn = connect(two_years)
    conn.set_trace_callback(seen.append)
    started = time.perf_counter()
    status = collection_status(conn)
    elapsed = time.perf_counter() - started
    conn.close()
    assert not [sql for sql in seen if "hr_1hz" in sql]
    assert len(status["coverage_utc"]) == 30
    assert elapsed < 0.3
    started = time.perf_counter()
    response = client.get("/api/sync/status")
    assert response.status_code == 200
    assert time.perf_counter() - started < 0.3
    check(response.json(), SCHEMAS["SyncStatus"])


def test_coverage_cache_follows_inserts_ignored_duplicates_and_backfill(tmp_path: Path) -> None:
    path = tmp_path / "cache.db"
    conn = connect(path)
    _fill(conn, START, START + 3 * 86400, 1)  # three full UTC days at 1 Hz
    conn.execute("INSERT OR IGNORE INTO hr_1hz (device_id, unix, hr) VALUES (1, ?, 70)", (START,))
    conn.execute("INSERT INTO hr_1hz (device_id, unix, hr) VALUES (1, ?, 70)", (START + 3 * 86400,))
    conn.commit()
    rows = conn.execute("SELECT seconds FROM hr_coverage_daily ORDER BY day").fetchall()
    assert [r[0] for r in rows] == [86400, 86400, 86400, 1]
    # A database from before the cache: the migration rebuilds it from the records.
    conn.execute("DROP TRIGGER hr_coverage_insert")
    conn.execute("DROP TABLE hr_coverage_daily")
    conn.execute("DROP INDEX idx_raw_frames_recv")
    conn.execute("DROP TABLE alarms")  # created by the later migration 13
    conn.execute("DROP TABLE alarm_strap")
    # Remove migration 14 too before representing this as a version-11 database.
    conn.execute("ALTER TABLE journal_entries DROP COLUMN amount")
    conn.execute("ALTER TABLE journal_entries DROP COLUMN unit")
    conn.execute("ALTER TABLE journal_habits DROP COLUMN unit")
    conn.execute("DROP TABLE manual_naps")  # remove migration 16 before simulating v11
    conn.execute("DROP TABLE day_events")  # and migration 17
    conn.execute("DROP TABLE health_records")
    conn.execute("PRAGMA user_version = 11")
    conn.close()
    conn = connect(path)
    assert [r[0] for r in conn.execute("SELECT seconds FROM hr_coverage_daily ORDER BY day")] == [
        86400,
        86400,
        86400,
        1,
    ]
    coverage = collection_status(conn)["coverage_utc"]
    assert [c["hours"] for c in coverage] == pytest.approx([1 / 3600, 24, 24, 24])
    assert coverage[0]["day"] == "2023-01-04"
    conn.close()
