"""Synthetic collection setup, cross-process exclusion and notification behavior."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from pulso import operations as op
from pulso.ble.watch import Proximity
from pulso.cli import main
from pulso.store import connect

_NOTIFY = op.notify


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))


def test_setup_remove_idempotent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    control = Mock(return_value="")
    monkeypatch.setattr(op, "systemctl", control)
    args = ["setup", "--address", "AA:BB:CC:DD:EE:FF", "--name", "Test strap"]
    assert main(args) == 0
    before = (tmp_path / "config/systemd/user/pulso-sync.service").read_text()
    assert main(args) == 0
    assert (tmp_path / "config/systemd/user/pulso-sync.service").read_text() == before
    assert op.load_settings().name == "Test strap"
    path = tmp_path / "config/pulso/config.json"
    assert path.stat().st_mode & 0o777 == 0o600
    assert control.call_args_list
    assert main(["setup", "--remove"]) == 0
    assert main(["setup", "--remove"]) == 0
    assert not path.exists()
    assert not list((tmp_path / "config/systemd/user").glob("pulso-*.service"))


def test_units_are_portable_and_bounded() -> None:
    units = op.render_units(op.Settings(live_start="22:30", live_duration=3600))
    assert "--ack --background" in units["pulso-sync.service"]
    assert "TimeoutStartSec=55min" in units["pulso-sync.service"]
    assert "22:30:00" in units["pulso-live.timer"]
    assert "--duration 3600" in units["pulso-live.service"]
    for text in units.values():
        assert "/home/" not in text and "AA:BB" not in text
    assert "Restart=on-failure" in units["pulso-watch.service"]


def test_notifications_throttle_across_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(op, "notify", _NOTIFY)
    send = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(op.subprocess, "run", send)
    clock = Mock(return_value=1000)
    monkeypatch.setattr(op.time, "time", clock)
    assert op.notify("battery", "Low battery", interval=60)
    assert not op.notify("battery", "Low battery", interval=60)
    clock.return_value = 1061
    assert op.notify("battery", "Low battery", interval=60)
    assert send.call_count == 2
    assert send.call_args.args[0][-2:] == ["Strap", "Low battery"]


def test_failed_notification_is_retryable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(op, "notify", _NOTIFY)
    monkeypatch.setattr(op.subprocess, "run", Mock(side_effect=FileNotFoundError))
    assert not op.notify("stale", "No sync")
    assert not (op.state_home() / "notifications.json").exists()


def test_lock_excludes_other_collectors() -> None:
    with op.collection_lock(), pytest.raises(BlockingIOError), op.collection_lock():
        pytest.fail("second collection acquired the lock")
    with op.collection_lock():
        pass


def test_proximity_return_staleness_and_backoff() -> None:
    p = Proximity()
    assert p.due(True, 999, 1000)
    p.finished(True, 1000)
    assert not p.due(True, 1000, 1100)
    assert p.due(True, 1000, 2801)
    assert not p.due(False, 1000, 1100)
    assert p.due(True, 1000, 1200)
    p.finished(False, 1200)
    assert not p.due(True, None, 1201)
    assert p.due(True, None, 1321)


def test_status_reports_unavailable_without_inventing_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(op, "systemctl", Mock(side_effect=RuntimeError))
    conn = connect(tmp_path / "synthetic.db")
    try:
        status = op.collection_status(conn)
    finally:
        conn.close()
    assert status["last_success_at"] is None
    assert status["battery_pct"] is None
    assert status["next_sync"] is None
    assert status["backlog_pages"] is None
    assert status["coverage_utc"] == []


def test_setup_rejects_bad_values_before_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    control = Mock()
    monkeypatch.setattr(op, "systemctl", control)
    assert main(["setup", "--address", "invalid"]) == 1
    assert main(["setup", "--address", "AA:BB:CC:DD:EE:FF", "--live-start", "29:00"]) == 1
    assert not control.called
    assert not (op.config_home() / "pulso/config.json").exists()


@pytest.mark.parametrize("background", [False, True])
@pytest.mark.parametrize("overdue", [False, True])
def test_configured_sync_uses_ack_and_recomputes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    background: bool,
    overdue: bool,
) -> None:
    from unittest.mock import AsyncMock

    from bleak import BleakScanner

    from pulso import ble
    from pulso.store import get_or_create_device
    from tests import synth
    from tests.test_ble_engine import TOKEN_A, FakeStrap, chunk, complete

    path = tmp_path / "synthetic.db"
    if overdue:
        conn = connect(path)
        try:
            device = get_or_create_device(conn, "ble:AA:BB:CC:DD:EE:FF")
            conn.execute(
                "INSERT INTO sync_attempts(device_id, started_ms, finished_ms, outcome) "
                "VALUES (?, 1, 2, 'complete')",
                (device,),
            )
        finally:
            conn.close()
    op.atomic_json(
        op.config_home() / "pulso/config.json",
        {
            "address": "AA:BB:CC:DD:EE:FF",
            "name": "Test strap",
        },
    )
    monkeypatch.setattr(BleakScanner, "find_device_by_address", AsyncMock(return_value=object()))
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX), [complete()]], path)
    monkeypatch.setattr(ble, "BleakTransport", lambda _: strap)
    send = Mock(return_value=False)
    monkeypatch.setattr(op, "notify", send)
    monkeypatch.setattr(op, "systemctl", Mock(side_effect=RuntimeError))
    args = ["--db", str(path), "sync", "--idle", "1", "--max", "2"]
    if background:
        args.append("--background")
    assert main(args) == 0
    assert any(call.args[0] == "end" for call in send.call_args_list) is (
        not background and not overdue
    )
    assert sum(call.args[0] == "sync-caught-up" for call in send.call_args_list) == int(overdue)
    assert 23 in strap.commands()
    assert json.loads((op.state_home() / "last-sync.json").read_text())["observed_at"] > 0


def test_missing_complete_sync_does_not_invent_an_age(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    import time

    path = op.config_home() / "pulso/config.json"
    op.atomic_json(path, {"address": "AA:BB:CC:DD:EE:FF", "name": "Test strap"})
    old = time.time() - 90000
    os.utime(path, (old, old))
    send = Mock(return_value=True)
    monkeypatch.setattr(op, "notify", send)
    conn = connect(tmp_path / "synthetic.db")
    try:
        op.check_notifications(conn)
    finally:
        conn.close()
    send.assert_not_called()


def test_passive_watcher_uses_valid_patterns(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    from unittest.mock import AsyncMock

    from pulso.ble.watch import visible

    discover = AsyncMock(return_value=[SimpleNamespace(address="AA:BB:CC:DD:EE:FF")])
    monkeypatch.setattr("pulso.ble.watch.BleakScanner.discover", discover)
    assert asyncio.run(visible("aa:bb:cc:dd:ee:ff"))
    options = discover.call_args.kwargs
    assert options["scanning_mode"] == "passive"
    assert all(len(pattern[2]) > 0 for pattern in options["bluez"]["or_patterns"])


def test_units_use_home_specifier_for_user_installs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(op.shutil, "which", lambda _name: str(op.Path.home() / ".local/bin/pulso"))
    units = op.render_units(op.Settings(live_start=None, live_duration=3600))
    assert "ExecStart=%h/.local/bin/pulso watch" in units["pulso-watch.service"]
