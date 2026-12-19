"""Sleep planning convention: synthetic inputs only."""

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from pulso.analytics.sleep_plan import plan_sleep
from pulso.api import create_app
from tests.test_api import SCHEMAS, check

DAY = date(2024, 1, 29)


def wakes(day: date = DAY, hour: int = 7, minute: int = 0) -> list[int]:
    return [
        int(
            datetime.combine(day - timedelta(days=i), datetime.min.time())
            .replace(hour=hour, minute=minute, tzinfo=ZoneInfo("Europe/Berlin"))
            .timestamp()
        )
        for i in range(5)
    ]


def test_worked_example() -> None:
    result = plan_sleep(DAY, "Europe/Berlin", wakes(), [10, 15, 20, 25, 30], 540, 70)
    assert result.quality == "low"
    assert result.bedtime_ts is not None
    assert (
        datetime.fromtimestamp(result.bedtime_ts, ZoneInfo(result.timezone)).isoformat()
        == "2024-01-29T21:40:00+01:00"
    )
    assert result.latency_min == 20
    assert result.consistency == 70


@pytest.mark.parametrize(
    ("count", "latency", "need", "reason"),
    [
        (4, [20] * 5, 540, "five completed"),
        (5, [], 540, "bedtime reference"),
        (5, [float("nan")] * 5, 540, "bedtime reference"),
        (5, [20] * 5, None, "Adjusted sleep target"),
    ],
)
def test_missing(count: int, latency: list[float], need: float | None, reason: str) -> None:
    result = plan_sleep(DAY, "Europe/Berlin", wakes()[:count], latency, need)
    assert result.bedtime_ts is None
    assert result.quality == "insufficient"
    assert reason in result.reason


def test_midnight_wrap() -> None:
    timestamps = [
        int(datetime(2024, 1, 20 + i, h, m, tzinfo=ZoneInfo("UTC")).timestamp())
        for i, (h, m) in enumerate([(23, 50), (0, 0), (0, 10), (0, 20), (0, 30)])
    ]
    result = plan_sleep(DAY, "UTC", timestamps, [0] * 5, 480)
    assert result.habitual_wake_min == 10
    assert result.bedtime_ts is not None


@pytest.mark.parametrize("day", [date(2024, 3, 30), date(2024, 10, 26)])
def test_dst_wake_requires_unambiguous_clock(day: date) -> None:
    result = plan_sleep(day, "Europe/Berlin", wakes(day, 2, 30), [20] * 5, 480)
    assert result.bedtime_ts is None
    assert "timezone transition" in result.reason


def test_mixed_schedule() -> None:
    result = plan_sleep(DAY, "UTC", [*wakes(), wakes()[0] + 8 * 3600], [20] * 5, 480)
    assert result.bedtime_ts is None
    assert "mixed schedule" in result.reason


def test_empty_api(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "empty.db"), base_url="http://127.0.0.1") as client:
        response = client.get("/api/days/2024-01-29/sleep-plan")
        assert response.status_code == 200
        check(response.json(), SCHEMAS["SleepPlan"])
        assert response.json()["bedtime_ts"] is None


def test_stored_inputs_reach_api(tmp_path: Path) -> None:
    import json

    from pulso.analytics.catalog import DAILY_IDS
    from pulso.store import connect

    path = tmp_path / "plan.db"
    conn = connect(path)
    # A synthetic cached summary with known bedtime-referenced latencies.
    fixture = Path("web/src/api/fixtures/day_2024-01-29.json")
    for i, wake in enumerate(wakes()):
        entry = json.loads(fixture.read_text())
        day = (DAY - timedelta(days=i)).isoformat()
        # Parallel units may extend the daily catalogue; keep this cached summary current.
        for metric_id in DAILY_IDS:
            entry["metrics"].setdefault(
                metric_id,
                {
                    **entry["metrics"]["total_sleep_time"],
                    "metric_id": metric_id,
                    "value": None,
                    "quality": "insufficient",
                },
            )
        entry["date"] = day
        entry["sleep"] = {
            "sleep_date": day,
            "onset_ts": wake - 8 * 3600,
            "final_awakening_ts": wake,
        }
        for key, value in [
            ("total_sleep_time", 480),
            ("sleep_onset_latency", 20),
            ("sleep_need", 540),
            ("sleep_regularity_index", 70),
        ]:
            entry["metrics"][key].update(value=value, quality="low")
        conn.execute(
            "INSERT INTO daily_metrics(date,family,metrics,quality,computed_at) "
            "VALUES (?, 'day', ?, '{}', 0)",
            (day, json.dumps(entry)),
        )
    conn.execute("UPDATE profile SET timezone='Europe/Berlin'")
    conn.close()
    with TestClient(create_app(path), base_url="http://127.0.0.1") as client:
        result = client.get("/api/days/2024-01-29/sleep-plan")
        assert result.status_code == 200
        check(result.json(), SCHEMAS["SleepPlan"])
        assert result.json()["bedtime_ts"] == int(
            datetime(2024, 1, 29, 21, 40, tzinfo=ZoneInfo("Europe/Berlin")).timestamp()
        )
        assert result.json()["wake_nights"] == 5
