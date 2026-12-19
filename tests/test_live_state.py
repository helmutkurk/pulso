"""Watcher state transitions, preemptible lock and live API with synthetic data only."""

import asyncio
import json
import os
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pulso.api import create_app, live
from pulso.ble import watch
from pulso.ble.transport import HR_MEASUREMENT_UUID
from pulso.operations import (
    Settings,
    atomic_json,
    collection_lock,
    config_home,
    fresh,
    live_path,
    live_stream_lock,
    live_wanted_path,
    live_yield_path,
    state_home,
    touch,
)
from pulso.store import connect, get_or_create_device

ADDRESS = "AA:BB:CC:DD:EE:FF"


class FakeStrap:
    """Notifies one synthetic heart-rate measurement every 20 ms while connected."""

    def __init__(self) -> None:
        self.is_connected = False
        self.writes: list[bytes] = []
        self._feed: asyncio.Task[None] | None = None

    async def connect(self, on_disconnect: Callable[[], None]) -> None:
        self.is_connected = True

    def has_characteristic(self, uuid: str) -> bool:
        return uuid == HR_MEASUREMENT_UUID

    async def start_notify(self, uuid: str, callback: Callable[[bytes], None]) -> None:
        async def feed() -> None:
            while True:
                await asyncio.sleep(0.02)
                callback(bytes([16, 61]) + (990).to_bytes(2, "little"))

        self._feed = asyncio.create_task(feed())

    async def _write(self, uuid: str, data: bytes) -> None:
        self.writes.append(data)

    async def disconnect(self) -> None:
        self.is_connected = False
        if self._feed:
            self._feed.cancel()


class FakeSync:
    """A sync subprocess that records one attempt and reports progress."""

    def __init__(self, db: Path, outcome: str | None, code: int) -> None:
        self.returncode: int | None = None
        self._code = code
        self.stdout = asyncio.StreamReader()
        self.stdout.feed_data(b"chunks 2; new history 0.10 h; page backlog 7\n")
        self.stdout.feed_eof()
        if outcome:
            conn = connect(db)
            device = get_or_create_device(conn, f"ble:{ADDRESS}")
            now = time.time_ns() // 1_000_000
            conn.execute(
                "INSERT INTO sync_attempts(device_id,started_ms,finished_ms,outcome)"
                " VALUES (?,?,?,?)",
                (device, now, None if outcome == "running" else now, outcome),
            )
            conn.close()

    async def wait(self) -> int:
        self.returncode = self._code
        return self._code


@pytest.fixture
def db(tmp_path: Path) -> Path:
    atomic_json(config_home() / "pulso/config.json", {"address": ADDRESS, "name": "Test strap"})
    path = tmp_path / "watch.db"
    connect(path).close()
    return path


class Rig:
    def __init__(self, db: Path, outcome: str | None = "complete", code: int = 0) -> None:
        self.present = True
        self.outcome, self.code = outcome, code
        self.syncs = 0
        self.straps: list[FakeStrap] = []
        self.published: list[dict[str, object]] = []

        async def scan(address: str) -> bool:
            return self.present

        async def spawn(path: Path) -> asyncio.subprocess.Process:
            self.syncs += 1
            return FakeSync(path, self.outcome, self.code)  # type: ignore[return-value]

        def transport(address: str) -> FakeStrap:
            self.straps.append(FakeStrap())
            return self.straps[-1]

        self.watcher = watch.Watcher(db, scan=scan, spawn=spawn, transport=transport)
        publish = self.watcher.live.publish

        def record() -> None:
            publish()
            self.published.append(json.loads(live_path().read_text()))

        self.watcher.live.publish = record  # type: ignore[method-assign]

    def state(self) -> dict[str, object]:
        data: dict[str, object] = json.loads(live_path().read_text())
        return data


def test_away_then_present_syncs_once_and_reports_it(db: Path) -> None:
    rig = Rig(db)
    rig.present = False

    async def run() -> None:
        assert await rig.watcher.run_once() == 60
        assert rig.state()["phase"] == "away" and rig.state()["next_sync_ms"] is None
        rig.present = True
        await rig.watcher.run_once()

    asyncio.run(run())
    state = rig.state()
    assert rig.syncs == 1
    assert state["phase"] == "visible" and state["last_sync_outcome"] == "complete"
    assert state["device_name"] == "Test strap" and state["sync"] is None
    assert isinstance(state["next_sync_ms"], int) and state["failures"] == 0
    progress = [p for p in rig.published if p["sync"]]
    assert progress[0]["phase"] == "syncing"
    assert progress[0]["sync"] == {"chunks": 2, "backlog_pages": 7}


@pytest.mark.parametrize(
    ("outcome", "code", "expected"),
    [("idle", 1, "idle"), ("running", -9, "interrupted"), (None, 1, "failed")],
)
def test_failed_or_interrupted_sync_is_reported_truthfully(
    db: Path, outcome: str | None, code: int, expected: str
) -> None:
    rig = Rig(db, outcome, code)
    asyncio.run(rig.watcher.run_once())
    state = rig.state()
    assert state["phase"] == "visible" and state["last_sync_outcome"] == expected
    assert state["failures"] == 1 and state["message"]
    assert state["next_sync_ms"] > time.time() * 1000  # type: ignore[operator]


def test_skipped_sync_is_not_a_failure(db: Path) -> None:
    rig = Rig(db, None, 0)
    asyncio.run(rig.watcher.run_once())
    assert rig.state()["failures"] == 0 and rig.state()["last_sync_outcome"] is None


def test_reappearing_after_being_away_resets_the_backoff(db: Path) -> None:
    rig = Rig(db, "idle", 1)

    async def run() -> None:
        await rig.watcher.run_once()
        rig.present = False
        await rig.watcher.run_once()
        await rig.watcher.run_once()
        rig.present = True
        rig.outcome, rig.code = "complete", 0
        await rig.watcher.run_once()

    asyncio.run(run())
    assert rig.syncs == 2 and rig.state()["failures"] == 0


def test_transient_errors_do_not_kill_the_watcher(db: Path) -> None:
    rig = Rig(db)
    conn = sqlite3.connect(db)
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    conn.execute("PRAGMA user_version = 999")
    conn.close()
    assert asyncio.run(rig.watcher.run_once()) == 60
    assert rig.state()["phase"] == "error"
    assert "newer than this Pulso" in str(rig.state()["message"])
    conn = sqlite3.connect(db)
    conn.execute(f"PRAGMA user_version = {version}")
    conn.close()
    rig.watcher.proximity.retry_at = 0
    asyncio.run(rig.watcher.run_once())
    assert rig.state()["phase"] == "visible" and rig.syncs == 1


async def _until(condition: Callable[[], bool]) -> None:
    async with asyncio.timeout(10):
        while not condition():
            await asyncio.sleep(0.02)


@pytest.mark.parametrize("stop", ["heartbeat", "yield", "sync_due"])
def test_live_stream_publishes_hr_and_stops_cleanly(db: Path, stop: str) -> None:
    rig = Rig(db)

    async def run() -> None:
        await rig.watcher.run_once()  # first sync; the next one is 30 minutes away
        touch(live_wanted_path())
        step = asyncio.create_task(rig.watcher.run_once())
        await _until(lambda: any(p["hr_bpm"] == 61 for p in rig.published))
        with pytest.raises(BlockingIOError), live_stream_lock():
            pass
        if stop == "heartbeat":
            old = time.time() - 91
            os.utime(live_wanted_path(), (old, old))
        elif stop == "yield":
            touch(live_yield_path())
        else:
            rig.watcher.proximity.away = True
            rig.watcher.proximity.retry_at = 0
        assert await step == 2

    asyncio.run(run())
    live_states = [p for p in rig.published if p["phase"] == "live"]
    assert live_states[-1]["rr_ms"] and set(live_states[-1]["rr_ms"]) == {990}  # type: ignore[call-overload]
    assert rig.state()["phase"] == "visible" and rig.state()["hr_bpm"] is None
    strap = rig.straps[0]
    assert not strap.is_connected and len(strap.writes) == 3  # hello, HR on, HR off
    with collection_lock():
        pass
    conn = connect(db)
    assert conn.execute("SELECT COUNT(*) FROM live_notifications").fetchone()[0] > 0
    conn.close()


def test_collection_lock_preempts_only_the_live_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    with collection_lock(), pytest.raises(BlockingIOError), collection_lock():
        pass
    assert not fresh(live_yield_path(), 60)
    monkeypatch.setattr("pulso.operations._PREEMPT_WAIT_S", 0.1)
    with live_stream_lock(), pytest.raises(BlockingIOError), collection_lock():
        pass
    assert fresh(live_yield_path(), 60)


def test_unconfigured_watcher_still_exits(tmp_path: Path) -> None:
    atomic_json(config_home() / "pulso/config.json", {"address": None})
    assert Settings().address is None
    with pytest.raises(watch.NotConfigured):
        asyncio.run(watch.Watcher(tmp_path / "x.db").run_once())


def publish(**values: object) -> None:
    data = {"schema": 1, "updated_ms": int(time.time() * 1000), "phase": "live", "hr_bpm": 60}
    atomic_json(live_path(), {**data, **values})


def test_status_fresh_stale_and_absent(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path / "api.db"), base_url="http://127.0.0.1")
    absent = client.get("/api/live/status").json()
    assert absent["phase"] == "watcher_off" and absent["stale"] and absent["message"]
    publish()
    assert state_home().joinpath("live.json").stat().st_mode & 0o777 == 0o600
    assert sorted(p.name for p in state_home().iterdir()) == ["live.json"]
    current = client.get("/api/live/status").json()
    assert current["phase"] == "live" and current["hr_bpm"] == 60 and not current["stale"]
    assert not live_wanted_path().exists()  # status alone never asks for live data
    publish(updated_ms=int(time.time() * 1000) - 121_000, last_sync_outcome="complete")
    old = client.get("/api/live/status").json()
    assert old["phase"] == "watcher_off" and old["hr_bpm"] is None
    assert old["last_sync_outcome"] == "complete"
    live_path().write_text("not json")
    assert client.get("/api/live/status").json()["phase"] == "watcher_off"
    refused = client.get("/api/live/stream", headers={"sec-fetch-site": "cross-site"})
    assert refused.status_code == 400


def test_stream_first_event_renews_the_heartbeat() -> None:
    publish()

    async def connected() -> bool:
        return False

    async def first() -> str:
        stream = live.events(connected, interval=0)
        try:
            return await anext(stream)
        finally:
            await stream.aclose()  # type: ignore[attr-defined]

    event = asyncio.run(first())
    assert event.startswith("data: ") and event.endswith("\n\n")
    assert json.loads(event[6:])["hr_bpm"] == 60
    assert fresh(live_wanted_path(), 90)


@pytest.mark.parametrize(
    "bad",
    [
        {"sync": {}},
        {"sync": {"chunks": 1}},
        {"rr_ms": None},
        {"rr_ms": ["bad"]},
        {"sync": {"chunks": None}},
        {"phase": "unknown"},
        {"updated_ms": float("nan")},
        {"updated_ms": True},
        {"updated_ms": 10**500},
        {"hr_bpm": {}},
        {"updated_ms": float("inf")},
    ],
)
def test_malformed_snapshot_is_unavailable(bad: dict[str, object]) -> None:
    publish(**bad)
    assert live.status()["phase"] == "watcher_off"
    assert live.status()["rr_ms"] == []


def test_foreign_same_site_stream_cannot_request_live(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path / "api.db"), base_url="http://127.0.0.1")
    response = client.get(
        "/api/live/stream",
        headers={
            "origin": "http://127.0.0.1:9999",
            "sec-fetch-site": "same-site",
        },
    )
    assert response.status_code == 400
    assert not live_wanted_path().exists()


def test_same_site_embed_cannot_request_live(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path / "api.db"), base_url="http://127.0.0.1")
    response = client.get("/api/live/stream", headers={"sec-fetch-site": "same-site"})
    assert response.status_code == 400
    assert not live_wanted_path().exists()
