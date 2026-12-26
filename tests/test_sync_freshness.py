"""Synthetic sync reminder policy and watcher integration; no hardware."""

import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pulso import operations as op
from pulso.api.live import status
from pulso.ble.state import LivePublisher
from pulso.ble.watch import Watcher
from pulso.store import connect, get_or_create_device
from pulso.sync_freshness import SYNC_REMINDER_INTERVAL_S, sync_freshness

_NOTIFY = op.notify


@pytest.mark.parametrize("hours, overdue", [(0, False), (24, False), (24.001, True), (48, True)])
def test_threshold(hours: float, overdue: bool) -> None:
    result = sync_freshness(1000, 1000 + hours * 3600)
    assert result["sync_overdue"] is overdue
    assert result["hours_since_complete_sync"] == pytest.approx(hours)


def test_unknown_and_future() -> None:
    assert sync_freshness(None, 1000)["sync_freshness_reason"] == "no_complete_sync"
    result = sync_freshness(2000, 1000)
    assert result["hours_since_complete_sync"] is None
    assert not result["sync_overdue"]
    assert result["sync_freshness_reason"] == "clock_in_future"


def test_writer_crosses_threshold_on_heartbeat(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Mock(return_value=1000 + 24 * 3600)
    monkeypatch.setattr(op.time, "time", clock)
    live = LivePublisher()
    live.state.last_complete_sync_ms = 1000000
    live.state.last_sync_outcome = "disconnected"
    live.publish()
    snapshot = json.loads(op.live_path().read_text())
    assert snapshot["schema"] == 1
    assert snapshot["hours_since_complete_sync"] == 24
    assert snapshot["sync_overdue"] is False
    clock.return_value += 1
    live.publish()
    snapshot = json.loads(op.live_path().read_text())
    assert snapshot["sync_overdue"] is True
    assert snapshot["hours_since_complete_sync"] == pytest.approx(24 + 1 / 3600)
    assert snapshot["last_sync_outcome"] == "disconnected"


def test_live_publisher_and_old_reader_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setattr(op.time, "time", lambda: 200000)
    live = LivePublisher()
    live.state.last_complete_sync_ms = 100000 * 1000
    live.publish()
    answer = status()
    assert answer["schema"] == 1
    assert answer["sync_overdue"]
    assert answer["hours_since_complete_sync"] == pytest.approx(100000 / 3600)
    # Age is recomputed even when the watcher has stopped.
    monkeypatch.setattr(op.time, "time", lambda: 210000)
    assert status()["hours_since_complete_sync"] == pytest.approx(110000 / 3600)


def test_reminder_twelve_hours_and_missing_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setattr(op, "notify", _NOTIFY)
    clock = Mock(return_value=200000)
    monkeypatch.setattr(op.time, "time", clock)
    monkeypatch.setattr(
        op, "collection_status", lambda _: {**sync_freshness(1, clock()), "battery_pct": None}
    )
    send = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(op.subprocess, "run", send)
    conn = connect(tmp_path / "synthetic.db")
    try:
        op.check_notifications(conn)
        op.check_notifications(conn)
        assert send.call_count == 1
        assert "55 h sin sincronizar del todo" in send.call_args.args[0][-1]
        clock.return_value += SYNC_REMINDER_INTERVAL_S - 1
        op.check_notifications(conn)
        assert send.call_count == 1
        clock.return_value += 1
        op.check_notifications(conn)
        assert send.call_count == 2
        monkeypatch.setattr(op.subprocess, "run", Mock(side_effect=FileNotFoundError))
        clock.return_value += SYNC_REMINDER_INTERVAL_S
        op.check_notifications(conn)
    finally:
        conn.close()


@pytest.mark.parametrize("collector_notified", [False, True])
def test_only_complete_resets_and_backlog_completion_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, collector_notified: bool
) -> None:
    from pulso.ble import watch

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setattr(op.time, "time", lambda: 200000)
    monkeypatch.setattr(watch, "_close_interrupted", lambda _: None)
    send = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(op.subprocess, "run", send)
    monkeypatch.setattr(op, "notify", _NOTIFY)
    path = tmp_path / "synthetic.db"
    conn = connect(path)
    settings = op.Settings(address="AA:BB:CC:DD:EE:FF")
    device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")

    def attempt(finished: int, outcome: str) -> None:
        conn.execute(
            "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome) "
            "VALUES (?, ?, ?, ?)",
            (device, finished - 1, finished, outcome),
        )

    try:
        attempt(1000, "complete")
        watcher = Watcher(path)
        watcher._refresh(settings)
        send.assert_not_called()  # Startup must not replay a historical completion.
        for outcome in ("partial", "disconnected", "no_ack_boundary"):
            attempt(199000000, outcome)
            watcher._refresh(settings)
            watcher.live.publish()
            assert status()["sync_overdue"]
            assert watcher.live.state.last_complete_sync_ms == 1000
        send.assert_not_called()
        attempt(200000000, "complete")
        if collector_notified:
            # The CLI/web collector can win the race to announce this completion.
            assert op.notify(
                "sync-caught-up", "Backlog complete", interval=SYNC_REMINDER_INTERVAL_S
            )
        watcher._refresh(settings)
        watcher._refresh(settings)
        watcher.live.publish()
        assert not status()["sync_overdue"]
        send.assert_called_once()
        attempt(200060000, "complete")
        watcher._refresh(settings)
        assert send.call_count == 1  # Routine completions do not emit catch-up notices.
    finally:
        conn.close()


def test_ledger_failure_cannot_deliver_repeated_popups(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    monkeypatch.setattr(op, "notify", _NOTIFY)
    send = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(op.subprocess, "run", send)
    monkeypatch.setattr(op, "atomic_json", Mock(side_effect=OSError("full disk")))
    assert not op.notify("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    assert not op.notify("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    send.assert_not_called()


def test_reminder_ledger_survives_restart_and_clock_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    clock = Mock(return_value=200000)
    monkeypatch.setattr(op.time, "time", clock)
    send = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(op.subprocess, "run", send)
    assert _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    # All state is on disk, so a new process sees the same reservation.
    ledger = op.state_home() / "notifications.json"
    assert json.loads(ledger.read_text())["stale"] == 200000
    clock.return_value = 199000
    assert not _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    clock.return_value = 200000 + SYNC_REMINDER_INTERVAL_S
    assert _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    assert send.call_count == 2
    # A ledger written under a wrong, far-future clock mutes one interval at most.
    ledger.write_text(json.dumps({"stale": 10**10}))
    assert _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    assert send.call_count == 3


def test_optional_notification_transport_can_recover(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    send = Mock(side_effect=FileNotFoundError())
    monkeypatch.setattr(op.subprocess, "run", send)
    assert not _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    # Failed delivery must not consume the reminder interval after support returns.
    send.side_effect = None
    send.return_value = SimpleNamespace(returncode=0)
    assert _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)


def test_ambiguous_delivery_waits_twelve_hours(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Mock(return_value=200000)
    monkeypatch.setattr(op.time, "time", clock)
    send = Mock(side_effect=op.subprocess.TimeoutExpired("notify-send", 5))
    monkeypatch.setattr(op.subprocess, "run", send)
    assert not _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    send.side_effect = None
    send.return_value = SimpleNamespace(returncode=0)
    clock.return_value += SYNC_REMINDER_INTERVAL_S - 1
    assert not _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    assert send.call_count == 1
    clock.return_value += 1
    assert _NOTIFY("stale", "Reminder", interval=SYNC_REMINDER_INTERVAL_S)
    assert send.call_count == 2


def test_sync_status_uses_configured_complete_attempt_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi.testclient import TestClient

    from pulso.api import create_app

    monkeypatch.setattr(op.time, "time", lambda: 200000)
    op.atomic_json(op.config_home() / "pulso/config.json", {"address": "AA:BB:CC:DD:EE:FF"})
    path = tmp_path / "synthetic.db"
    conn = connect(path)
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        other = get_or_create_device(conn, "ble:11:22:33:44:55:66")
        for target, finished, outcome in (
            (device, 100000000, "complete"),
            (device, 199000000, "disconnected"),
            (device, 199500000, "no_ack_boundary"),
            (other, 200000000, "complete"),
        ):
            conn.execute(
                "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome) "
                "VALUES (?, ?, ?, ?)",
                (target, finished - 1, finished, outcome),
            )
    finally:
        conn.close()
    with TestClient(create_app(path), base_url="http://127.0.0.1") as client:
        response = client.get("/api/sync/status")
        assert response.status_code == 200
        body = response.json()
        assert body["sync_overdue"] is True
        assert body["hours_since_complete_sync"] == pytest.approx(100000 / 3600)
        for field in ("sync_overdue", "hours_since_complete_sync", "sync_freshness_reason"):
            assert body[field] == body["collection"][field]
        assert body["last_success_at"] == body["collection"]["last_success_at"] == 100000
        assert body["collection"]["last_attempt_at"] == 199500
        assert body["collection"]["last_attempt_outcome"] == "no_ack_boundary"


def test_an_old_failed_run_does_not_hide_a_later_automatic_sync(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from pulso.api import create_app

    path = tmp_path / "synthetic.db"
    conn = connect(path)
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        with TestClient(create_app(path), base_url="http://127.0.0.1") as client:
            conn.execute(
                "INSERT INTO api_runs(kind, started_at, finished_at, outcome, ack, error)"
                " VALUES ('sync', 1000, 1001, 'failed', 1, 'synthetic')"
            )
            assert client.get("/api/sync/status").json()["state"] == "error"
            conn.execute(
                "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome)"
                " VALUES (?, 2000000, 2001000, 'complete')",
                (device,),
            )
            body = client.get("/api/sync/status").json()
        assert body["state"] == "idle"
        assert body["last_success_at"] == 2001
    finally:
        conn.close()


def test_schema_one_snapshot_without_additions_is_readable() -> None:
    live = LivePublisher()
    live.publish()
    path = op.live_path()
    snapshot = json.loads(path.read_text())
    for field in (
        "last_complete_sync_ms",
        "sync_overdue",
        "hours_since_complete_sync",
        "sync_freshness_reason",
    ):
        del snapshot[field]
    op.atomic_json(path, snapshot)
    answer = status()
    assert answer["schema"] == 1
    assert answer["sync_overdue"] is False
    assert answer["hours_since_complete_sync"] is None
    assert answer["sync_freshness_reason"] == "no_complete_sync"


def test_unconfigured_strap_does_not_borrow_another_devices_sync(tmp_path: Path) -> None:
    conn = connect(tmp_path / "synthetic.db")
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        conn.execute(
            "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome) "
            "VALUES (?, 1, 2, 'complete')",
            (device,),
        )
        result = op.collection_status(conn)
        assert result["sync_overdue"] is False
        assert result["hours_since_complete_sync"] is None
        assert result["sync_freshness_reason"] == "no_complete_sync"
    finally:
        conn.close()


@pytest.mark.parametrize("ack", [False, True])
@pytest.mark.parametrize("overdue", [False, True])
def test_web_completion_notifies_without_watcher(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ack: bool, overdue: bool
) -> None:
    from fastapi.testclient import TestClient

    from pulso.api import create_app
    from tests.test_api import FakeEngine

    path = tmp_path / "synthetic.db"
    monkeypatch.setattr(op.time, "time", lambda: 200000)
    conn = connect(path)
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        finished = 100000000 if overdue else 199000000
        conn.execute(
            "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome) "
            "VALUES (?, 1, ?, 'complete')",
            (device, finished),
        )
    finally:
        conn.close()
    send = Mock(return_value=True)
    monkeypatch.setattr(op, "notify", send)
    with TestClient(
        create_app(path, address="AA:BB:CC:DD:EE:FF", engine_factory=FakeEngine),
        base_url="http://127.0.0.1",
    ) as client:
        assert client.post("/api/sync", json={"ack": ack}).status_code == 202
        client.app.state.jobs.wait()
        assert client.get("/api/sync/status").json()["history"][0]["outcome"] == "success"
    assert send.call_count == int(ack and overdue)
    if ack and overdue:
        assert send.call_args.args[0] == "sync-caught-up"
        assert send.call_args.kwargs["interval"] == SYNC_REMINDER_INTERVAL_S


@pytest.mark.parametrize(
    "hours, alert",
    [
        (23.999, None),
        (24, None),
        (24.001, "reminder"),
        (71.999, "reminder"),
        (72, "reminder"),
        (72.001, "warning"),
        (167.999, "warning"),
        (168, "warning"),
        (168.001, "critical"),
    ],
)
def test_alert_levels(hours: float, alert: str | None) -> None:
    assert sync_freshness(1000, 1000 + hours * 3600)["sync_alert"] == alert


@pytest.mark.parametrize("last", [None, 2000])
def test_unknown_or_future_clock_raises_no_alert(last: float | None) -> None:
    assert sync_freshness(last, 1000)["sync_alert"] is None


def _attempt(
    conn: sqlite3.Connection,
    device: int,
    started_s: int,
    outcome: str = "complete",
    boundaries: tuple[tuple[bytes | None, str | None, int | None], ...] = (),
) -> None:
    attempt = conn.execute(
        "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome)"
        " VALUES (?, ?, ?, ?)",
        (device, started_s * 1000, (started_s + 60) * 1000, outcome),
    ).lastrowid
    for token, reason, acked in boundaries:
        conn.execute(
            "INSERT INTO sync_boundaries(attempt_id, received, end_token, reject_reason,"
            " committed_ms, acked_ms) VALUES (?, 1, ?, ?, ?, ?)",
            (attempt, token, reason, started_s * 1000, acked),
        )


ACKED = (b"\x01" * 8, None, 1)
UNACKED = (b"\x02" * 8, None, None)
REJECTED = (b"\x03" * 8, "integrity failure in chunk", None)
UNSUPPORTED = (None, "unsupported END layout", None)
TAIL = (None, None, None)


@pytest.mark.parametrize(
    "later, expected",
    [
        ((), 1000),
        (((2000, "complete", (ACKED, ACKED, TAIL)),), 2000),
        (((2000, "complete", ()),), 2000),
        (((2000, "complete", (TAIL,)),), 2000),
        (((2000, "complete", (ACKED, UNACKED)),), 1000),
        (((2000, "complete", (REJECTED, TAIL)),), 1000),
        (((2000, "complete", (UNSUPPORTED,)),), 1000),
        (((2000, "disconnected", (ACKED,)),), 1000),
        (((2000, "no_ack_boundary", (UNACKED,)),), 1000),
    ],
)
def test_pending_since_needs_a_complete_acknowledged_attempt(
    tmp_path: Path,
    later: tuple[tuple[int, str, tuple[tuple[bytes | None, str | None, int | None], ...]], ...],
    expected: int,
) -> None:
    conn = connect(tmp_path / "synthetic.db")
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        _attempt(conn, device, 1000, boundaries=(ACKED,))
        for started, outcome, boundaries in later:
            _attempt(conn, device, started, outcome, boundaries)
        assert op.pending_since(conn, device, 10_000) == expected
    finally:
        conn.close()


def test_pending_since_is_unknown_without_a_qualifying_attempt(tmp_path: Path) -> None:
    conn = connect(tmp_path / "synthetic.db")
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        other = get_or_create_device(conn, "ble:11:22:33:44:55:66")
        assert op.pending_since(conn, device, 10_000) is None
        _attempt(conn, device, 1000, boundaries=(UNACKED,))
        _attempt(conn, other, 2000, boundaries=(ACKED,))
        assert op.pending_since(conn, device, 10_000) is None
        _attempt(conn, device, 20_000, boundaries=(ACKED,))
        assert op.pending_since(conn, device, 10_000) is None  # clock in the future
    finally:
        conn.close()


@pytest.mark.parametrize("configured", [True, False])
def test_status_reports_pending_and_alert_of_the_configured_strap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, configured: bool
) -> None:
    from fastapi.testclient import TestClient

    from pulso.api import create_app

    monkeypatch.setattr(op.time, "time", lambda: 1_000_000)
    monkeypatch.setattr(
        op,
        "load_settings",
        lambda: op.Settings(address="AA:BB:CC:DD:EE:FF" if configured else None),
    )
    path = tmp_path / "synthetic.db"
    conn = connect(path)
    try:
        device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
        _attempt(conn, device, 100_000, boundaries=(ACKED,))
    finally:
        conn.close()
    with TestClient(create_app(path), base_url="http://127.0.0.1") as client:
        body = client.get("/api/sync/status").json()
    assert body["collection"]["pending_since"] == (100_000 if configured else None)
    alert = "critical" if configured else None
    assert body["sync_alert"] == body["collection"]["sync_alert"] == alert
