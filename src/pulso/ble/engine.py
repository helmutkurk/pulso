"""History offload engine: hello, realtime off, range, history request, commit, then ACK.

Safety invariants (docs/protocol.md, AGENTS.md):
- Every write goes through `CommandGuard.send`.
- A chunk is committed (raw frames + decoded rows + END token in one SQLite
  transaction, WAL + synchronous=FULL) before its ACK is authorised and sent.
- No ACK for a tainted chunk, a chunk without an observed START, a special token,
  a failed commit, or in `--no-ack` mode.
"""

import asyncio
import logging
import math
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

from pulso.ble.guard import CommandGuard
from pulso.ble.transport import (
    COMMAND_RESPONSE_UUID,
    COMMAND_UUID,
    DATA_UUID,
    DIAGNOSTIC_UUID,
    EVENTS_UUID,
    HR_MEASUREMENT_UUID,
    Transport,
)
from pulso.protocol import (
    CommandResponse,
    Frame,
    FrameError,
    HistoricalV18,
    HistoricalV26,
    Metadata,
    Reassembler,
    build_client_hello,
    build_command,
    build_history_ack,
    decode,
    is_special_token,
)
from pulso.protocol.commands import (
    CMD_CLIENT_HELLO,
    CMD_GET_DATA_RANGE,
    CMD_SEND_HISTORICAL_DATA,
    CMD_SEND_R10_R11_REALTIME,
    CMD_TOGGLE_REALTIME_HR,
)
from pulso.protocol.records import (
    META_COMPLETE,
    META_END,
    META_START,
    PKT_COMMAND_RESPONSE,
    decode_command_response,
)
from pulso.store import IngestCounts, diagnostics, ingest_frame, mark_acked, save_sync_state

log = logging.getLogger(__name__)

PKT_REALTIME = 40
PKT_REALTIME_RAW = 43
PKT_REALTIME_IMU = 51
_NON_PROGRESS_TYPES = frozenset({PKT_REALTIME, PKT_REALTIME_RAW, PKT_REALTIME_IMU})
_HISTORY_CHANNELS = {DATA_UUID: "data", EVENTS_UUID: "events"}
RESULT_PENDING = 2
RESULT_SUCCESS = 1
RANGE_BODY_LEN = 65


def _now_ms() -> int:
    return time.time_ns() // 1_000_000


class Outcome(StrEnum):
    COMPLETE = "complete"
    NO_ACK_BOUNDARY = "no_ack_boundary"
    IDLE = "idle"
    TIME_LIMIT = "time_limit"
    DISCONNECTED = "disconnected"
    STORAGE_FAILURE = "storage_failure"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class SyncConfig:
    no_ack: bool = True
    idle_s: float = 30.0
    max_s: float = 600.0
    stall_s: float | None = None  # quiet time before re-requesting; default idle/2
    max_rerequests: int = 2
    max_reconnects: int = 3
    reconnect_backoff_s: float = 2.0
    response_timeout_s: float = 5.0

    def __post_init__(self) -> None:
        durations: tuple[float, ...] = (self.idle_s, self.max_s, self.response_timeout_s)
        if self.stall_s is not None:
            durations += (self.stall_s,)
        if any(not math.isfinite(value) or value <= 0 for value in durations):
            raise ValueError("sync timeouts must be finite and positive")
        if not math.isfinite(self.reconnect_backoff_s) or self.reconnect_backoff_s < 0:
            raise ValueError("reconnect backoff must be finite and nonnegative")
        if self.max_reconnects < 0 or self.max_rerequests < 0:
            raise ValueError("retry limits must be nonnegative")


@dataclass(slots=True)
class SyncResult:
    outcome: Outcome = Outcome.DISCONNECTED
    sessions: int = 0
    chunks_committed: int = 0
    chunks_acked: int = 0
    frames_received: int = 0
    integrity_errors: int = 0
    rerequests: int = 0
    unacked: list[str] = field(default_factory=list)
    page_backlog: int | None = None
    range_body: bytes | None = None
    hr_notifications: int = 0
    last_hr: int | None = None
    counts: IngestCounts = field(default_factory=IngestCounts)


@dataclass(frozen=True, slots=True)
class _Received:
    channel: str
    frame: Frame
    recv_ms: int


@dataclass(frozen=True, slots=True)
class _IntegrityFailure:
    channel: str


def _has_history(frames: list[_Received]) -> bool:
    """Live packets share the history characteristic; they are never part of the offload."""
    return any(
        item.channel in _HISTORY_CHANNELS.values()
        and item.frame.packet_type not in _NON_PROGRESS_TYPES
        for item in frames
    )


class _Stop(Exception):
    def __init__(self, outcome: Outcome) -> None:
        super().__init__(outcome.value)
        self.outcome = outcome


def commit_chunk(
    conn: sqlite3.Connection,
    device_id: int,
    frames: list[_Received],
    end: Metadata | None,
    attempt_id: int | None = None,
    reject_reason: str | None = None,
) -> IngestCounts:
    """One transaction: raw frames, decoded rows and (if given) the END token/cursor."""
    if conn.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
        raise sqlite3.OperationalError("history storage requires SQLite WAL")
    if conn.execute("PRAGMA synchronous").fetchone()[0] != 2:
        raise sqlite3.OperationalError("history storage requires synchronous=FULL")
    counts = IngestCounts()
    conn.execute("BEGIN IMMEDIATE")
    try:
        last_unix: int | None = None
        for item in frames:
            if item.channel not in _HISTORY_CHANNELS.values():
                # Diagnostic contents have no established record semantics.
                cur = conn.execute(
                    "INSERT OR IGNORE INTO raw_frames"
                    " (device_id, recv_ms, channel, packet_type, hex) VALUES (?, ?, ?, ?, ?)",
                    (
                        device_id,
                        item.recv_ms,
                        item.channel,
                        item.frame.packet_type,
                        item.frame.raw.hex(),
                    ),
                )
                counts.frames_new += cur.rowcount
                raw_id = conn.execute(
                    "SELECT id FROM raw_frames WHERE device_id = ? AND hex = ?",
                    (device_id, item.frame.raw.hex()),
                ).fetchone()[0]
                diagnostics.store(conn, raw_id, item.frame)
                continue
            counts.add(ingest_frame(conn, device_id, item.frame, item.recv_ms, item.channel))
            record = decode(item.frame)
            if isinstance(record, HistoricalV18 | HistoricalV26):
                last_unix = record.unix if last_unix is None else max(last_unix, record.unix)
        if end is not None and end.end_data is not None and end.trim_cursor is not None:
            previous = conn.execute(
                "SELECT last_unix FROM sync_state WHERE device_id = ?", (device_id,)
            ).fetchone()
            if previous is not None and previous[0] is not None:
                last_unix = previous[0] if last_unix is None else max(last_unix, previous[0])
            save_sync_state(conn, device_id, end.end_data, end.trim_cursor, last_unix)
            conn.execute("UPDATE sync_state SET acked_at = NULL WHERE device_id = ?", (device_id,))
        if attempt_id is not None:
            boundaries = [decode(item.frame) for item in frames]
            marker = next(
                (
                    rec
                    for rec in reversed(boundaries)
                    if isinstance(rec, Metadata) and rec.meta_type == META_END
                ),
                None,
            )
            conn.execute(
                "INSERT INTO sync_boundaries(attempt_id, received, expected_word, end_token, "
                "reject_reason, committed_ms) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    attempt_id,
                    len(frames),
                    marker.count_word if marker else None,
                    marker.end_data if marker else None,
                    reject_reason,
                    _now_ms(),
                ),
            )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return counts


def parse_hr_measurement(data: bytes) -> int | None:
    """Standard 0x2A37: flags bit 0 selects u8/u16 HR at offset 1."""
    if len(data) < 2:
        return None
    if data[0] & 0x01:
        return int.from_bytes(data[1:3], "little") if len(data) >= 3 else None
    return data[1]


def range_backlog(body: bytes) -> int | None:
    """Page backlog `(write - trim) mod capacity` from a revision-1 range body, if valid."""
    if len(body) < RANGE_BODY_LEN or body[0] != 1:
        return None
    write = int.from_bytes(body[9:13], "little")
    trim = int.from_bytes(body[13:17], "little")
    capacity = int.from_bytes(body[21:25], "little")
    if capacity == 0 or write >= capacity or trim >= capacity:
        return None
    return (write - trim) % capacity


class SyncEngine:
    """Runs bounded sync sessions against one strap, reconnecting a bounded number of times."""

    def __init__(
        self,
        transport_factory: Callable[[], Transport],
        conn: sqlite3.Connection,
        device_id: int,
        config: SyncConfig,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._factory = transport_factory
        self._conn = conn
        self._device_id = device_id
        self._cfg = config
        self._clock = clock
        self.result = SyncResult()

    async def run(self) -> SyncResult:
        deadline = self._clock() + self._cfg.max_s
        attempts = 0
        recovered_tail = False
        while True:
            recovering = recovered_tail
            self.result.sessions += 1
            try:
                session = _Session(self, deadline)
                outcome = await session.run()
                if (
                    outcome == Outcome.DISCONNECTED
                    and session.late_history
                    and not self._cfg.no_ack
                ):
                    recovered_tail = True
            except (OSError, TimeoutError, ConnectionError) as err:
                log.warning("session failed: %s", err)
                outcome = Outcome.DISCONNECTED
            except asyncio.CancelledError:
                self.result.outcome = Outcome.CANCELLED
                raise
            self.result.outcome = outcome
            if (
                recovering
                or outcome != Outcome.DISCONNECTED
                or attempts >= self._cfg.max_reconnects
            ):
                return self.result
            if self._clock() >= deadline:
                self.result.outcome = Outcome.TIME_LIMIT
                return self.result
            attempts += 1
            await asyncio.sleep(
                min(self._cfg.reconnect_backoff_s * attempts, max(0, deadline - self._clock()))
            )
            if self._clock() >= deadline:
                self.result.outcome = Outcome.TIME_LIMIT
                return self.result


class _Session:
    """State for one connection. Reassemblers, chunk and pending requests never cross it."""

    def __init__(self, engine: SyncEngine, deadline: float) -> None:
        self._e = engine
        self._cfg = engine._cfg
        self._res = engine.result
        self._deadline = deadline
        self._transport = engine._factory()
        self._guard = CommandGuard(self._write, engine._cfg.no_ack)
        self._queue: asyncio.Queue[_Received | _IntegrityFailure | None] = asyncio.Queue()
        self._reassemblers: dict[str, Reassembler] = {}
        self._partial_since: dict[str, float] = {}
        self._pending: dict[tuple[int, int], asyncio.Future[CommandResponse]] = {}
        self._seq = 1
        self._chunk: list[_Received] = []
        self._tainted = False
        self._expired_history_fragment = False
        self._started = False
        self._refused: set[bytes] = set()
        self._attempt_id: int | None = None
        self.late_history = False

    async def _write(self, frame: bytes) -> None:
        if not self._transport.is_connected:
            raise ConnectionError("strap disconnected before write")
        await self._transport._write(COMMAND_UUID, frame)

    def _next_seq(self) -> int:
        self._seq = self._seq % 255 + 1  # 2..255, then 1..; the hello owns sequence 1
        if self._seq == 1:
            self._seq = 2
        return self._seq

    def _on_disconnect(self) -> None:
        self._queue.put_nowait(None)
        for future in self._pending.values():
            if not future.done():
                future.set_exception(ConnectionError("strap disconnected during request"))

    def _notify_handler(self, uuid: str) -> Callable[[bytes], None]:
        reassembler = self._reassemblers.setdefault(uuid, Reassembler())
        channel = _HISTORY_CHANNELS.get(
            uuid, "diagnostic" if uuid == DIAGNOSTIC_UUID else "command"
        )

        def handle(data: bytes) -> None:
            for item in reassembler.feed(data):
                if isinstance(item, FrameError):
                    log.warning("integrity failure on %s: %s", channel, item)
                    self._queue.put_nowait(_IntegrityFailure(channel))
                    continue
                if item.packet_type == PKT_COMMAND_RESPONSE:
                    self._on_response(item)
                self._queue.put_nowait(_Received(channel, item, _now_ms()))
            if reassembler.pending:
                self._partial_since.setdefault(uuid, self._e._clock())
            else:
                self._partial_since.pop(uuid, None)

        return handle

    def _on_response(self, frame: Frame) -> None:
        if len(frame.inner) < 5:
            return
        response = decode_command_response(frame.inner)
        if response.result == RESULT_PENDING:
            return
        future = self._pending.pop((response.command, response.origin_sequence), None)
        if future is not None and not future.done():
            future.set_result(response)

    def _on_hr(self, data: bytes) -> None:
        self._res.hr_notifications += 1
        self._res.last_hr = parse_hr_measurement(data)

    async def _request(self, frame: bytes, command: int, sequence: int) -> CommandResponse | None:
        """Send and wait for the final (non-pending) response; None after the timeout."""
        future: asyncio.Future[CommandResponse] = asyncio.get_running_loop().create_future()
        self._pending[(command, sequence)] = future
        try:
            await self._guard.send(frame)
            return await asyncio.wait_for(future, self._cfg.response_timeout_s)
        except TimeoutError:
            log.info("no final response to command %d", command)
            return None
        finally:
            self._pending.pop((command, sequence), None)
            if not future.done():
                future.cancel()
            elif not future.cancelled():
                future.exception()  # retrieve a disconnect error if the write itself failed

    async def _command(self, command: int, body: bytes) -> CommandResponse | None:
        seq = self._next_seq()
        return await self._request(build_command(command, seq, body), command, seq)

    async def run(self) -> Outcome:
        outcome = Outcome.DISCONNECTED
        cur = self._e._conn.execute(
            "INSERT INTO sync_attempts(device_id, started_ms) VALUES (?, ?)",
            (self._e._device_id, time.time_ns() // 1_000_000),
        )
        self._attempt_id = cur.lastrowid
        try:
            async with asyncio.timeout(max(0, self._deadline - self._e._clock())):
                outcome = await self._run_connected()
        except TimeoutError:
            outcome = Outcome.TIME_LIMIT
        except _Stop as stop:
            outcome = stop.outcome
        except asyncio.CancelledError:
            outcome = Outcome.CANCELLED
            raise
        finally:
            if not await self._finish():
                outcome = Outcome.STORAGE_FAILURE
            elif outcome == Outcome.COMPLETE and self.late_history and not self._cfg.no_ack:
                outcome = Outcome.DISCONNECTED
            self._e._conn.execute(
                "UPDATE sync_attempts SET finished_ms = ?, outcome = ?, integrity_errors = ? "
                "WHERE id = ?",
                (
                    _now_ms(),
                    outcome.value,
                    self._res.integrity_errors,
                    self._attempt_id,
                ),
            )
        return outcome

    async def _run_connected(self) -> Outcome:
        await self._transport.connect(self._on_disconnect)
        await self._subscribe()
        await self._request(build_client_hello(), CMD_CLIENT_HELLO, 1)
        await self._command(CMD_TOGGLE_REALTIME_HR, b"\x00")
        r63 = await self._command(CMD_SEND_R10_R11_REALTIME, b"\x00")
        if r63 is not None and r63.result != RESULT_SUCCESS:
            log.info("command 63 result %s (recorded, not replaced)", r63.result_name)
        rng = await self._command(CMD_GET_DATA_RANGE, b"\x00")
        if rng is not None and rng.result == RESULT_SUCCESS:
            self._res.range_body = rng.body
            backlog = range_backlog(rng.body)
            if backlog is not None:
                self._res.page_backlog = backlog
        await self._command(CMD_SEND_HISTORICAL_DATA, b"\x00")
        return await self._receive_loop()

    async def _subscribe(self) -> None:
        for uuid in (COMMAND_RESPONSE_UUID, EVENTS_UUID, DATA_UUID):
            if not self._transport.has_characteristic(uuid):
                raise ConnectionError(f"strap lacks characteristic {uuid}")
            await self._transport.start_notify(uuid, self._notify_handler(uuid))
        if self._transport.has_characteristic(DIAGNOSTIC_UUID):
            # CRC-valid diagnostic frames are retained raw without history semantics.
            await self._transport.start_notify(
                DIAGNOSTIC_UUID, self._notify_handler(DIAGNOSTIC_UUID)
            )
        if self._transport.has_characteristic(HR_MEASUREMENT_UUID):
            await self._transport.start_notify(HR_MEASUREMENT_UUID, self._on_hr)

    async def _finish(self) -> bool:
        stored = True
        # Preserve notifications queued during setup, cancellation or disconnection.
        # This is an open tail: cleanup never interprets boundaries or sends an ACK.
        while not self._queue.empty():
            item = self._queue.get_nowait()
            if isinstance(item, _Received):
                self._chunk.append(item)
            elif isinstance(item, _IntegrityFailure):
                self._res.integrity_errors += 1
        if self._chunk:
            self.late_history = _has_history(self._chunk)
            try:
                self._commit_tail("open tail at session end")
            except _Stop:
                log.error("open tail could not be stored")
                stored = False
        for future in self._pending.values():
            future.cancel()
        if self._transport.is_connected:
            try:
                async with asyncio.timeout(self._cfg.response_timeout_s):
                    await self._guard.send(
                        build_command(CMD_TOGGLE_REALTIME_HR, self._next_seq(), b"\x01")
                    )
            except Exception as err:
                log.warning("could not restore realtime HR: %s", err)
            try:
                async with asyncio.timeout(self._cfg.response_timeout_s):
                    await self._transport.disconnect()
            except Exception as err:
                log.warning("disconnect failed: %s", err)
        while not self._queue.empty():
            received = self._queue.get_nowait()
            if isinstance(received, _Received):
                self._chunk.append(received)
        if self._chunk:
            self.late_history = self.late_history or _has_history(self._chunk)
            try:
                self._commit_tail(
                    "unprocessed history at disconnect" if _has_history(self._chunk) else None
                )
            except _Stop:
                stored = False
        for reassembler in self._reassemblers.values():
            if reassembler.pending:
                self._res.integrity_errors += 1
                self._res.unacked.append("incomplete frame at session end")
            reassembler.reset()
        return stored

    async def _receive_loop(self) -> Outcome:
        clock = self._e._clock
        stall = self._cfg.stall_s if self._cfg.stall_s is not None else self._cfg.idle_s / 2
        last_progress = clock()
        next_rerequest = last_progress + stall
        rerequests = 0
        while True:
            now = clock()
            if now >= self._deadline:
                return Outcome.TIME_LIMIT
            if now >= last_progress + self._cfg.idle_s:
                return Outcome.IDLE
            for uuid, since in list(self._partial_since.items()):
                if now >= since + stall:
                    self._reassemblers[uuid].reset()
                    del self._partial_since[uuid]
                    if uuid in _HISTORY_CHANNELS:
                        # Expiry can precede consumption of an already queued END.
                        # Keep this session unsafe even if a queued START resets taint.
                        self._expired_history_fragment = True
                    self._queue.put_nowait(
                        _IntegrityFailure(_HISTORY_CHANNELS.get(uuid, "command"))
                    )
            if rerequests < self._cfg.max_rerequests and now >= next_rerequest:
                rerequests += 1
                self._res.rerequests += 1
                log.info("history stalled; re-requesting (%d)", rerequests)
                await self._command(CMD_SEND_HISTORICAL_DATA, b"\x00")
                next_rerequest = clock() + stall
                continue
            wake = min(self._deadline, last_progress + self._cfg.idle_s)
            if rerequests < self._cfg.max_rerequests:
                wake = min(wake, next_rerequest)
            if self._partial_since:
                wake = min(wake, min(self._partial_since.values()) + stall)
            try:
                item = await asyncio.wait_for(self._queue.get(), max(0.0, wake - now))
            except TimeoutError:
                continue
            if item is None:
                return Outcome.DISCONNECTED
            if isinstance(item, _IntegrityFailure):
                self._res.integrity_errors += 1
                if item.channel in _HISTORY_CHANNELS.values():
                    self._tainted = True
                continue
            self._res.frames_received += 1
            if (
                item.channel in _HISTORY_CHANNELS.values()
                and item.frame.packet_type not in _NON_PROGRESS_TYPES
            ):
                last_progress = clock()
                next_rerequest = last_progress + stall
            outcome = await self._handle(item)
            if outcome is not None:
                return outcome

    async def _handle(self, item: _Received) -> Outcome | None:
        self._chunk.append(item)
        if item.channel not in _HISTORY_CHANNELS.values():
            return None
        record = decode(item.frame)
        if not isinstance(record, Metadata):
            return None
        if record.meta_type == META_START:
            tail = self._chunk[:-1]
            if tail:
                self._chunk = tail
                self._commit_tail("frames before START" if _has_history(tail) else None)
            self._chunk = [item]
            self._tainted = False
            self._started = True
            self._refused.clear()
            return None
        if record.meta_type == META_END:
            if not record.supported or record.end_data is None:
                self._tainted = True
                self._commit_tail("unsupported END layout")
                return None
            return await self._close_chunk(record)
        if record.meta_type == META_COMPLETE:
            self._commit_tail(None)
            return Outcome.COMPLETE
        return None

    def _commit(self, end: Metadata | None, reason: str | None = None) -> None:
        frames, self._chunk = self._chunk, []
        try:
            counts = commit_chunk(
                self._e._conn, self._e._device_id, frames, end, self._attempt_id, reason
            )
        except sqlite3.Error as err:
            log.error("chunk commit failed, no ACK: %s", err)
            raise _Stop(Outcome.STORAGE_FAILURE) from err
        self._res.counts.add(counts)
        self._res.chunks_committed += 1

    def _commit_tail(self, reason: str | None) -> None:
        if reason is not None:
            self._res.unacked.append(reason)
        self._commit(None, reason)

    async def _close_chunk(self, end: Metadata) -> Outcome | None:
        assert end.end_data is not None
        token = end.end_data
        reasons = []
        if self._tainted:
            reasons.append("integrity failure in chunk")
        if self._expired_history_fragment:
            reasons.append("expired history fragment in session")
        if any(self._reassemblers[uuid].pending for uuid in _HISTORY_CHANNELS):
            self._tainted = True
            reasons.append("incomplete history frame at END")
        if not self._started:
            reasons.append("no START observed")
        if is_special_token(token):
            reasons.append("special END token")
        if token in self._refused:
            reasons.append("token previously refused")
        if reasons:
            self._refused.add(token)
            self._commit_tail("; ".join(reasons))
            return None
        self._commit(end, "no-ack mode" if self._guard.no_ack else None)
        if self._guard.no_ack:
            return Outcome.NO_ACK_BOUNDARY
        self._guard.authorize_ack(token)
        await self._guard.send(build_history_ack(self._next_seq(), token))
        self._res.chunks_acked += 1
        try:
            mark_acked(self._e._conn, self._e._device_id)
            self._e._conn.execute(
                "UPDATE sync_boundaries SET acked_ms = ? WHERE id = (SELECT MAX(id) FROM "
                "sync_boundaries WHERE attempt_id = ?)",
                (_now_ms(), self._attempt_id),
            )
        except sqlite3.Error as err:
            log.warning("could not record ACK time: %s", err)
        return None
