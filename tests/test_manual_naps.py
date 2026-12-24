"""Self-report remains durable and distinct from sleep inferred from wrist signals."""

from pathlib import Path

from tests import synth_db
from tests.test_api import make_client


def test_manual_naps_round_trip_validation_and_removal(tmp_path: Path) -> None:
    path = tmp_path / "naps.db"
    client = make_client(path)
    url = "/api/days/2024-03-05/manual-naps"
    start = synth_db.at("2024-03-05", "12:20")
    nap = dict(start_ts=start, end_ts=start + 195 * 60)
    assert client.get(url).json()["items"] == []
    response = client.put(url, json=[nap])
    assert response.status_code == 200
    assert response.json()["items"] == [{**nap, "origin": "user"}]
    assert make_client(path).get(url).json() == response.json()
    for invalid in (
        [nap, nap],
        [{**nap, "end_ts": start}],
        [{**nap, "start_ts": start - 86400}],
        [{**nap, "end_ts": True}],
    ):
        assert client.put(url, json=invalid).status_code == 422
        assert client.get(url).json() == response.json()
    assert client.get("/api/journal/2024-03-05/events").json()["items"] == []
    assert client.put(url, json=[]).json()["items"] == []
