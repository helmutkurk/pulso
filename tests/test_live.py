"""Synthetic standard notifications only; no hardware access."""

import asyncio
import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from pulso import pipeline
from pulso.analytics import hrv
from pulso.ble.live import capture_live
from pulso.ble.transport import DATA_UUID, HR_MEASUREMENT_UUID
from pulso.protocol import build_frame, parse_frame
from pulso.protocol.heart_rate import parse_heart_rate, parse_realtime_data
from pulso.store import connect, get_or_create_device
from pulso.store.live import LiveRecorder
from tests.rr_synth import quiet_signals
from tests.synth_db import add_seconds, at, set_profile


def measurement(ticks: tuple[int, ...] = (1000,)) -> bytes:
    return bytes([16, 60]) + b"".join(t.to_bytes(2, "little") for t in ticks)


@pytest.fixture
def store(tmp_path: Path) -> sqlite3.Connection:
    conn = connect(tmp_path / "live.db")
    get_or_create_device(conn, "synthetic")
    return conn


def test_standard_flags_units_and_equal_beats() -> None:
    parsed = parse_heart_rate(bytes([31, 44, 1, 9, 0, 0, 4, 0, 4]))
    assert parsed.hr == 300 and parsed.contact is True
    assert parsed.rr_ms == (1024, 1024)
    assert parse_heart_rate(bytes([4, 60])).contact is False
    assert parse_heart_rate(bytes([0, 60])).rr_ms == ()
    assert parse_heart_rate(measurement((1000,))).rr_ms == (1000,)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xe0\x3c",
        b"\x01\x3c",
        b"\x10\x3c",
        b"\x10\x3c\x01",
        b"\x08\x3c\x01",
        b"\x00\x3c\x00\x04",
    ],
)
def test_malformed_rejected(data: bytes) -> None:
    with pytest.raises(ValueError):
        parse_heart_rate(data)


def fill(
    recorder: LiveRecorder, utc: float = 1709568000, count: int = 601, *, varying: bool = False
) -> None:
    for i in range(count):
        ticks = (976 if i % 2 else 1023) if varying else 1000
        recorder.record(measurement((ticks,)), utc + i, float(i), i + 1)


def test_continuity_and_provenance(store: sqlite3.Connection) -> None:
    recorder = LiveRecorder(store, 1)
    fill(recorder)
    assert store.execute("SELECT passed FROM live_runs").fetchone()[0] == 1
    assert store.execute("SELECT COUNT(*) FROM rr").fetchone()[0] == 0
    assert store.execute("SELECT DISTINCT provenance FROM live_rr").fetchone()[0] == "live"
    series = pipeline.load_live_rr(store, 1709568000, 1709568601)
    assert series.size == 600 and series.order_verified
    np.testing.assert_array_equal(series.beat_end_s, np.arange(1, 601))
    recorder.record(measurement(), 1709568610, 610, 602)
    assert store.execute("SELECT COUNT(*) FROM live_runs").fetchone()[0] == 2
    assert (
        store.execute("SELECT end_reason FROM live_runs WHERE id=1").fetchone()[0]
        == "notification_gap"
    )


@pytest.mark.parametrize(
    "failure", ["missing", "sequence", "clock", "contact", "zero", "drift", "duplicate"]
)
def test_gaps_break_runs(store: sqlite3.Connection, failure: str) -> None:
    recorder = LiveRecorder(store, 1)
    recorder.record(measurement(), 1000, 0, 1)
    if failure == "drift":
        for i in range(1, 20):
            recorder.record(measurement((700,)), 1000 + i, float(i), i + 1)
    else:
        raw = {
            "missing": bytes([0, 60]),
            "contact": bytes([20, 60, 0, 4]),
            "zero": measurement((0,)),
        }.get(failure, measurement())
        recorder.record(
            raw,
            1005 if failure == "clock" else 1001,
            0 if failure == "duplicate" else 1,
            3 if failure == "sequence" else 2,
        )
    row = store.execute("SELECT end_reason,passed FROM live_runs WHERE id=1").fetchone()
    assert row[0] is not None and row[1] == 0


def test_hrv_never_joins_two_valid_runs(store: sqlite3.Connection) -> None:
    recorder = LiveRecorder(store, 1)
    fill(recorder)
    recorder.break_run("disconnect")
    # Second run begins half a second after the first; a near gap still cannot join runs.
    second = LiveRecorder(store, 1)
    fill(second, 1709568600.5)
    series = pipeline.load_live_rr(store, 1709568000, 1709569300)
    hr, angle, worn = quiet_signals(1300)
    mask = hrv.rr_artifact_mask(series, 30)
    gate, metrics = hrv.hrv_window_metrics(series, mask, 450, hr, angle, worn)
    assert not gate.passed and "rr_window_crosses_runs" in gate.reasons
    assert metrics["rmssd"].value is None
    gate, metrics = hrv.hrv_window_metrics(series, mask, 1, hr, angle, worn)
    assert gate.passed and metrics["rmssd"].value == 0


def test_history_capability_override_cannot_enable_production_hrv(
    store: sqlite3.Connection,
) -> None:
    set_profile(store)
    start = at("2024-03-04", "22:00")
    add_seconds(store, start, at("2024-03-05", "08:00"), hr=55, moving=False, rr=False)
    result = pipeline.compute_day(
        store,
        date(2024, 3, 5),
        capabilities=pipeline.Capabilities(rr_order_verified=True),
        now=at("2024-03-06", "12:00"),
    )
    assert result.summary["metrics"]["rmssd"]["value"] is None
    assert result.summary["metrics"]["rmssd"]["quality"] == "insufficient"
    recorder = LiveRecorder(store, 1)
    fill(recorder, start, count=36001, varying=True)
    result = pipeline.compute_day(store, date(2024, 3, 5), now=at("2024-03-06", "12:00"))
    assert result.summary["metrics"]["rmssd"]["value"] == pytest.approx(47)
    assert result.summary["metrics"]["ln_rmssd"]["value"] == pytest.approx(np.log(47))
    assert result.summary["metrics"]["rmssd"]["evidence"] == "experimental"  # live fallback


class FakeTransport:
    def __init__(self, disconnect: bool = False) -> None:
        self.is_connected = False
        self.writes: list[bytes] = []
        self.callback: Callable[[bytes], None] | None = None
        self.on_disconnect: Callable[[], None] = lambda: None
        self.drop = disconnect
        self.sampled = asyncio.Event()

    async def connect(self, on_disconnect: Callable[[], None]) -> None:
        self.is_connected = True
        self.on_disconnect = on_disconnect

    def has_characteristic(self, uuid: str) -> bool:
        return uuid == HR_MEASUREMENT_UUID

    async def start_notify(self, uuid: str, callback: Callable[[bytes], None]) -> None:
        assert uuid == HR_MEASUREMENT_UUID
        self.callback = callback

    async def _write(self, uuid: str, data: bytes) -> None:
        self.writes.append(data)
        if parse_frame(data).inner[2:4] == b"\x03\x01":
            assert self.callback
            self.callback(measurement())
            self.sampled.set()
            if self.drop:
                self.on_disconnect()

    async def disconnect(self) -> None:
        self.is_connected = False


def test_live_transport_only_writes_command_three_and_disables(store: sqlite3.Connection) -> None:
    fake = FakeTransport()
    assert asyncio.run(capture_live(lambda: fake, store, 1, 0.02)) == 1
    assert [parse_frame(w).inner[2:4] for w in fake.writes] == [
        b"\x91\x01",
        b"\x03\x01",
        b"\x03\x00",
    ]


def test_cancel_disables(store: sqlite3.Connection) -> None:
    fake = FakeTransport()

    async def run() -> None:
        task = asyncio.create_task(capture_live(lambda: fake, store, 1, 100))
        await asyncio.wait_for(fake.sampled.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(run())
    assert parse_frame(fake.writes[-1]).inner[2:4] == b"\x03\x00"


def test_reconnect_is_bounded(store: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[FakeTransport] = []

    def factory() -> FakeTransport:
        fake = FakeTransport(disconnect=True)
        created.append(fake)
        return fake

    async def no_delay(seconds: float) -> None:
        pass

    monkeypatch.setattr("pulso.ble.live.asyncio.sleep", no_delay)
    with pytest.raises(ConnectionError, match="budget exhausted"):
        asyncio.run(capture_live(factory, store, 1, 100))
    assert len(created) == 4
    assert (
        store.execute("SELECT COUNT(DISTINCT session) FROM live_notifications").fetchone()[0] == 4
    )
    assert all(parse_frame(w).inner[2] in (3, 145) for f in created for w in f.writes)


def test_live_only_availability_and_incremental_days(
    store: sqlite3.Connection,
) -> None:
    set_profile(store)
    stamp = at("2024-03-04", "23:58")
    recorder = LiveRecorder(store, 1)
    fill(recorder, stamp)
    days = pipeline.recompute(store, now=at("2024-03-06", "12:00"))
    assert days == ["2024-03-04", "2024-03-05"]
    assert pipeline.recompute(store, now=at("2024-03-06", "12:00")) == []
    summary = pipeline.compute_day(store, date(2024, 3, 5), now=at("2024-03-06", "12:00"))
    assert summary.summary["metrics"]["rmssd"]["value"] is None
    assert summary.summary["metrics"]["rmssd"]["quality"] != "unsupported"
    signals = pipeline.load_signals(store, stamp, stamp + 60)
    assert np.all(signals.hr == 60) and np.isnan(signals.xyz).all()


def test_live_rows_are_deleted_with_device_for_privacy(store: sqlite3.Connection) -> None:
    fill(LiveRecorder(store, 1), count=3)
    store.execute("DELETE FROM devices")
    for table in ("live_rr", "live_notifications", "live_runs"):
        assert store.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_short_run_and_partial_window_are_rejected(store: sqlite3.Connection) -> None:
    recorder = LiveRecorder(store, 1)
    fill(recorder, count=300)
    assert not pipeline.load_live_rr(store, 1709568000, 1709568601).order_verified
    recorder.record(measurement(), 1709568300, 300, 301)
    series = pipeline.load_live_rr(store, 1709568000 - 20, 1709568601)
    hr, angle, worn = quiet_signals(650)
    mask = hrv.rr_artifact_mask(series, 30)
    gate = hrv.window_gate(series, mask, 0, hr, angle, worn)
    assert not gate.passed and "rr_window_outside_live_run" in gate.reasons


def test_live_cli_rejects_bad_args_before_transport() -> None:
    from pulso.cli import main

    for args in (("--duration", "nan"), ("--duration", "-1"), ("--until", "99:99"), ()):
        assert main(["live", "--address", "AA:BB:CC:DD:EE:FF", *args]) == 2


def test_migration_preserves_history_and_marks_provenance() -> None:
    from pulso.store.db import migrate
    from pulso.store.migrations import MIGRATIONS

    conn = sqlite3.connect(":memory:", isolation_level=None)
    for migration in MIGRATIONS[:3]:
        conn.executescript(migration)
    conn.execute("PRAGMA user_version=3")
    conn.execute("INSERT INTO devices(id,label) VALUES (1,'synthetic')")
    conn.execute("INSERT INTO rr VALUES(1,1709568000,0,1024,1000)")
    migrate(conn)
    # migration 9: WHOOP 5.0 words are milliseconds, rewritten from the raw word
    assert conn.execute("SELECT rr_ms,provenance FROM rr").fetchone() == (1024, "history")
    assert conn.execute("SELECT COUNT(*) FROM live_rr").fetchone()[0] == 0
    migrate(conn)  # idempotent reopen


def realtime_frame(hr: int = 60, rr: tuple[int, ...] = (1000,), count: int | None = None) -> bytes:
    slots = b"".join(w.to_bytes(2, "little") for w in (*rr, 0, 0, 0, 0)[:4])
    head = bytes([40, 2]) + (1709568000).to_bytes(4, "little") + bytes(2)
    return build_frame(head + bytes([hr, len(rr) if count is None else count]) + slots + b"\x01")


def test_realtime_record_layout() -> None:
    parsed = parse_realtime_data(parse_frame(realtime_frame(72, (810, 840))))
    assert (parsed.hr, parsed.rr_ms, parsed.contact) == (72, (810, 840), None)
    assert parse_realtime_data(parse_frame(realtime_frame(rr=()))).rr_ms == ()


@pytest.mark.parametrize(
    "frame",
    [
        realtime_frame(count=5),
        build_frame(bytes([40, 0, 0, 0])),
        build_frame(bytes([47]) + bytes(15)),
    ],
)
def test_realtime_record_rejected(frame: bytes) -> None:
    with pytest.raises(ValueError):
        parse_realtime_data(parse_frame(frame))


class CustomTransport(FakeTransport):
    """Delivers frames on the data channel after the enable command."""

    def __init__(self, frames: tuple[bytes, ...], standard: tuple[bytes, ...] = ()) -> None:
        super().__init__()
        self.frames, self.standard = frames, standard
        self.callbacks: dict[str, Callable[[bytes], None]] = {}

    def has_characteristic(self, uuid: str) -> bool:
        return uuid in (DATA_UUID, HR_MEASUREMENT_UUID)

    async def start_notify(self, uuid: str, callback: Callable[[bytes], None]) -> None:
        self.callbacks[uuid] = callback

    async def _write(self, uuid: str, data: bytes) -> None:
        self.writes.append(data)
        if parse_frame(data).inner[2:4] != b"\x03\x01":
            return
        for frame in self.frames:
            self.callbacks[DATA_UUID](frame[:7])  # notifications may split a frame
            self.callbacks[DATA_UUID](frame[7:])
        for payload in self.standard:
            self.callbacks[HR_MEASUREMENT_UUID](payload)


def test_realtime_frames_are_stored_as_live_rr(
    store: sqlite3.Connection, caplog: pytest.LogCaptureFixture
) -> None:
    fake = CustomTransport((realtime_frame(61, (990,)), realtime_frame(61, (991, 992))))
    caplog.set_level("INFO")
    assert asyncio.run(capture_live(lambda: fake, store, 1, 0.02, verbose=True)) == 2
    rows = store.execute("SELECT raw_ticks,provenance FROM live_rr ORDER BY rowid").fetchall()
    assert [tuple(r) for r in rows] == [(990, "live"), (991, "live"), (992, "live")]
    assert "0005 type 40: 2" in caplog.text and "990" not in caplog.text


def test_standard_with_rr_replaces_realtime_without_double_counting(
    store: sqlite3.Connection,
) -> None:
    fake = CustomTransport((realtime_frame(),), (measurement((995,)), measurement((996,))))
    assert asyncio.run(capture_live(lambda: fake, store, 1, 0.02)) == 3
    fake = CustomTransport((), (measurement((997,)),))
    fake.frames = (realtime_frame(60, (998,)),)
    fake.standard = (bytes([0, 60]),)  # HR only: ignored while type 40 delivers
    assert asyncio.run(capture_live(lambda: fake, store, 1, 0.02)) == 1


def test_no_data_returns_zero_and_cli_exits_nonzero(
    store: sqlite3.Connection, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pulso.cli import main

    off_wrist = CustomTransport((realtime_frame(0, ()),))
    assert asyncio.run(capture_live(lambda: off_wrist, store, 1, 0.02)) == 0
    monkeypatch.setattr("pulso.ble.BleakTransport", lambda address: CustomTransport(()))
    args = ["--db", str(tmp_path / "cli.db"), "live", "--address", "AA:BB:CC:DD:EE:FF"]
    assert main([*args, "--duration", "0.02"]) == 1
