"""Synthetic personal reference: calendar gates, quality and previous-evening pairing."""

import json
import sqlite3
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

from pulso import pipeline
from pulso.api.calibration import KEYS, view
from pulso.api.night_context import varying_yes_habits
from pulso.store import connect, journal
from tests.test_api import check, make_client

DAY = date(2024, 4, 2)


def seed(conn: sqlite3.Connection, offsets: Iterable[int] = range(1, 16)) -> None:
    for offset in offsets:
        payload = {
            "has_data": True,
            "complete": True,
            "metrics": {key: {"value": float(offset), "quality": "low"} for key in KEYS},
        }
        conn.execute(
            "INSERT INTO daily_metrics(date, family, metrics, computed_at, quality)"
            " VALUES (?, 'day', ?, 0, '{}')",
            ((DAY - timedelta(days=offset)).isoformat(), json.dumps(payload)),
        )


def test_reference_exclusions_and_gates(tmp_path: Path) -> None:
    conn = connect(tmp_path / "calibration.db")
    seed(conn, range(0, 30))
    journal.add(conn, "Alcohol")
    journal.add(conn, "Daily")
    for offset in range(1, 29):
        evening = (DAY - timedelta(days=offset + 1)).isoformat()
        journal.answer(conn, evening, 1, offset <= 7)
        journal.answer(conn, evening, 2, True)
    data = view(conn, DAY)
    assert data["excluded_habits"] == ["Alcohol"]
    assert data["excluded_nights"] == 7
    assert data["unknown_journal_nights"] == 0
    row = data["items"][0]
    assert row["total_valid"] == 29  # current excluded; old stored night still counted
    assert row["n"] == 21
    assert (row["median"], row["q1"], row["q3"]) == (18, 13, 23)
    assert row["status"] == "usable"
    assert row["baseline_status"] == "learning"  # 0/5 recent despite enough total
    assert row["recent_n"] == 0
    conn.close()


def test_seven_night_boundary_and_quality(tmp_path: Path) -> None:
    conn = connect(tmp_path / "quality.db")
    seed(conn, range(1, 8))
    data = view(conn, DAY)
    assert data["items"][0]["status"] == "usable"
    assert data["unknown_journal_nights"] == 7
    conn.execute(
        "UPDATE daily_metrics SET metrics=json_set(metrics,"
        " '$.metrics.resting_hr_sleep.quality', 'insufficient', '$.complete', json('false'))"
        " WHERE date=?",
        ((DAY - timedelta(days=1)).isoformat(),),
    )
    rows = {m["id"]: m for m in view(conn, DAY)["items"]}
    assert rows["resting_hr_sleep"]["n"] == 6
    assert rows["resting_hr_sleep"]["median"] is None
    assert rows["resting_hr_sleep"]["status"] == "learning"
    assert rows["rmssd"]["n"] == 7
    assert rows["resting_hr_daytime"]["n"] == 6
    conn.close()


def test_api_and_night_use_same_reference(tmp_path: Path) -> None:
    path = tmp_path / "api.db"
    conn = connect(path)
    night = pipeline.compute_day(conn, DAY).night
    conn.execute(
        "INSERT INTO daily_metrics(date, family, metrics, computed_at, quality)"
        " VALUES (?, 'night', ?, 0, '{}')",
        (DAY.isoformat(), json.dumps(night)),
    )
    seed(conn)
    conn.close()
    with make_client(path) as client:
        response = client.get(f"/api/calibration/{DAY}")
        assert response.status_code == 200
        data = response.json()
        check(data, {"$ref": "PersonalCalibration"})
        assert all(m["baseline_status"] == "usable" for m in data["items"])
        context = client.get(f"/api/days/{DAY}/sleep").json()["context"]
        assert context["usual"] == data
        assert client.get("/api/calibration/not-a-date").status_code == 404
        empty = client.get("/api/calibration/2024-01-01").json()
        assert all(m["n"] == 0 and m["median"] is None for m in empty["items"])


def test_daily_yes_and_selected_evening_contrast() -> None:
    no_alcohol = [set(), {"Alcohol"}]
    assert varying_yes_habits([{"Daily", "Alcohol"}, {"Daily"}], no_alcohol) == {"Alcohol"}
    assert varying_yes_habits([set(), set()], no_alcohol, {"Alcohol"}) == {"Alcohol"}
    assert varying_yes_habits([], [], {"Alcohol"}) == set()
    # An unanswered evening is unknown, never a No: a daily habit stays non-varying.
    assert varying_yes_habits([{"Daily"}, set()], [set(), set()]) == set()


def test_missing_journal_evening_does_not_exclude_daily_habit(tmp_path: Path) -> None:
    conn = connect(tmp_path / "gaps.db")
    seed(conn, range(1, 15))
    journal.add(conn, "Daily")
    for offset in range(1, 15):
        if offset % 5:
            journal.answer(conn, (DAY - timedelta(days=offset + 1)).isoformat(), 1, True)
    data = view(conn, DAY)
    assert data["excluded_habits"] == []
    assert data["excluded_nights"] == 0
    assert data["unknown_journal_nights"] == 2
    assert data["items"][0]["n"] == 14
    conn.close()
