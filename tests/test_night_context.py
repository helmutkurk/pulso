"""Night context uses synthetic stored metrics and explicit previous-evening answers."""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from pulso import pipeline
from pulso.api.night_context import METRICS
from pulso.store import connect, journal
from tests.test_api import check, make_client


def test_context_pairing_comparison_and_sample_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "pulso.api.queries.time.time", lambda: datetime(2024, 3, 6, 12, tzinfo=UTC).timestamp()
    )
    path = tmp_path / "context.db"
    day = date(2024, 3, 5)
    conn = connect(path)
    journal.add(conn, "Alcohol")
    journal.add(conn, "Walk")
    journal.add(conn, "Unknown")
    journal.add(conn, "Daily")
    journal.answer(conn, "2024-03-04", 1, True, 4.5, journal.ALCOHOL_UNIT)
    journal.answer(conn, "2024-03-04", 2, False)
    journal.answer(conn, "2024-03-05", 1, False)
    # Alcohol also on the evening before 2024-03-04: that night is not a comparison.
    journal.answer(conn, "2024-03-03", 1, True)
    # A habit answered yes before every night gives no contrast and excludes nothing.
    for evening in ("2024-02-05", "2024-03-02", "2024-03-03", "2024-03-04", "2024-03-05"):
        journal.answer(conn, evening, 4, True)
    template = pipeline.compute_day(conn, day).summary
    # Last 30 dates through today (D+1): include another night after D and the boundary.
    for offset, value in [(0, 100), (-1, 10), (-28, 20), (-2, 40), (1, 60), (-29, 999), (2, 999)]:
        metrics = {key: {"value": value, "quality": "low"} for key in METRICS}
        # Respiratory rate has only two eligible other nights.
        if offset == 1:
            metrics["respiratory_rate_sleep"]["quality"] = "insufficient"
        payload = json.loads(json.dumps(template))
        payload["has_data"] = True
        payload["metrics"].update(metrics)
        conn.execute(
            "INSERT INTO daily_metrics(date, family, metrics, computed_at, quality)"
            " VALUES (?, 'day', ?, 0, '{}')",
            ((day + timedelta(days=offset)).isoformat(), json.dumps(payload)),
        )
    conn.close()
    with make_client(path) as client:
        response = client.get(f"/api/days/{day}/sleep")
        assert response.status_code == 200
        check(response.json(), {"$ref": "SleepNight"})
        context = response.json()["context"]
        assert context["journal_date"] == "2024-03-04"
        assert context["habits"] == [
            {"name": "Alcohol", "answer": True, "amount": 4.5, "unit": journal.ALCOHOL_UNIT},
            {"name": "Walk", "answer": False, "amount": None, "unit": None},
            {"name": "Daily", "answer": True, "amount": None, "unit": None},
        ]
        assert context["excluded_habits"] == ["Alcohol"]
        assert context["comparison"]["rmssd"] == {
            "value": 100,
            "median": 40,
            "difference": 60,
            "n": 3,
            "quality": "low",
            "reason": None,
        }
        missing = context["comparison"]["respiratory_rate_sleep"]
        assert missing == {
            "value": None,
            "median": None,
            "difference": None,
            "n": 2,
            "quality": "insufficient",
            "reason": "fewer than 3 comparable nights",
        }
        empty = client.get("/api/days/2024-02-01/sleep").json()["context"]
        assert empty["habits"] == []
        assert empty["comparison"]["rmssd"]["n"] == 5
        assert empty["comparison"]["rmssd"]["value"] is None
        assert empty["comparison"]["rmssd"]["reason"] == "this night's stored value unavailable"
