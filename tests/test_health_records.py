"""Health record: kinds, unknown values, paging and agenda (synthetic data only)."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from pulso.health_models import RecordFields
from tests.test_api import SCHEMAS, check, make_client

URL = "/api/health-records"


def record(kind: str = "condition", **changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = dict.fromkeys(RecordFields.model_fields)
    base.update(
        kind=kind,
        name=f"Example {kind}",
        source="Synthetic card",
        information_date="2024-01-02",
        verification="unverified",
    )
    if kind == "vaccine":
        base["vaccine_status"] = "pending"
    return {**base, **changes}


def add(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(URL, json=body)
    assert response.status_code == 201, response.text
    assert response.headers["cache-control"] == "no-store"
    check(response.json(), SCHEMAS["HealthRecord"])
    return dict(response.json())


def test_unknown_values_old_dates_and_revisions(tmp_path: Path) -> None:
    client = make_client(tmp_path / "records.db")
    item = add(client, record(event_date="1975-06-01"))
    assert item["end_date"] is None and item["cost_minor"] is None and item["resolved"] is None
    url = f"{URL}/{item['id']}"
    changed = client.put(url, json={**item, "note": "synthetic"})
    assert changed.status_code == 200 and changed.json()["revision"] == 2
    assert client.put(url, json=item).status_code == 409
    assert client.post(URL, json=item).status_code == 409
    assert client.delete(f"{url}?revision=1").status_code == 409
    assert client.delete(f"{url}?revision=2").status_code == 204
    assert client.put(url, json=changed.json()).status_code == 404
    assert add(client, changed.json()) == changed.json()


def test_every_kind_with_its_own_fields(tmp_path: Path) -> None:
    client = make_client(tmp_path / "kinds.db")
    add(client, record("vaccine", next_dose_date="2030-01-01"))
    add(client, record("test", result="synthetic", cost_minor=1200, currency="EUR"))
    add(client, record("medication", dosage="one"))
    add(client, record("allergy", reaction="synthetic"))
    add(client, record("visit", visit_ts=4_000_000_000, place="Example place"))
    assert add(client, record("question", resolved=False))["resolved"] is False
    add(client, record("exposure"))
    listing = client.get(URL).json()
    check(listing, SCHEMAS["HealthRecordList"])
    assert listing["total"] == 7
    assert client.get(URL, params={"kind": "condition"}).json() == {"items": [], "total": 0}
    page = client.get(URL, params={"limit": 2, "offset": 6}).json()
    assert page["total"] == 7 and len(page["items"]) == 1
    for bad in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"kind": "other"}):
        assert client.get(URL, params=bad).status_code == 422


@pytest.mark.parametrize(
    ("body", "field"),
    [
        (record(name=""), "name"),
        (record(source="   "), "source"),
        (record(name="x" * 201), "name"),
        (record(information_date="2999-01-01"), "information_date"),
        (record(information_date="2023-02-29"), "information_date"),
        (record(event_date="2024-02-02", end_date="2024-02-01"), "end_date"),
        (record(vaccine_status="given"), "vaccine_status"),
        (record("vaccine", vaccine_status=None), "vaccine_status"),
        (record(cost_minor=5), "currency"),
        (record(refund_minor=-1, currency="EUR"), "refund_minor"),
        (record(currency="eur"), "currency"),
        (record(result="synthetic"), "result"),
        (record(resolved=True), "resolved"),
        (record(visit_ts=1), "visit_ts"),
        (record(note="x" * 4001), "note"),
        ({k: v for k, v in record().items() if k != "note"}, "note"),
    ],
)
def test_invalid_records_name_the_field(tmp_path: Path, body: dict[str, Any], field: str) -> None:
    client = make_client(tmp_path / "bad.db")
    response = client.post(URL, json=body)
    assert response.status_code == 422
    assert field in response.json()["error"]["details"]
    assert client.get(URL).json()["total"] == 0


def test_agenda_counts_pending_and_lists_next_three_visits(tmp_path: Path) -> None:
    client = make_client(tmp_path / "agenda.db")
    add(client, record("vaccine"))
    add(client, record("vaccine", vaccine_status="unknown"))
    add(client, record("visit", visit_ts=1))
    for offset in (4, 2, 3, 1):
        add(client, record("visit", visit_ts=4_000_000_000 + offset))
    agenda = client.get(f"{URL}/agenda").json()
    check(agenda, SCHEMAS["HealthAgenda"])
    assert agenda["pending_vaccines"] == 1
    assert [v["visit_ts"] - 4_000_000_000 for v in agenda["next_visits"]] == [1, 2, 3]
