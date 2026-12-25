"""API contract: every response matches web/src/api/schemas.json (synthetic data only)."""

import json
import shutil
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from pulso import pipeline
from pulso.analytics.catalog import CATALOGUE, DAILY_IDS
from pulso.api import create_app, jobs
from pulso.ble.engine import Outcome, SyncResult
from pulso.operations import collection_lock
from pulso.store import connect, get_or_create_device
from tests import synth, synth_db

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "web" / "src" / "api"
SCHEMAS: dict[str, Any] = json.loads((API / "schemas.json").read_text())
SCHEMAS = SCHEMAS.get("schemas", SCHEMAS)
DAY = "2024-03-05"


def check(value: Any, schema: dict[str, Any], where: str = "$") -> None:
    if value is None:
        assert schema.get("nullable"), f"{where}: unexpected null"
        return
    if "$ref" in schema:
        check(value, SCHEMAS[schema["$ref"].split("/")[-1]], where)
        return
    kind = schema["type"]
    if kind == "object":
        assert isinstance(value, dict), f"{where}: not an object"
        if "properties" in schema:
            assert set(value) == set(schema["properties"]), f"{where}: keys {set(value)}"
            for key, sub in schema["properties"].items():
                check(value[key], sub, f"{where}.{key}")
        else:
            if "keys" in schema:
                assert set(value) == set(SCHEMAS[schema["keys"]]["enum"]), f"{where}: keys"
            for key, item in value.items():
                check(item, schema["additionalProperties"], f"{where}.{key}")
    elif kind == "array":
        assert isinstance(value, list), f"{where}: not an array"
        for index, item in enumerate(value):
            check(item, schema["items"], f"{where}[{index}]")
    else:
        types = {"integer": int, "number": (int, float), "string": str, "boolean": bool}[kind]
        assert isinstance(value, types), f"{where}: {value!r} is not {kind}"
        assert kind == "boolean" or not isinstance(value, bool), f"{where}: bool"
        if "enum" in schema:
            assert value in schema["enum"], f"{where}: {value!r} not allowed"


class FakeEngine:
    def __init__(self, address: str, conn: sqlite3.Connection, device_id: int, ack: bool) -> None:
        self.result = SyncResult()
        self.ack = ack

    async def run(self) -> SyncResult:
        self.result.outcome = Outcome.COMPLETE if self.ack else Outcome.NO_ACK_BOUNDARY
        self.result.frames_received = 3
        return self.result


@pytest.fixture(scope="module")
def computed(tmp_path_factory: pytest.TempPathFactory, synthetic_history: Path) -> Path:
    path = tmp_path_factory.mktemp("api") / "api.db"
    shutil.copyfile(synthetic_history, path)
    conn = connect(path)
    pipeline.recompute(conn, capabilities=pipeline.Capabilities(True, True))
    conn.close()
    return path


def make_client(db: Path, **kwargs: Any) -> TestClient:
    kwargs.setdefault("capabilities", pipeline.Capabilities(True, True))
    return TestClient(
        create_app(db, engine_factory=FakeEngine, **kwargs), base_url="http://127.0.0.1"
    )


@pytest.fixture(scope="module")
def client(computed: Path) -> TestClient:
    """Shared read-only client; tests that write build their own small database."""
    return make_client(computed)


def small_db(tmp_path: Path) -> Path:
    """Two still minutes of one morning, computed."""
    path = tmp_path / "small.db"
    conn = connect(path)
    synth_db.set_profile(conn)
    start = synth_db.at(DAY, "09:00")
    synth_db.add_seconds(conn, start, start + 120, moving=False)
    pipeline.recompute(conn)
    conn.close()
    return path


@pytest.mark.parametrize(
    ("url", "schema"),
    [
        ("/api/health", "Health"),
        ("/api/profile", "Profile"),
        ("/api/devices", "DeviceList"),
        ("/api/sync/status", "SyncStatus"),
        ("/api/data", "DataInfo"),
        ("/api/days?from=2024-03-03&to=2024-03-07", "DayList"),
        (f"/api/days/{DAY}", "DaySummary"),
        ("/api/days/2024-02-01", "DaySummary"),
        (f"/api/days/{DAY}/hr?step=60", "HrSeries"),
        (f"/api/days/{DAY}/rr", "RrSeries"),
        (f"/api/days/{DAY}/activity", "ActivitySeries"),
        (f"/api/days/{DAY}/stress", "StressStrip"),
        (f"/api/days/{DAY}/sleep", "SleepNight"),
        ("/api/days/2024-02-01/sleep", "SleepNight"),
        ("/api/metrics", "MetricCatalogue"),
        ("/api/metrics/readiness_score", "MetricInfo"),
        ("/api/trends/rmssd?to=2024-03-06&days=7", "Trend"),
        ("/api/trends/resting_hr_sleep?from=2024-03-01&to=2024-03-06", "Trend"),
        ("/api/quality?from=2024-03-04&to=2024-03-06", "QualityReport"),
    ],
)
def test_responses_match_the_contract(client: TestClient, url: str, schema: str) -> None:
    response = client.get(url)
    assert response.status_code == 200, response.text
    check(response.json(), SCHEMAS[schema])


def test_unverified_signals_still_match_the_contract(computed: Path) -> None:
    client = make_client(computed, capabilities=pipeline.Capabilities())
    for url, schema in (
        (f"/api/days/{DAY}", "DaySummary"),
        (f"/api/days/{DAY}/rr", "RrSeries"),
        (f"/api/days/{DAY}/activity", "ActivitySeries"),
        (f"/api/days/{DAY}/stress", "StressStrip"),
        (f"/api/days/{DAY}/sleep", "SleepNight"),
    ):
        check(client.get(url).json(), SCHEMAS[schema])


def test_web_fixtures_validate_with_the_same_checker() -> None:
    index = json.loads((API / "fixtures" / "index.json").read_text())
    for name, schema in index.items():
        path = API / "fixtures" / f"{name.removesuffix('.json')}.json"
        check(json.loads(path.read_text()), SCHEMAS[schema], name)


def test_day_summary_has_every_daily_metric(client: TestClient) -> None:
    metrics = client.get(f"/api/days/{DAY}").json()["metrics"]
    assert list(metrics) == list(DAILY_IDS)
    for metric in metrics.values():
        if metric["value"] is None and metric["value_text"] in (None, "unknown"):
            assert metric["quality"] in ("insufficient", "unsupported") and metric["reasons"]


def test_catalogue_citations_come_from_the_science_document() -> None:
    science = (ROOT / "docs" / "science.md").read_text()
    for info in CATALOGUE.values():
        if not info["citations"]:
            assert info["is_pulso_convention"], info["id"]
            assert any("Pulso convention" in text for text in info["limitations"])
            assert f"`{info['id']}`" in science
        for citation in info["citations"]:
            assert citation["doi"] is None or citation["doi"] in science


@pytest.mark.parametrize(
    ("method", "url", "status", "code"),
    [
        ("GET", "/api/days/2999-01-01", 404, "not_found"),
        ("GET", "/api/days/yesterday", 404, "not_found"),
        ("GET", "/api/metrics/steps", 404, "not_found"),
        ("GET", "/api/nothing", 404, "not_found"),
        ("GET", "/api/trends/unusual_pattern_flag", 422, "validation_error"),
        ("GET", "/api/trends/rmssd?days=8", 422, "validation_error"),
        ("GET", f"/api/days/{DAY}/hr?step=2", 422, "validation_error"),
        ("GET", f"/api/days/{DAY}/hr?from=1500000000&to=1700000000", 422, "too_many_points"),
        ("GET", "/api/days?from=2020-01-01&to=2024-01-01", 422, "validation_error"),
    ],
)
def test_errors(client: TestClient, method: str, url: str, status: int, code: str) -> None:
    response = client.request(method, url)
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    check(response.json(), SCHEMAS["ApiError"])


def test_profile_update_validates_and_recomputes(tmp_path: Path) -> None:
    client = make_client(small_db(tmp_path))
    body = client.get("/api/profile").json()
    del body["updated_at"]
    bad = client.put("/api/profile", json={**body, "height_cm": 20})
    assert bad.json()["error"]["code"] == "validation_error"
    assert client.put("/api/profile", json={"sex": "male"}).status_code == 422
    updated = client.put("/api/profile", json={**body, "sleep_target_min": 450})
    check(updated.json(), SCHEMAS["Profile"])
    day = client.get(f"/api/days/{DAY}").json()
    assert day["profile_used"]["sleep_target_min"] == 450


@pytest.mark.parametrize("body", [{}, {"ack": "yes"}, {"ack": 1}])
def test_sync_needs_an_explicit_ack(client: TestClient, body: dict[str, Any]) -> None:
    response = client.post("/api/sync", json=body)
    assert (response.status_code, response.json()["error"]["code"]) == (422, "ack_required")


@pytest.mark.parametrize(("address", "outcome"), [(None, "strap_not_found"), ("x", "success")])
def test_sync_runs_in_the_background(tmp_path: Path, address: str | None, outcome: str) -> None:
    client = make_client(small_db(tmp_path), address=address)
    started = client.post("/api/sync", json={"ack": False})
    assert started.status_code == 202 and started.json()["state"] == "running"
    check(started.json(), SCHEMAS["SyncStatus"])
    client.app.state.jobs.wait()  # type: ignore[attr-defined]
    status = client.get("/api/sync/status").json()
    check(status, SCHEMAS["SyncStatus"])
    assert status["history"][0]["outcome"] == outcome
    assert status["history"][0]["ack"] is False


def wait_for(check_now: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 5
    while not check_now():
        assert time.monotonic() < deadline
        time.sleep(0.02)


@pytest.mark.parametrize(
    ("ended", "outcome", "own_run"),
    [("complete", "success", False), ("time_limit", "partial", False), (None, "success", True)],
)
def test_sync_now_follows_the_one_already_running(
    tmp_path: Path, ended: str | None, outcome: str, own_run: bool
) -> None:
    """Pressing Sync now during an automatic sync reports that sync, never a lock failure."""
    path = small_db(tmp_path)
    client = make_client(path, address="AA:BB:CC:DD:EE:FF")
    conn = connect(path)
    device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
    with collection_lock():  # held by the watcher's sync
        if ended:
            attempt = conn.execute(
                "INSERT INTO sync_attempts(device_id, started_ms) VALUES (?, ?)",
                (device, time.time_ns() // 1_000_000),
            ).lastrowid
        assert client.post("/api/sync", json={"ack": True}).status_code == 202

        def current() -> dict[str, Any]:
            return client.get("/api/sync/status").json()["current"] or {}

        wait_for(lambda: bool(current().get("note")))
        expected = "A sync is already running" if ended else "Another Pulso task"
        assert current()["note"].startswith(expected)
        check(client.get("/api/sync/status").json(), SCHEMAS["SyncStatus"])
        if ended:
            conn.execute(
                "INSERT INTO sync_boundaries(attempt_id, received, committed_ms) VALUES (?, 7, 1)",
                (attempt,),
            )
            conn.execute(
                "UPDATE sync_attempts SET outcome = ?, finished_ms = ? WHERE id = ?",
                (ended, time.time_ns() // 1_000_000, attempt),
            )
    conn.close()
    client.app.state.jobs.wait()  # type: ignore[attr-defined]
    run = client.get("/api/sync/status").json()["history"][0]
    assert run["outcome"] == outcome
    assert run["records_received"] == (3 if own_run else 7)  # FakeEngine reports 3
    assert (run["note"] is None) == own_run
    assert (run["error"] is None) == (outcome == "success")


def test_sync_now_gives_up_when_the_strap_stays_busy_without_a_sync(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(jobs, "BUSY_WAIT_S", 0.0)
    client = make_client(small_db(tmp_path), address="AA:BB:CC:DD:EE:FF")
    with collection_lock():
        client.post("/api/sync", json={"ack": True})
        client.app.state.jobs.wait()  # type: ignore[attr-defined]
    run = client.get("/api/sync/status").json()["history"][0]
    assert run["outcome"] == "failed"
    assert run["error"] == "Another Pulso task is using the strap. Try again when it ends."


def test_import_recomputes_and_delete_empties(tmp_path: Path) -> None:
    source = tmp_path / "noop.db"
    noop = sqlite3.connect(source)
    noop.execute(
        "CREATE TABLE frames (id INTEGER PRIMARY KEY, device_id INTEGER, recv_ms INTEGER,"
        " char TEXT, inner_type INTEGER, unix INTEGER, hr INTEGER, hex TEXT)"
    )
    for offset in range(90):
        raw = synth.v18(unix=synth.UNIX + offset, index=offset)
        noop.execute(
            "INSERT INTO frames (device_id, recv_ms, char, hr, hex) VALUES (1, 0, 'data', 80, ?)",
            (raw.hex(),),
        )
    noop.commit()
    noop.close()
    client = make_client(tmp_path / "target.db")
    result = client.post("/api/import", files={"file": ("n.db", source.read_bytes())})
    assert result.status_code == 200, result.text
    check(result.json(), SCHEMAS["ImportResult"])
    assert result.json()["records_inserted"] == 90 and result.json()["days_recomputed"]
    csv = client.get("/api/export.csv")
    assert csv.headers["content-type"].startswith("text/csv")
    assert len(csv.text.splitlines()) == 2
    assert client.post("/api/import", files={"file": ("a.csv", b"date\n")}).status_code == 400
    assert client.request("DELETE", "/api/data", json={"confirm": "no"}).status_code == 422
    assert client.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204
    assert client.get("/api/data").json()["raw_records"] == 0


def test_cross_site_writes_and_foreign_hosts_are_refused(client: TestClient) -> None:
    origin = {"origin": "https://example.org"}
    assert client.post("/api/sync", json={"ack": True}, headers=origin).status_code == 400
    assert client.get("/api/health", headers={"host": "example.org"}).status_code == 400


def test_web_app_is_served_with_spa_fallback(computed: Path, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<title>Pulso</title>")
    (tmp_path / "secret").write_text("no")
    client = make_client(computed, web_dist=dist)
    for url in ("/", "/trends/rmssd", "/%2e%2e/secret"):
        assert "Pulso" in client.get(url).text


def test_pu2_daily_metrics_and_explainers(client: TestClient) -> None:
    summary = client.get(f"/api/days/{DAY}").json()
    check(summary, SCHEMAS["DaySummary"])
    metrics = summary["metrics"]
    for metric_id in (
        "sleep_target",
        "sleep_debt",
        "sleep_need",
        "sleep_performance",
        "sleep_window_efficiency",
    ):
        value = metrics[metric_id]
        assert value["quality"] in ("low", "insufficient", "unsupported")
        assert value["reasons"]
        assert value["explain_id"] == metric_id
        info = client.get(f"/api/metrics/{metric_id}").json()
        assert info["is_pulso_convention"]
    assert metrics["sleep_target"]["value"] == 480
    assert metrics["sleep_debt"]["value"] is None  # only two nights in fixture
    assert metrics["sleep_need"]["value"] == 480
    assert metrics["sleep_performance"]["value"] == pytest.approx(
        min(100, 100 * metrics["total_sleep_time"]["value"] / 480)
    )
    for key in ("sleep_need", "sleep_performance"):
        assert "debt_not_yet_available" in {r["code"] for r in metrics[key]["reasons"]}


def test_pu2_old_cached_summary_recomputed_with_prior_nights(
    tmp_path: Path, computed: Path
) -> None:
    import shutil
    from datetime import date, timedelta

    path = Path(shutil.copy(computed, tmp_path / "pu2.db"))
    conn = connect(path)
    stored = json.loads(
        conn.execute(
            "SELECT metrics FROM daily_metrics WHERE date=? AND family='day'", (DAY,)
        ).fetchone()[0]
    )
    del stored["metrics"]["sleep_need"]
    conn.execute(
        "UPDATE daily_metrics SET metrics=? WHERE date=? AND family='day'",
        (json.dumps(stored), DAY),
    )
    for back in range(1, 8):
        prior = json.loads(json.dumps(stored))
        prior["metrics"]["total_sleep_time"]["value"] = 360 if back == 1 else 480
        conn.execute(
            "INSERT OR REPLACE INTO daily_metrics (date,family,metrics,quality,computed_at)"
            " VALUES (?,'day',?,'{}',0)",
            ((date.fromisoformat(DAY) - timedelta(days=back)).isoformat(), json.dumps(prior)),
        )
    conn.close()
    with make_client(path) as api:
        summary = api.get(f"/api/days/{DAY}").json()
        check(summary, SCHEMAS["DaySummary"])
        metrics = summary["metrics"]
        assert metrics["sleep_debt"]["value"] == 120
        assert metrics["sleep_need"]["value"] == 540
        assert metrics["sleep_performance"]["value"] == pytest.approx(
            100 * min(metrics["total_sleep_time"]["value"] / 540, 1)
        )
        assert metrics["sleep_window_efficiency"]["value"] is not None
        assert metrics["sleep_efficiency"]["value"] is None  # no diary invented


def test_stress_strip_is_hidden_without_live_rr(client: TestClient) -> None:
    body = client.get(f"/api/days/{DAY}/stress").json()
    metric = body["metric"]
    assert body["visible"] is False and body["t"] == [] and body["level"] == []
    assert metric["id"] == "autonomic_load_still" and metric["value"] is None
    assert metric["evidence"] == "convention" and metric["reasons"]
    assert body["level_labels"] == ["Low", "Moderate", "Elevated", "High"]
    summary = client.get(f"/api/days/{DAY}").json()["metrics"]["autonomic_load_still"]
    assert summary["reasons"] == metric["reasons"]


def test_old_method_refreshes_sleep_fallback(computed: Path, tmp_path: Path) -> None:
    import shutil

    path = tmp_path / "old-method.db"
    shutil.copyfile(computed, path)
    conn = connect(path)
    row = conn.execute(
        "SELECT metrics FROM daily_metrics WHERE date=? AND family='day'", (DAY,)
    ).fetchone()
    stored = json.loads(row[0])
    stored["method_version"] = "before_sleep_target_fallback"
    stored["metrics"]["sleep_need"]["value"] = None
    conn.execute(
        "UPDATE daily_metrics SET metrics=? WHERE date=? AND family='day'",
        (json.dumps(stored), DAY),
    )
    conn.close()
    with make_client(path) as api:
        metrics = api.get(f"/api/days/{DAY}").json()["metrics"]
        assert metrics["sleep_need"]["value"] == 480
        assert "debt_not_yet_available" in {r["code"] for r in metrics["sleep_need"]["reasons"]}


def test_sleep_stage_validation_report_is_local(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "report.db"), base_url="http://127.0.0.1") as client:
        response = client.get("/docs/sleep-staging-validation.md")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "## External validation: DREAMT" in response.text
    assert "0.1800 [0.1582, 0.2015]" in response.text


def test_sleep_api_includes_external_validation_beside_original(client: TestClient) -> None:
    response = client.get(f"/api/days/{DAY}/sleep")
    assert response.status_code == 200
    validation = response.json()["validation"]
    assert validation is not None
    assert validation["dataset"] != "DREAMT"
    assert validation["external_validation"]["dataset"] == "DREAMT"
    assert validation["external_validation"]["kappa_4class"] == 0.18


def test_wrist_retains_latest_valid_transition_per_device(tmp_path: Path) -> None:
    from pulso.protocol import parse_frame
    from pulso.store import get_or_create_device, ingest_frame

    path = tmp_path / "wrist.db"
    conn = connect(path)
    device = get_or_create_device(conn, "synthetic-wrist")
    other = get_or_create_device(conn, "synthetic-other")
    api = make_client(path)
    url = f"/api/devices/device-{device}/wrist"
    assert api.get(url).json()["state"] is None
    for target, number, unix in [
        (device, 9, 1700000000),
        (device, 10, 1700000060),
        (other, 9, 1700000120),
        (device, 9, 1699999999),
    ]:
        ingest_frame(
            conn, target, parse_frame(synth.event(number, b"", unix)), unix * 1000, "event"
        )
    data = api.get(url).json()
    assert data == {
        "device_id": f"device-{device}",
        "state": "off",
        "event_at": 1700000060,
        "as_of": "last_sync",
        "reason": None,
    }
    assert api.get("/api/devices/device-999/wrist").status_code == 404
    conn.close()


def test_latest_day_listing_includes_old_data(client: TestClient) -> None:
    listing = client.get("/api/days?latest=true").json()
    assert len(listing["days"]) == 1
    assert listing["days"][0]["has_data"]
    assert listing["from"] == listing["to"] == listing["days"][0]["date"]
