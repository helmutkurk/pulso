"""Sync engine against an in-memory fake strap replaying synthetic frames. No hardware."""

import asyncio
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import suppress
from pathlib import Path

import pytest

from pulso.ble import Outcome, SyncConfig, SyncEngine, SyncResult
from pulso.ble.engine import parse_hr_measurement, range_backlog
from pulso.ble.transport import (
    COMMAND_RESPONSE_UUID,
    COMMAND_UUID,
    DATA_UUID,
    DIAGNOSTIC_UUID,
    EVENTS_UUID,
    HR_MEASUREMENT_UUID,
)
from pulso.protocol import build_frame, parse_frame
from pulso.store import connect, get_or_create_device
from tests import synth

TOKEN_A = bytes.fromhex("3412000002000000")
TOKEN_B = bytes.fromhex("3512000002000000")
MTU_PAYLOAD = 20


def chunk(token: bytes, unix: int, start: bool = True) -> list[bytes]:
    frames = [synth.metadata_start()] if start else []
    frames += [synth.v18(unix=unix + i, index=unix + i) for i in range(3)]
    frames.append(synth.metadata_end(token))
    return frames


def complete() -> bytes:
    return build_frame(bytes([49, 3, 3]), synth.INCOMING)


class FakeStrap:
    """Implements the Transport protocol. Serves one scripted chunk per request/ACK."""

    def __init__(
        self,
        chunks: list[list[bytes]],
        db: Path,
        disconnect_after_first_chunk: bool = False,
        corrupt_first_chunk: bool = False,
        complete_when_exhausted: bool = True,
    ) -> None:
        self.chunks = chunks
        self.db = db
        self.disconnect_after_first_chunk = disconnect_after_first_chunk
        self.corrupt_first_chunk = corrupt_first_chunk
        self.complete_when_exhausted = complete_when_exhausted
        self.writes: list[tuple[int, bytes, int]] = []  # (command, frame, raw_frames at write)
        self.connected = False
        self.callbacks: dict[str, Callable[[bytes], None]] = {}
        self.on_disconnect: Callable[[], None] = lambda: None
        self.served = 0

    @property
    def is_connected(self) -> bool:
        return self.connected

    async def connect(self, on_disconnect: Callable[[], None]) -> None:
        self.connected = True
        self.on_disconnect = on_disconnect

    def has_characteristic(self, uuid: str) -> bool:
        return uuid in (COMMAND_RESPONSE_UUID, EVENTS_UUID, DATA_UUID, HR_MEASUREMENT_UUID)

    async def start_notify(self, uuid: str, callback: Callable[[bytes], None]) -> None:
        self.callbacks[uuid] = callback

    async def disconnect(self) -> None:
        self.connected = False

    def _committed_frames(self) -> int:
        other = sqlite3.connect(self.db)
        try:
            return int(
                other.execute("SELECT COUNT(*) FROM raw_frames WHERE packet_type != 36").fetchone()[
                    0
                ]
            )
        finally:
            other.close()

    def _send(self, uuid: str, frames: list[bytes]) -> None:
        stream = b"".join(frames)
        for i in range(0, len(stream), MTU_PAYLOAD):  # fragmented like a small ATT MTU
            self.callbacks[uuid](stream[i : i + MTU_PAYLOAD])

    def _serve_next(self) -> None:
        if self.served >= len(self.chunks):
            if self.complete_when_exhausted:
                self._send(DATA_UUID, [complete()])
            return
        frames = list(self.chunks[self.served])
        if self.corrupt_first_chunk and self.served == 0:
            bad = bytearray(frames[1])
            bad[30] ^= 0xFF
            frames[1] = bytes(bad)
        self.served += 1
        self._send(DATA_UUID, frames)
        if self.disconnect_after_first_chunk and self.served == 1:
            self.disconnect_after_first_chunk = False
            self.connected = False
            self.served = 0  # strap replays the unacknowledged chunk on reconnect
            self.on_disconnect()

    async def _write(self, uuid: str, data: bytes) -> None:
        assert uuid == COMMAND_UUID
        inner = parse_frame(data).inner
        seq, command = inner[1], inner[2]
        self.writes.append((command, data, self._committed_frames()))
        if command == 23:
            self._serve_next()
            return
        body = b""
        if command == 34:
            body = bytearray(65)
            body[0] = 1
            body[9:13] = (10).to_bytes(4, "little")
            body[13:17] = (990).to_bytes(4, "little")
            body[21:25] = (1000).to_bytes(4, "little")
            body = bytes(body)
        self.callbacks[COMMAND_RESPONSE_UUID](synth.response(command, seq, 2))
        self.callbacks[COMMAND_RESPONSE_UUID](synth.response(command, seq, 1, body))
        if command == 3 and inner[3] == 0:
            self.callbacks[HR_MEASUREMENT_UUID](bytes([0, 61]))
        if command == 22:
            self._serve_next()

    def commands(self) -> list[int]:
        return [c for c, _, _ in self.writes]


def run_sync(
    strap: FakeStrap, conn: sqlite3.Connection, **overrides: float | bool | int
) -> SyncResult:
    config = SyncConfig(
        **{
            "no_ack": False,  # These offload tests explicitly exercise acknowledged sync.
            "idle_s": 0.4,
            "max_s": 10.0,
            "response_timeout_s": 0.5,
            "reconnect_backoff_s": 0.0,
            **overrides,
        }  # type: ignore[arg-type]
    )
    device_id = get_or_create_device(conn, "synthetic-a")
    engine = SyncEngine(lambda: strap, conn, device_id, config)
    return asyncio.run(engine.run())


@pytest.fixture
def db(tmp_path: Path) -> Iterator[tuple[Path, sqlite3.Connection]]:
    path = tmp_path / "pulso.db"
    conn = connect(path)
    yield path, conn
    conn.close()


def count(conn: sqlite3.Connection, table: str) -> int:
    where = " WHERE packet_type != 36" if table == "raw_frames" else ""
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}{where}").fetchone()[0])


def test_full_sync_commits_before_each_ack_and_detects_completion(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    path, conn = db
    strap = FakeStrap(
        [chunk(TOKEN_A, synth.UNIX), chunk(TOKEN_B, synth.UNIX + 10, start=False)], path
    )
    result = run_sync(strap, conn)
    assert result.outcome == Outcome.COMPLETE
    assert strap.commands()[:5] == [145, 3, 63, 34, 22]
    assert strap.commands()[-1] == 3  # realtime HR restored on exit
    acks = [(frame, committed) for c, frame, committed in strap.writes if c == 23]
    assert [parse_frame(f).inner[4:12] for f, _ in acks] == [TOKEN_A, TOKEN_B]
    # At the moment of each ACK write, its whole chunk was already durable.
    assert [committed for _, committed in acks] == [5, 9]
    assert result.chunks_acked == 2
    assert count(conn, "hr_1hz") == 6
    assert conn.execute("SELECT end_data FROM sync_state").fetchone()[0] == TOKEN_B
    assert result.page_backlog == 20
    assert result.last_hr == 61


def test_ack_payload_is_exact(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path)
    run_sync(strap, conn)
    ack = next(frame for c, frame, _ in strap.writes if c == 23)
    inner = parse_frame(ack).inner
    assert len(ack) == 24 and inner[3:12] == b"\x01" + TOKEN_A


def test_no_ack_on_commit_failure(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    conn.execute(
        "CREATE TEMP TRIGGER fail_state BEFORE INSERT ON sync_state"
        " BEGIN SELECT RAISE(ABORT, 'disk full'); END"
    )
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn)
    assert result.outcome == Outcome.STORAGE_FAILURE
    assert 23 not in strap.commands()
    assert count(conn, "raw_frames") == 0  # the whole chunk rolled back
    assert strap.commands()[-1] == 3


def test_no_ack_mode_stores_but_never_acks(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn, no_ack=True)
    assert result.outcome == Outcome.NO_ACK_BOUNDARY
    assert 23 not in strap.commands()
    assert count(conn, "raw_frames") == 5
    assert count(conn, "hr_1hz") == 3
    assert conn.execute("SELECT acked_at FROM sync_state").fetchone()[0] is None


def test_redelivery_after_disconnect_is_deduplicated(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path, disconnect_after_first_chunk=True)
    result = run_sync(strap, conn)
    assert result.outcome == Outcome.COMPLETE
    assert result.sessions == 2
    assert count(conn, "raw_frames") == 5 + 1  # chunk once, plus the COMPLETE marker
    assert count(conn, "hr_1hz") == 3
    assert strap.commands().count(145) == 2  # fresh hello per connection


def test_integrity_failure_withholds_ack(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path, corrupt_first_chunk=True)
    result = run_sync(strap, conn, max_rerequests=0)
    assert 23 not in strap.commands()
    assert result.integrity_errors > 0
    assert result.outcome == Outcome.IDLE
    assert any("integrity" in reason for reason in result.unacked)
    assert count(conn, "raw_frames") == 4  # retained, but never acknowledged
    assert count(conn, "sync_state") == 0


def test_end_without_start_is_not_acked(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX, start=False)], path)
    result = run_sync(strap, conn, max_rerequests=0)
    assert 23 not in strap.commands()
    assert result.unacked == ["no START observed"]


def test_stall_rerequests_history_then_goes_idle(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    strap = FakeStrap([[synth.metadata_start()]], path, complete_when_exhausted=False)
    result = run_sync(strap, conn, idle_s=0.6, stall_s=0.2, max_rerequests=2)
    assert result.outcome == Outcome.IDLE
    assert strap.commands().count(22) == 3
    assert result.rerequests == 2


def test_hr_measurement_and_range_helpers() -> None:
    assert parse_hr_measurement(bytes([0, 72])) == 72
    assert parse_hr_measurement(bytes([1, 0x2C, 0x01])) == 300
    assert parse_hr_measurement(b"\x00") is None
    assert range_backlog(bytes(65)) is None


def test_decoded_rows_and_exact_cursor_are_durable_at_ack(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    path, conn = db

    class InspectingStrap(FakeStrap):
        async def _write(self, uuid: str, data: bytes) -> None:
            if parse_frame(data).inner[2] == 23:
                other = sqlite3.connect(path)
                try:
                    assert other.execute("SELECT COUNT(*) FROM hr_1hz").fetchone()[0] == 3
                    assert other.execute("SELECT COUNT(*) FROM rr").fetchone()[0] > 0
                    state = other.execute(
                        "SELECT end_data, trim_cursor, last_unix, acked_at FROM sync_state"
                    ).fetchone()
                    assert state == (TOKEN_A, 0x1234, synth.UNIX + 2, None)
                finally:
                    other.close()
            await super()._write(uuid, data)

    result = run_sync(InspectingStrap([chunk(TOKEN_A, synth.UNIX)], path), conn)
    assert result.outcome == Outcome.COMPLETE


@pytest.mark.parametrize("pragma", ["PRAGMA synchronous = NORMAL", "PRAGMA journal_mode = DELETE"])
def test_unsafe_storage_settings_never_ack(
    db: tuple[Path, sqlite3.Connection], pragma: str
) -> None:
    path, conn = db
    conn.execute(pragma)
    strap = FakeStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn)
    assert result.outcome == Outcome.STORAGE_FAILURE
    assert 23 not in strap.commands()
    assert count(conn, "raw_frames") == 0


def test_failed_tail_commit_reports_storage_failure(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    conn.execute(
        "CREATE TEMP TRIGGER fail_raw BEFORE INSERT ON raw_frames"
        " BEGIN SELECT RAISE(ABORT, 'disk full'); END"
    )
    strap = FakeStrap([[synth.metadata_start()]], path, complete_when_exhausted=False)
    result = run_sync(strap, conn, max_rerequests=0, idle_s=0.05)
    assert result.outcome == Outcome.STORAGE_FAILURE
    assert 23 not in strap.commands()


def test_corrupt_chunk_cannot_be_hidden_by_a_later_end(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    path, conn = db
    frames = chunk(TOKEN_A, synth.UNIX) + chunk(TOKEN_B, synth.UNIX + 10, start=False)
    strap = FakeStrap([frames], path, corrupt_first_chunk=True)
    result = run_sync(strap, conn, max_rerequests=0, idle_s=0.05)
    assert result.outcome == Outcome.IDLE
    assert 23 not in strap.commands()
    assert len(result.unacked) == 2


def test_cross_channel_missing_fragment_blocks_ack(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db

    class MissingFragmentStrap(FakeStrap):
        def _serve_next(self) -> None:
            self.callbacks[EVENTS_UUID](synth.v18()[:16])
            super()._serve_next()

    strap = MissingFragmentStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn, max_rerequests=0, idle_s=0.05)
    assert result.outcome == Outcome.IDLE
    assert 23 not in strap.commands()
    assert any("incomplete" in reason for reason in result.unacked)
    assert count(conn, "hr_1hz") == 3


def test_expired_fragment_blocks_an_already_queued_end(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    path, conn = db

    class DelayedRequestStrap(FakeStrap):
        async def _write(self, uuid: str, data: bytes) -> None:
            if parse_frame(data).inner[2] == 22:
                self.callbacks[EVENTS_UUID](synth.v18()[:16])
            await super()._write(uuid, data)
            if parse_frame(data).inner[2] == 22:
                # Simulate delayed confirmed-write completion after notification delivery.
                await asyncio.sleep(0.02)

    strap = DelayedRequestStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn, max_rerequests=0, stall_s=0.005, idle_s=0.05)
    assert result.outcome == Outcome.IDLE
    assert 23 not in strap.commands()
    assert any("expired" in reason for reason in result.unacked)


@pytest.mark.parametrize("token", [b"\xff" * 8, b"\xfe" * 8, b"\xfd" * 8])
def test_special_token_never_acked(db: tuple[Path, sqlite3.Connection], token: bytes) -> None:
    path, conn = db
    strap = FakeStrap([chunk(token, synth.UNIX)], path)
    result = run_sync(strap, conn, max_rerequests=0, idle_s=0.05)
    assert result.outcome == Outcome.IDLE
    assert result.unacked == ["special END token"]
    assert 23 not in strap.commands()


def test_short_end_is_stored_without_ack(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db
    frames = [synth.metadata_start(), synth.v18(), build_frame(bytes([49, 2, 2]))]
    strap = FakeStrap([frames], path)
    result = run_sync(strap, conn, max_rerequests=0, idle_s=0.05)
    assert result.outcome == Outcome.IDLE
    assert result.unacked == ["unsupported END layout"]
    assert 23 not in strap.commands()
    assert count(conn, "raw_frames") == 3


def test_connect_timeout_obeys_overall_limit(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db

    class StuckStrap(FakeStrap):
        async def connect(self, on_disconnect: Callable[[], None]) -> None:
            await asyncio.Event().wait()

    strap = StuckStrap([], path)
    result = run_sync(strap, conn, max_s=0.03)
    assert result.outcome == Outcome.TIME_LIMIT
    assert result.sessions == 1
    assert strap.writes == []


def test_diagnostic_frames_are_opaque_and_cannot_complete_history(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    path, conn = db

    class DiagnosticStrap(FakeStrap):
        def has_characteristic(self, uuid: str) -> bool:
            return uuid == DIAGNOSTIC_UUID or super().has_characteristic(uuid)

        def _serve_next(self) -> None:
            if self.served == 0:
                self._send(DIAGNOSTIC_UUID, [synth.v18(), complete()])
            super()._serve_next()

    strap = DiagnosticStrap([[synth.metadata_start(), synth.metadata_end(TOKEN_A)]], path)
    result = run_sync(strap, conn)
    assert result.outcome == Outcome.COMPLETE
    assert result.chunks_acked == 1  # diagnostic COMPLETE did not terminate the attempt
    assert count(conn, "hr_1hz") == 0
    assert (
        conn.execute("SELECT COUNT(*) FROM raw_frames WHERE channel = 'diagnostic'").fetchone()[0]
        == 2
    )


def test_reconnects_are_bounded(db: tuple[Path, sqlite3.Connection]) -> None:
    path, conn = db

    class DisconnectedStrap(FakeStrap):
        async def connect(self, on_disconnect: Callable[[], None]) -> None:
            raise ConnectionError("synthetic link failure")

    result = run_sync(DisconnectedStrap([], path), conn, max_reconnects=2)
    assert result.outcome == Outcome.DISCONNECTED
    assert result.sessions == 3


@pytest.mark.parametrize("packet_type, expected", [(40, Outcome.IDLE), (47, Outcome.TIME_LIMIT)])
def test_busy_traffic_obeys_idle_and_overall_limits(
    db: tuple[Path, sqlite3.Connection], packet_type: int, expected: Outcome
) -> None:
    path, conn = db

    class StreamingStrap(FakeStrap):
        stream_task: asyncio.Task[None] | None = None

        def _serve_next(self) -> None:
            if self.stream_task is not None:
                return

            async def stream() -> None:
                self._send(DATA_UUID, [synth.metadata_start()])
                while self.connected:
                    frame = synth.v18() if packet_type == 47 else build_frame(bytes([40, 0, 60]))
                    self._send(DATA_UUID, [frame])
                    await asyncio.sleep(0.001)

            self.stream_task = asyncio.create_task(stream())

        async def disconnect(self) -> None:
            if self.stream_task is not None:
                self.stream_task.cancel()
                with suppress(asyncio.CancelledError):
                    await self.stream_task
            await super().disconnect()

    strap = StreamingStrap([], path)
    result = run_sync(strap, conn, idle_s=0.06, stall_s=0.02, max_s=0.15, max_rerequests=1)
    assert result.outcome == expected
    assert 23 not in strap.commands()
    assert not strap.is_connected
    assert result.rerequests == (1 if packet_type == 40 else 0)


def test_cancellation_stores_tail_restores_hr_and_disconnects(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    path, conn = db
    strap = FakeStrap([[synth.metadata_start(), synth.v18()]], path)

    async def cancel_sync() -> None:
        device_id = get_or_create_device(conn, "synthetic-cancel")
        engine = SyncEngine(lambda: strap, conn, device_id, SyncConfig())
        task = asyncio.create_task(engine.run())
        while 22 not in strap.commands():
            await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert engine.result.outcome == Outcome.CANCELLED

    asyncio.run(cancel_sync())
    assert not strap.is_connected
    assert 23 not in strap.commands()
    assert strap.commands()[-1] == 3
    assert parse_frame(strap.writes[-1][1]).inner[3] == 1
    assert count(conn, "raw_frames") == 2


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_invalid_config_rejected(value: float) -> None:
    with pytest.raises(ValueError):
        SyncConfig(idle_s=value)


@pytest.mark.parametrize("repeat_late", [False, True])
def test_history_during_realtime_restore_reconnects_once_and_deduplicates(
    db: tuple[Path, sqlite3.Connection],
    repeat_late: bool,
) -> None:
    path, conn = db

    class LateHistoryStrap(FakeStrap):
        late_deliveries = 0

        async def _write(self, uuid: str, data: bytes) -> None:
            inner = parse_frame(data).inner
            await super()._write(uuid, data)
            if inner[2:4] == bytes([3, 1]) and (repeat_late or self.late_deliveries == 0):
                self.late_deliveries += 1
                self._send(DATA_UUID, chunk(TOKEN_A, synth.UNIX))
                self.served = 0

    strap = LateHistoryStrap([chunk(TOKEN_A, synth.UNIX)], path)
    result = run_sync(strap, conn)
    assert result.sessions == 2  # only one recovery, even if cleanup delivers history again
    assert result.chunks_acked == 2
    assert result.outcome == (Outcome.DISCONNECTED if repeat_late else Outcome.COMPLETE)
    assert conn.execute("SELECT COUNT(*) FROM sync_attempts WHERE outcome = 'complete'").fetchone()[
        0
    ] == (0 if repeat_late else 1)
    assert count(conn, "hr_1hz") == 3
    assert count(conn, "raw_frames") == 6


def test_live_heart_rate_after_restore_does_not_undo_a_complete_sync(
    db: tuple[Path, sqlite3.Connection],
) -> None:
    """Restoring realtime HR makes the strap send type 40 on the history channel."""
    path, conn = db
    live = build_frame(bytes([40, 2]) + bytes(22), synth.INCOMING)

    class LiveAfterRestoreStrap(FakeStrap):
        async def _write(self, uuid: str, data: bytes) -> None:
            await super()._write(uuid, data)
            if parse_frame(data).inner[2:4] == bytes([3, 1]):
                self._send(DATA_UUID, [live])

    result = run_sync(LiveAfterRestoreStrap([chunk(TOKEN_A, synth.UNIX)], path), conn)
    assert result.outcome == Outcome.COMPLETE
    assert result.sessions == 1
    assert result.chunks_acked == 1
    assert result.unacked == []
    assert conn.execute("SELECT COUNT(*) FROM raw_frames WHERE packet_type = 40").fetchone()[0] == 1


@pytest.mark.parametrize("no_ack,max_reconnects", [(True, 3), (False, 0)])
def test_late_tail_respects_no_ack_and_reconnect_limit(
    db: tuple[Path, sqlite3.Connection], no_ack: bool, max_reconnects: int
) -> None:
    path, conn = db

    class LateTailStrap(FakeStrap):
        async def _write(self, uuid: str, data: bytes) -> None:
            await super()._write(uuid, data)
            if parse_frame(data).inner[2:4] == bytes([3, 1]):
                self._send(DATA_UUID, chunk(TOKEN_A, synth.UNIX))

    strap = LateTailStrap([], path)
    result = run_sync(strap, conn, no_ack=no_ack, max_reconnects=max_reconnects)
    assert result.sessions == 1
    assert 23 not in strap.commands()
    assert count(conn, "hr_1hz") == 3
    assert result.outcome == (Outcome.COMPLETE if no_ack else Outcome.DISCONNECTED)
