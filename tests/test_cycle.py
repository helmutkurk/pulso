"""Cycle entries are explicit; sensor overlays preserve source values and missing days."""

import json
from pathlib import Path

import pytest

from pulso.store import connect
from tests.test_api import check, make_client

ROOT = "/api/cycle/2024-01-10"


def test_crud_persists_without_profile_or_sensor_data(tmp_path: Path) -> None:
    path = tmp_path / "cycle.db"
    with make_client(path) as client:
        empty = client.get(ROOT).json()
        check(empty, {"$ref": "CycleLog"})
        assert empty["points"][-1]["cycle_day"] is None
        assert empty["points"][-1]["resting_hr"]["value"] is None
        assert "No stored metric" in empty["points"][-1]["resting_hr"]["reason"]
        assert client.put(ROOT, json={"cycle_day": 3}).status_code == 200
    with make_client(path) as client:
        assert client.get(ROOT).json()["points"][-1]["cycle_day"] == 3
        changed = client.put(ROOT, json={"cycle_day": 5}).json()
        check(changed, {"$ref": "CycleLog"})
        assert changed["points"][-1]["cycle_day"] == 5
        assert client.get("/api/cycle/2024-01-11").json()["points"][-1]["cycle_day"] is None
        assert client.delete(ROOT).status_code == 204
        assert client.get(ROOT).json()["points"][-1]["cycle_day"] is None
        assert client.delete(ROOT).status_code == 404


@pytest.mark.parametrize(
    "body",
    [{"cycle_day": x} for x in (0, 367, True, 1.5, "3", None)]
    + [{}, {"cycle_day": 3, "phase": "x"}],
)
def test_invalid_day_value(tmp_path: Path, body: object) -> None:
    with make_client(tmp_path / "cycle.db") as client:
        assert client.put(ROOT, json=body).status_code == 422
        assert client.get(ROOT).json()["points"][-1]["cycle_day"] is None


@pytest.mark.parametrize("day", ["20240110", "2014-01-01", "2099-01-01", "2024-02-30"])
def test_invalid_dates(tmp_path: Path, day: str) -> None:
    with make_client(tmp_path / "cycle.db") as client:
        for method in ("get", "put", "delete"):
            kwargs = {"json": {"cycle_day": 3}} if method == "put" else {}
            assert getattr(client, method)(f"/api/cycle/{day}", **kwargs).status_code == 422


def test_worked_overlay_and_global_delete(tmp_path: Path) -> None:
    path = tmp_path / "cycle.db"
    conn = connect(path)
    fixture = Path(__file__).parent.parent / "web/src/api/fixtures/day_2024-01-29.json"
    summary = json.loads(fixture.read_text())
    summary["date"] = "2024-01-10"
    for name, value in (("resting_hr_sleep", 55), ("skin_temperature_index", 33)):
        summary["metrics"][name].update(
            value=value, quality="low", reasons=[{"code": "estimate", "text": "Source estimate."}]
        )
    conn.execute(
        "INSERT INTO daily_metrics(date, family, metrics, quality, computed_at) "
        "VALUES (?, 'day', ?, '{}', 0)",
        ("2024-01-10", json.dumps(summary)),
    )
    conn.close()
    with make_client(path) as client:
        result = client.put(ROOT, json={"cycle_day": 3}).json()
        point = result["points"][-1]
        check(result, {"$ref": "CycleLog"})
        assert (point["cycle_day"], point["resting_hr"]["value"], point["skin_index"]["value"]) == (
            3,
            55,
            33,
        )
        assert point["skin_index"]["quality"] == "low"
        assert point["skin_index"]["reason"] == "Source estimate."
        assert client.delete(ROOT).status_code == 204
        assert client.get(ROOT).json()["points"][-1]["skin_index"] == point["skin_index"]
        client.put(ROOT, json={"cycle_day": 366})
        assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
        assert client.get(ROOT).json()["points"][-1]["cycle_day"] is None
