"""Day events: migration, day intersection, revisions and privacy (synthetic data only)."""

import logging
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from pulso.store import connect
from pulso.store.migrations import MIGRATIONS, SCHEMA_VERSION
from tests import synth_db
from tests.test_api import SCHEMAS, check, make_client

DAY = "2024-03-05"


def event(start: int, **changes: Any) -> dict[str, Any]:
    base = {"kind": "company", "habit_id": None, "start_ts": start, "end_ts": None, "note": None}
    return {**base, **changes}


def new_client(path: Path) -> TestClient:
    conn = connect(path)
    synth_db.set_profile(conn)
    conn.close()
    return make_client(path)


def ids(client: TestClient, day: str) -> list[str]:
    response = client.get(f"/api/journal/{day}/events")
    assert response.status_code == 200
    check(response.json(), SCHEMAS["DayEvents"])
    return [item["id"] for item in response.json()["items"]]


def test_upgrade_from_16_keeps_data_and_reopens(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    old = sqlite3.connect(path, isolation_level=None)
    for script in MIGRATIONS[:16]:
        old.executescript(script)
    old.execute("INSERT INTO manual_naps VALUES (?, 100, 200)", (DAY,))
    old.execute("INSERT INTO journal_habits(name) VALUES ('Example habit')")
    old.execute("PRAGMA user_version = 16")
    old.close()
    for _ in range(2):
        conn = connect(path)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION == 17
        assert tuple(conn.execute("SELECT * FROM manual_naps").fetchone()) == (DAY, 100, 200)
        assert conn.execute("SELECT name FROM journal_habits").fetchone()[0] == "Example habit"
        assert conn.execute("SELECT COUNT(*) FROM day_events").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM health_records").fetchone()[0] == 0
        conn.close()


def test_crud_revisions_and_restore(tmp_path: Path) -> None:
    client = new_client(tmp_path / "events.db")
    start = synth_db.at(DAY, "10:00")
    created = client.post("/api/day-events", json=event(start))
    assert created.status_code == 201
    assert created.headers["cache-control"] == "no-store"
    item = created.json()
    check(item, SCHEMAS["DayEvent"])
    assert item["revision"] == 1
    url = f"/api/day-events/{item['id']}"
    assert client.post("/api/day-events", json=item).status_code == 409

    changed = client.put(url, json={**item, "end_ts": start + 600, "note": "synthetic"})
    assert changed.status_code == 200 and changed.json()["revision"] == 2
    assert client.put(url, json=item).status_code == 409
    assert client.delete(f"{url}?revision=1").status_code == 409
    assert client.delete(url).status_code == 422
    assert client.delete(f"{url}?revision=2").status_code == 204
    assert client.delete(f"{url}?revision=2").status_code == 404
    assert client.put(url, json=changed.json()).status_code == 404

    restored = client.post("/api/day-events", json=changed.json())
    assert restored.status_code == 201 and restored.json() == changed.json()


def test_omitted_start_is_now_and_habits_leave_answers_alone(tmp_path: Path) -> None:
    client = new_client(tmp_path / "habit.db")
    journal = client.post(f"/api/journal/{DAY}/habits", json={"name": "Example habit"}).json()
    habit = next(h for h in journal["items"] if h["name"] == "Example habit")
    body = {"kind": "habit", "habit_id": habit["id"], "end_ts": None, "note": None}
    created = client.post("/api/day-events", json=body)
    assert created.status_code == 201
    assert created.json()["start_ts"] > synth_db.at(DAY, "00:00")
    after = client.get(f"/api/journal/{DAY}").json()["items"]
    assert all(h["answer"] is None and h["amount"] is None for h in after)
    missing = client.post("/api/day-events", json={**body, "habit_id": 999})
    assert missing.status_code == 422
    assert "habit_id" in missing.json()["error"]["details"]


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "nap"},
        {"kind": "habit"},
        {"habit_id": 1},
        {"end_ts": 0},
        {"start_ts": 4_000_000_000},
        {"end_ts": 4_000_000_000},
        {"start_ts": True},
        {"note": "x" * 2001},
        {"surprise": 1},
        {"id": "not-a-uuid"},
    ],
)
def test_invalid_events_are_refused(tmp_path: Path, changes: dict[str, Any]) -> None:
    client = new_client(tmp_path / "bad.db")
    body = event(synth_db.at(DAY, "10:00"), **changes)
    response = client.post("/api/day-events", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.headers["cache-control"] == "no-store"
    assert ids(client, DAY) == []


@pytest.mark.parametrize(
    ("day", "after", "hours"), [("2024-03-31", "2024-04-01", 23), ("2024-10-27", "2024-10-28", 25)]
)
def test_dst_days_and_contiguous_bounds(tmp_path: Path, day: str, after: str, hours: int) -> None:
    client = new_client(tmp_path / "dst.db")
    first, last = synth_db.at(day, "00:00"), synth_db.at(after, "00:00")
    assert last - first == hours * 3600

    def add(start: int, end: int | None) -> str:
        response = client.post("/api/day-events", json=event(start, end_ts=end))
        assert response.status_code == 201
        return str(response.json()["id"])

    add(first - 3600, first)  # ends exactly when the day starts
    add(last, None)  # belongs to the next day
    add(last, last + 60)
    crossing = add(first - 60, first + 60)
    opening = add(first, None)
    closing = add(last - 1, None)
    assert ids(client, day) == [crossing, opening, closing]


def test_foreign_writes_large_bodies_and_bad_json(tmp_path: Path) -> None:
    client = new_client(tmp_path / "guard.db")
    body = event(synth_db.at(DAY, "10:00"))
    foreign = client.post("/api/day-events", json=body, headers={"origin": "http://example.test"})
    assert foreign.status_code == 400 and foreign.headers["cache-control"] == "no-store"
    large = client.post("/api/day-events", json={**body, "note": "x" * 70_000})
    assert large.status_code == 400
    broken = client.post(
        "/api/day-events", content=b"{", headers={"content-type": "application/json"}
    )
    assert broken.status_code == 400 and broken.json()["error"]["code"] == "bad_request"
    assert client.get("/api/journal/2999-01-01/events").status_code == 422
    assert ids(client, DAY) == []


def test_errors_and_logs_never_quote_entries(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = new_client(tmp_path / "secret.db")
    secret = f"synthetic-secret-{uuid4().hex}"
    body = event(synth_db.at(DAY, "10:00"), note=secret)
    rejected = client.post("/api/day-events", json={**body, "kind": secret, secret: 1})
    assert rejected.status_code == 422 and secret not in rejected.text

    def explode(*_: object) -> None:
        raise RuntimeError(secret)

    monkeypatch.setattr("pulso.store.day_events.insert", explode)
    with caplog.at_level(logging.DEBUG):
        failed = client.post("/api/day-events", json=body)
    assert failed.status_code == 500 and failed.json()["error"]["code"] == "internal"
    assert secret not in failed.text and secret not in caplog.text
    assert "RuntimeError" in caplog.text
    assert ids(client, DAY) == []


def test_delete_all_data_removes_events_and_records(tmp_path: Path) -> None:
    path = tmp_path / "wipe.db"
    client = new_client(path)
    journal = client.post(f"/api/journal/{DAY}/habits", json={"name": "Example habit"}).json()
    habit = journal["items"][-1]["id"]
    body = event(synth_db.at(DAY, "10:00"), kind="habit", habit_id=habit)
    assert client.post("/api/day-events", json=body).status_code == 201
    conn = connect(path)
    conn.execute(
        "INSERT INTO health_records (id, kind, name, source, information_date, verification)"
        " VALUES ('x', 'condition', 'Example', 'Synthetic', '2024-01-01', 'unverified')"
    )
    conn.close()
    assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
    conn = connect(path)
    for table in ("day_events", "health_records", "journal_habits"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    conn.close()
