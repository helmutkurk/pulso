"""Synthetic journal CRUD, calendar pairing and statistical gates."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from pulso import pipeline
from pulso.api.journal import association, view
from pulso.api.queries import Context
from pulso.store import connect, journal
from tests.test_api import check, make_client


def test_worked_statistics() -> None:
    result = association([70.0] * 8, [50.0] * 8)
    assert result["difference"] == 20
    assert result["cliffs_delta"] == 1
    assert 0 < result["p_value"] < 0.001
    assert result["quality"] == "low"
    assert association([50.0] * 8, [70.0] * 8)["cliffs_delta"] == -1
    tied = association([60.0] * 8, [60.0] * 8)
    assert (tied["difference"], tied["cliffs_delta"], tied["p_value"]) == (0, 0, 1)


@pytest.mark.parametrize("yes,no", [(7, 8), (8, 7), (0, 0)])
def test_sample_gate(yes: int, no: int) -> None:
    result = association([70.0] * yes, [50.0] * no)
    for field in ("mean_yes", "mean_no", "difference", "p_value", "cliffs_delta"):
        assert result[field] is None
    assert result["quality"] == "insufficient"
    assert (result["n_yes"], result["n_no"]) == (yes, no)


def test_crud_validation_and_persistence(tmp_path: Path) -> None:
    path = tmp_path / "journal.db"
    root = "/api/journal/2024-03-05"
    with make_client(path) as client:
        assert client.get(root).json()["items"] == []
        added = client.post(root + "/habits", json={"name": " Evening walk "})
        assert added.status_code == 201
        check(added.json(), {"$ref": "Journal"})
        habit = added.json()["items"][0]
        assert habit["answer"] is None and habit["name"] == "Evening walk"
        url = root + f"/habits/{habit['id']}"
        for value in (True, False, None):
            saved = client.put(url, json={"answer": value})
            assert saved.status_code == 200
            assert saved.json()["items"][0]["answer"] is value
        for value in ("yes", 1, [], {}):
            assert client.put(url, json={"answer": value}).status_code == 422
        for name in ("evening WALK", " ", "a" * 81, "bad\x7fname"):
            assert client.post(root + "/habits", json={"name": name}).status_code == 422
        assert client.put(root + "/habits/999", json={"answer": True}).status_code == 404
        for day in ("2099-01-01", "2024-02-30", "nonsense", "20240305"):
            assert client.get("/api/journal/" + day).status_code == 422
        client.put(url, json={"answer": True})
    with make_client(path) as client:
        assert client.get(root).json()["items"][0]["answer"] is True
        assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
        assert client.get(root).json()["items"] == []


def test_calendar_pairing_exclusion_and_window(tmp_path: Path) -> None:
    conn = connect(tmp_path / "pairs.db")
    journal.add(conn, "Walk")
    selected = date(2024, 4, 30)
    # Only the following calendar date counts, and only eligible readiness values.
    for offset, value, quality, has_data in [
        (-1, 70, "ok", True),
        (-2, 50, "low", True),
        (-3, 80, "insufficient", True),
        (-4, 90, "unsupported", True),
        (-5, None, "ok", True),
        (-6, 101, "ok", True),
        (-7, 60, "ok", False),
        (-90, 70, "ok", True),
        (-91, 70, "ok", True),
    ]:
        outcome_day = selected + timedelta(days=offset)
        payload = {
            "has_data": has_data,
            "metrics": {"readiness_score": {"value": value, "quality": quality}},
        }
        conn.execute(
            "INSERT INTO daily_metrics(date, family, metrics, computed_at, quality)"
            " VALUES (?, 'day', ?, 0, '{}')",
            (outcome_day.isoformat(), json.dumps(payload)),
        )
        journal.answer(conn, (outcome_day - timedelta(days=1)).isoformat(), 1, offset != -2)
    # An answer on a missing outcome day must not shift to the next available day.
    journal.answer(conn, (selected - timedelta(days=9)).isoformat(), 1, False)
    # No answer on D means unknown, even if D+1 has readiness.
    journal.answer(conn, (selected - timedelta(days=2)).isoformat(), 1, None)
    result = view(Context(conn, pipeline.Capabilities()), selected)
    a = result["items"][0]["association"]
    assert (a["n_yes"], a["n_no"]) == (0, 1)
    assert result["items"][0]["answer"] is None
    conn.close()


def test_stored_association_reaches_gate_with_calendar_pairs(tmp_path: Path) -> None:
    path = tmp_path / "ready.db"
    conn = connect(path)
    journal.add(conn, "Outdoor time")
    selected = date(2024, 4, 30)
    for i in range(16):
        entry = selected - timedelta(days=i + 1)
        yes = i < 8
        journal.answer(conn, entry.isoformat(), 1, yes)
        payload = {
            "has_data": True,
            "metrics": {
                "readiness_score": {"value": 70 if yes else 50, "quality": "low"},
            },
        }
        conn.execute(
            "INSERT INTO daily_metrics(date, family, metrics, computed_at, quality)"
            " VALUES (?, 'day', ?, 0, '{}')",
            ((entry + timedelta(days=1)).isoformat(), json.dumps(payload)),
        )
    conn.close()
    with make_client(path) as client:
        response = client.get(f"/api/journal/{selected}")
        assert response.status_code == 200
        check(response.json(), {"$ref": "Journal"})
        result = response.json()["items"][0]["association"]
        assert result["difference"] == 20
        assert (result["n_yes"], result["n_no"]) == (8, 8)
        assert result["quality"] == "low"
        assert "Association, not cause" in response.json()["limitation"]


def test_quantity_migration_preserves_legacy_answers(tmp_path: Path) -> None:
    import sqlite3

    from pulso.store.db import _statements, migrate
    from pulso.store.migrations import MIGRATIONS, SCHEMA_VERSION

    conn = sqlite3.connect(tmp_path / "legacy.db", isolation_level=None)
    for script in MIGRATIONS[:13]:
        for statement in _statements(script):
            conn.execute(statement)
    conn.execute("PRAGMA user_version=13")
    conn.execute("INSERT INTO journal_habits(id, name) VALUES (1, 'Alcohol')")
    conn.executemany(
        "INSERT INTO journal_entries(date, habit_id, answer) VALUES (?, 1, ?)",
        [("2024-03-01", 1), ("2024-03-02", 0)],
    )
    assert migrate(conn) == SCHEMA_VERSION
    assert conn.execute(
        "SELECT date, answer, amount, unit FROM journal_entries ORDER BY date"
    ).fetchall() == [("2024-03-01", 1, None, None), ("2024-03-02", 0, None, None)]
    assert journal.habits(conn, "2024-03-03")[0]["answer"] is None
    assert migrate(conn) == SCHEMA_VERSION
    conn.close()


def test_quantities_validation_units_and_persistence(tmp_path: Path) -> None:
    path = tmp_path / "quantities.db"
    root = "/api/journal/2024-03-05"
    with make_client(path) as client:
        client.post(root + "/habits", json={"name": "aLcOhOl"})
        client.post(root + "/habits", json={"name": "Walk"})
        url = root + "/habits/1"
        saved = client.put(url, json={"answer": True, "amount": 4.25, "unit": "glasses"})
        assert saved.status_code == 200
        check(saved.json(), {"$ref": "Journal"})
        assert saved.json()["items"][0]["unit"] == journal.ALCOHOL_UNIT
        assert saved.json()["items"][0]["amount"] == 4.25
        for amount in (-1, "2", True, "NaN", "Infinity"):
            assert client.put(url, json={"answer": True, "amount": amount}).status_code == 422
        for value in (False, None):
            assert client.put(url, json={"answer": value, "amount": 2}).status_code == 422
        generic = root + "/habits/2"
        assert client.put(generic, json={"answer": True, "amount": 2}).status_code == 422
        for unit in ("", " ", "x" * 81, "bad\x7f"):
            assert (
                client.put(generic, json={"answer": True, "amount": 2, "unit": unit}).status_code
                == 422
            )
        assert (
            client.put(generic, json={"answer": True, "amount": 0, "unit": "minutes"}).status_code
            == 200
        )
        client.put(
            "/api/journal/2024-03-04/habits/2",
            json={
                "answer": True,
                "amount": 1,
                "unit": "hours",
            },
        )
        assert client.get(root).json()["items"][1]["unit"] == "minutes"
    with make_client(path) as client:
        assert client.get(root).json()["items"][0]["amount"] == 4.25
        assert client.get(root).json()["items"][1]["amount"] == 0
        for value in (False, None, True):
            response = client.put(url, json={"answer": value, "amount": None})
            assert response.json()["items"][0]["amount"] is None
            assert response.json()["items"][0]["answer"] is value
