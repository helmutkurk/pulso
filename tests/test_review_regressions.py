"""Security regressions use only synthetic stores and injected state; no hardware."""

import os
import threading
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from pulso import pipeline
from pulso.api.app import create_app
from pulso.api.errors import ApiProblem
from pulso.ble import SyncConfig
from pulso.store import connect


def test_private_database_and_sidecars_on_create_and_reopen(tmp_path: Path) -> None:
    target = tmp_path / "private" / "store.db"
    old = os.umask(0o022)
    try:
        conn = connect(target)
        assert target.parent.stat().st_mode & 0o777 == 0o700
        for p in (target, Path(str(target) + "-wal"), Path(str(target) + "-shm")):
            assert p.stat().st_mode & 0o777 == 0o600
            p.chmod(0o644)
        reopened = connect(target)
        for p in (target, Path(str(target) + "-wal"), Path(str(target) + "-shm")):
            assert p.stat().st_mode & 0o777 == 0o600
        reopened.close()
        conn.close()
        assert tmp_path.stat().st_mode & 0o777 != 0  # custom parent is not chmodded
    finally:
        os.umask(old)


def test_default_engine_never_acknowledges() -> None:
    assert SyncConfig().no_ack


def test_long_hr_window_is_rejected_before_signal_allocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(tmp_path / "db")
    spy = Mock(side_effect=AssertionError("must not allocate"))
    monkeypatch.setattr(pipeline, "load_signals", spy)
    client = TestClient(app, base_url="http://127.0.0.1")
    response = client.get("/api/days/2024-01-01/hr?from=1704067200&to=1767225600&step=900")
    assert response.status_code == 422
    spy.assert_not_called()


@pytest.mark.parametrize("operation", ["delete", "import"])
def test_queued_mutation_rechecks_sync_after_acquiring_lock(tmp_path: Path, operation: str) -> None:
    jobs = create_app(tmp_path / "db").state.jobs
    waiting = threading.Event()
    stop = threading.Event()
    errors: list[ApiProblem] = []

    raw_lock = jobs.lock

    class ObservedLock:
        def __enter__(self) -> None:
            waiting.set()  # The worker has reached acquisition, after any early state check.
            raw_lock.acquire()

        def __exit__(self, *args: object) -> None:
            raw_lock.release()

    jobs.lock = ObservedLock()

    def mutate() -> None:
        try:
            if operation == "delete":
                jobs.delete_data()
            else:
                jobs.import_file("synthetic.db", b"SQLite format 3\x00")
        except ApiProblem as error:
            errors.append(error)

    with raw_lock:
        worker = threading.Thread(target=mutate)
        worker.start()
        assert waiting.wait(2)
        # Reserve a running sync while the mutation is queued on the storage lock.
        jobs._thread = threading.Thread(target=lambda: stop.wait(5))
        jobs._thread.start()
    try:
        worker.join(2)
        assert not worker.is_alive()
        assert len(errors) == 1 and errors[0].status == 409
    finally:
        stop.set()
        jobs.wait()


def test_upload_actual_bytes_and_invalid_length_are_bounded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("pulso.api.app.MAX_UPLOAD", 8)
    app = create_app(tmp_path / "db")
    handler = Mock(side_effect=AssertionError("oversize upload reached importer"))
    monkeypatch.setattr(app.state.jobs, "import_file", handler)
    client = TestClient(app, base_url="http://127.0.0.1")
    for headers, body in [
        ({}, iter([b"1234", b"56789"])),
        ({"content-length": "invalid"}, b"x"),
        ({"content-length": "1"}, b"123456789"),
    ]:
        assert client.post("/api/import", content=body, headers=headers).status_code == 422
    handler.assert_not_called()


@pytest.mark.parametrize(
    "origin", ["http://127.0.0.1:9999", "http://localhost:9999", "https://127.0.0.1", "null"]
)
def test_cross_origin_multipart_and_preflight_are_rejected(tmp_path: Path, origin: str) -> None:
    client = TestClient(create_app(tmp_path / "db"), base_url="http://127.0.0.1")
    assert (
        client.post(
            "/api/import", files={"file": ("fake", b"x")}, headers={"origin": origin}
        ).status_code
        == 400
    )
    assert client.options("/api/sync", headers={"origin": origin}).status_code == 400
    assert client.get("/api/health", headers={"host": "testserver"}).status_code == 400


def test_legacy_cached_epochs_are_recomputed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date
    from types import SimpleNamespace

    from pulso.api import queries

    conn = connect(tmp_path / "db")
    try:
        ctx = queries.Context(conn, pipeline.Capabilities())
        legacy = {
            "experimental": True,
            "validation": None,
            "stage_summary": None,
            "stages_supported": False,
            "epochs": {"states": ["sleep"]},
        }
        monkeypatch.setattr(ctx, "stored", lambda *args: {"2024-01-01": legacy})
        fresh = {"fresh": True}
        monkeypatch.setattr(ctx, "computed", lambda *args: SimpleNamespace(night=fresh))
        monkeypatch.setattr("pulso.api.queries.sleep_stages.load_model", lambda: None)
        result = queries.sleep_night(ctx, date(2024, 1, 1))
        context = result.pop("context")
        assert result == fresh
        assert context["journal_date"] == "2023-12-31"
        assert context["habits"] == []
        assert context["comparison"]["rmssd"]["n"] == 0
        assert context["comparison"]["rmssd"]["reason"] == "fewer than 3 comparable nights"
    finally:
        conn.close()


def test_cached_reason_uses_current_privacy_safe_wording(tmp_path: Path) -> None:
    import json
    from datetime import date

    from pulso.api.queries import Context

    conn = connect(tmp_path / "db")
    try:
        data = pipeline.compute_day(conn, date(2024, 1, 1)).summary
        data["metrics"]["rmssd"]["reasons"] = [
            {"code": "rr_order_or_timing_unverified", "text": "obsolete synthetic explanation"}
        ]
        conn.execute(
            "INSERT INTO daily_metrics(date, family, metrics, quality, computed_at) "
            "VALUES (?, 'day', ?, '{}', 0)",
            ("2024-01-01", json.dumps(data)),
        )
        day = date(2024, 1, 1)
        stored = Context(conn, pipeline.Capabilities()).stored("day", day, day)
        assert stored[day.isoformat()]["metrics"]["rmssd"]["reasons"][0] == pipeline.reason(
            "rr_order_or_timing_unverified"
        )
    finally:
        conn.close()
