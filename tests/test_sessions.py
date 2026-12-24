"""Synthetic session strain and durable annotation workflows."""

import math
from pathlib import Path

import pytest

from pulso import pipeline
from pulso.analytics.load import session_strain
from pulso.store import connect
from tests import synth_db
from tests.test_api import SCHEMAS, check, make_client

DAY = "2024-03-05"


@pytest.mark.parametrize(("load", "expected"), [(0, 0), (20, 5.25), (300, 21), (600, 21)])
def test_transform(load: float, expected: float) -> None:
    result = session_strain(load)
    assert result.value == pytest.approx(expected)
    assert result.quality == "low" and result.evidence == "convention"
    assert ("saturated" in result.reasons) == (load >= 300)


@pytest.mark.parametrize("load", [None, -1, math.nan, math.inf])
def test_missing_load(load: float | None) -> None:
    assert session_strain(load).value is None


def test_confirm_edit_and_crud(tmp_path: Path) -> None:
    path = tmp_path / "sessions.db"
    conn = connect(path)
    synth_db.set_profile(conn)
    start = synth_db.at(DAY, "17:00")
    synth_db.add_seconds(conn, start, start + 1800, hr=150)
    conn.close()
    client = make_client(path)
    url = f"/api/days/{DAY}/sessions"
    initial = client.get(url).json()
    check(initial, SCHEMAS["ActivitySessions"])
    session = initial["items"][0]
    assert not session["confirmed"] and session["strain"]["value"] > 0
    assert sum(session["zones"]["minutes"].values()) == pytest.approx(30)
    body = dict(start_ts=start + 60, end_ts=start + 1200, sport="Cycling", confirmed=True)
    response = client.put(f"{url}/{session['id']}", json=body)
    assert response.status_code == 200
    updated = response.json()["items"][0]
    assert updated["sport"] == "Cycling" and updated["confirmed"]
    assert updated["strain"]["value"] < session["strain"]["value"]
    conn = connect(path)
    pipeline.recompute(conn)
    conn.close()
    assert client.get(url).json()["items"][0] == updated
    absorbed = client.post(url, json=body)  # a user session absorbs the labelled bout
    assert absorbed.status_code == 201
    (only,) = absorbed.json()["items"]
    assert only["origin"] == "user" and only["sport"] == "Cycling" and only["confirmed"]
    assert client.post(url, json=body).status_code == 422  # overlaps another user session
    assert client.delete(f"{url}/{only['id']}").status_code == 204
    assert client.get(url).json()["items"][0]["id"] == session["id"]  # the bout is back
    assert client.put(f"{url}/missing", json=body).status_code == 404
    for patch in ({"end_ts": start}, {"sport": " "}, {"sport": "x" * 81}, {"confirmed": "yes"}):
        assert client.put(f"{url}/{session['id']}", json={**body, **patch}).status_code == 422
    assert client.delete(f"{url}/{session['id']}").status_code == 204
    assert not client.get(url).json()["items"][0]["confirmed"]
    manual = {**body, "start_ts": start + 3600, "end_ts": start + 4800}
    created = client.post(url, json=manual)
    assert created.status_code == 201
    check(created.json(), SCHEMAS["ActivitySessions"])
    item = created.json()["items"][1]
    assert item["strain"]["value"] is None and item["strain"]["reasons"]
    assert item["zones"] is None
    assert client.delete(f"{url}/{item['id']}").status_code == 204
    assert client.delete(f"{url}/{item['id']}").status_code == 404


def test_missing_references_and_delete_all(tmp_path: Path) -> None:
    client = make_client(tmp_path / "empty.db")
    start = synth_db.at(DAY, "17:00")
    url = f"/api/days/{DAY}/sessions"
    item = client.post(
        url, json=dict(start_ts=start, end_ts=start + 600, sport=None, confirmed=True)
    ).json()["items"][0]
    check(item, SCHEMAS["ActivitySession"])
    assert item["strain"]["value"] is None
    assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
    assert client.get(url).json()["items"] == []


def test_constant_reserve_worked_example() -> None:
    load = 9.6 * math.exp(0.96)
    assert session_strain(load, ("hr_gap_over_60s_observed_only",)).value == pytest.approx(
        21 * math.log1p(load / 20) / math.log(16)
    )
    assert (
        "hr_gap_over_60s_observed_only"
        in session_strain(load, ("hr_gap_over_60s_observed_only",)).reasons
    )


def test_sex_or_car_overlap_asks_for_review_without_touching_labels(tmp_path: Path) -> None:
    path = tmp_path / "context.db"
    conn = connect(path)
    synth_db.set_profile(conn)
    start = synth_db.at(DAY, "17:00")
    synth_db.add_seconds(conn, start, start + 1800, hr=150)
    conn.close()
    client = make_client(path)
    url = f"/api/days/{DAY}/sessions"
    before = client.get(url).json()["items"][0]
    assert before["context_conflict"] is False

    def add(kind: str, first: int, last: int | None) -> dict[str, object]:
        body = dict(kind=kind, habit_id=None, start_ts=first, end_ts=last, note=None)
        response = client.post("/api/day-events", json=body)
        assert response.status_code == 201
        return dict(response.json())

    add("car", start + 60, None)  # unknown duration
    add("car", start - 600, before["start_ts"])  # only touches the start
    add("company", start, start + 600)
    assert client.get(url).json()["items"][0]["context_conflict"] is False
    add("sex", start + 60, start + 600)
    after = client.get(url).json()["items"][0]
    check(after, SCHEMAS["ActivitySession"])
    assert after["context_conflict"] is True and after["suggested_sport"] is None
    unchanged = ("id", "start_ts", "end_ts", "confirmed", "sport", "load", "strain", "zones")
    assert {k: after[k] for k in unchanged} == {k: before[k] for k in unchanged}
    body = dict(start_ts=after["start_ts"], end_ts=after["end_ts"], sport=None, confirmed=False)
    saved = client.put(f"{url}/{after['id']}", json=body).json()["items"][0]
    assert saved["context_conflict"] is False
