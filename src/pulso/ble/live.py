"""Live capture only: CLIENT_HELLO, then command 3; never history commands or ACKs.

HR and R-R arrive as type-40 frames on the custom channels and/or as standard 0x2A37.
One source is recorded at a time so no beat is counted twice.
"""

import asyncio
import logging
import math
import sqlite3
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from bleak.exc import BleakError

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
from pulso.protocol import Frame, FrameError, Reassembler, parse_frame
from pulso.protocol.commands import CMD_TOGGLE_REALTIME_HR, build_client_hello, build_command
from pulso.protocol.heart_rate import (
    PKT_REALTIME_DATA,
    HeartRateMeasurement,
    parse_heart_rate,
    parse_realtime_data,
)
from pulso.protocol.records import PKT_COMMAND_RESPONSE, PKT_EVENT
from pulso.store.live import LiveRecorder

log = logging.getLogger(__name__)

_CUSTOM_CHANNELS = (COMMAND_RESPONSE_UUID, EVENTS_UUID, DATA_UUID, DIAGNOSTIC_UUID)
_FIRST_DATA_TIMEOUT_S = 15
_DATA_TIMEOUT_S = 5


@dataclass(frozen=True)
class _Sample:
    raw: bytes
    utc: float
    mono: float
    realtime: bool


def _parse_realtime_raw(raw: bytes) -> HeartRateMeasurement:
    return parse_realtime_data(parse_frame(raw))


def _describe(frame: Frame) -> str:
    """Packet identity for field debugging: numbers from the header only, no health values."""
    inner, kind = frame.inner, frame.packet_type
    if kind == PKT_COMMAND_RESPONSE and len(inner) >= 5:
        return f"type {kind} command {inner[2]} result {inner[4]}"
    if kind == PKT_EVENT and len(inner) >= 3:
        return f"type {kind} event {inner[2]}"
    return f"type {kind}"


class _Diagnostics:
    """Counts what was received; logs each new kind once when verbose."""

    def __init__(self, verbose: bool) -> None:
        self._verbose = verbose
        self._counts: Counter[str] = Counter()

    def seen(self, uuid: str, what: str, length: int) -> None:
        channel = uuid[4:8]
        key = f"{channel} {what}"
        if self._verbose and not self._counts[key]:
            log.info("received %s (%d bytes)", key, length)
        self._counts[key] += 1

    def summary(self) -> None:
        if self._verbose:
            total = ", ".join(f"{k}: {n}" for k, n in sorted(self._counts.items()))
            log.info("packets received: %s", total or "none")


class _Selector:
    """0x2A37 wins once it carries R-R; until then type-40 wins over HR-only 0x2A37."""

    def __init__(self) -> None:
        self._locked_standard = False
        self._realtime_seen = False

    def accept(self, sample: _Sample) -> bool:
        if sample.realtime:
            self._realtime_seen = True
            return not self._locked_standard
        try:
            has_rr = bool(parse_heart_rate(sample.raw).rr_ms)
        except ValueError:
            has_rr = False
        self._locked_standard = self._locked_standard or has_rr
        return self._locked_standard or not self._realtime_seen


async def _session(
    transport: Transport,
    recorder: LiveRecorder,
    deadline: float,
    diagnostics: _Diagnostics,
    on_sample: Callable[[HeartRateMeasurement], None] | None,
) -> None:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[_Sample | None] = asyncio.Queue(maxsize=1024)
    overflow = False
    active = True

    def enqueue(item: _Sample | None) -> None:
        nonlocal overflow
        if active:
            try:
                queue.put_nowait(item)
            except asyncio.QueueFull:
                overflow = True

    def sample(raw: bytes, realtime: bool) -> None:
        enqueue(_Sample(raw, time.time(), time.monotonic(), realtime))

    def standard(raw: bytes) -> None:
        flags = f"flags {raw[0]:#04x}" if raw else "empty"
        diagnostics.seen(HR_MEASUREMENT_UUID, flags, len(raw))
        sample(bytes(raw), False)

    def custom(uuid: str) -> Callable[[bytes], None]:
        reassembler = Reassembler()

        def handle(data: bytes) -> None:
            for item in reassembler.feed(data):
                if isinstance(item, FrameError):
                    diagnostics.seen(uuid, f"integrity failure {item.kind}", len(data))
                    continue
                diagnostics.seen(uuid, _describe(item), len(item.raw))
                if item.packet_type == PKT_REALTIME_DATA:
                    sample(item.raw, True)

        return handle

    async def write(frame: bytes) -> None:
        await transport._write(COMMAND_UUID, frame)

    guard = CommandGuard(write, no_ack=True)
    selector = _Selector()
    recorded = 0
    source: bool | None = None
    try:
        async with asyncio.timeout(min(30, max(0, deadline - loop.time()))):
            await transport.connect(lambda: enqueue(None))
            for uuid in _CUSTOM_CHANNELS:
                if transport.has_characteristic(uuid):
                    await transport.start_notify(uuid, custom(uuid))
            if transport.has_characteristic(HR_MEASUREMENT_UUID):
                await transport.start_notify(HR_MEASUREMENT_UUID, standard)
            await guard.send(build_client_hello())
            await guard.send(build_command(CMD_TOGGLE_REALTIME_HR, 2, b"\x01"))
        idle_limit = _FIRST_DATA_TIMEOUT_S
        while loop.time() < deadline:
            if overflow:
                raise ConnectionError("notification queue overflow")
            try:
                item = await asyncio.wait_for(queue.get(), min(idle_limit, deadline - loop.time()))
            except TimeoutError:
                if loop.time() >= deadline:
                    break
                raise ConnectionError(f"no heart-rate data for {idle_limit} seconds") from None
            if item is None:
                raise ConnectionError("live link disconnected")
            idle_limit = _DATA_TIMEOUT_S
            if not selector.accept(item):
                continue
            if source is not None and source != item.realtime:
                recorder.break_run("source_changed")
            source = item.realtime
            recorded += 1
            parse = _parse_realtime_raw if item.realtime else parse_heart_rate
            recorder.record(item.raw, item.utc, item.mono, recorded, parse)
            if on_sample is not None:
                try:
                    measurement = parse(item.raw)
                except ValueError:
                    continue  # already stored and flagged as malformed by the recorder
                on_sample(measurement)
    finally:
        active = False
        try:
            if transport.is_connected:
                try:
                    await asyncio.wait_for(
                        guard.send(build_command(CMD_TOGGLE_REALTIME_HR, 3, b"\x00")), 5
                    )
                except (ConnectionError, TimeoutError, OSError, BleakError):
                    log.warning("Could not confirm realtime HR disable")
            else:
                log.warning("Link unavailable: cannot confirm realtime HR disable")
        finally:
            try:
                await asyncio.wait_for(transport.disconnect(), 5)
            except (ConnectionError, TimeoutError, OSError, BleakError):
                log.warning("Transport disconnect did not complete")
            finally:
                recorder.break_run("connection_ended")


async def capture_live(
    factory: Callable[[], Transport],
    conn: sqlite3.Connection,
    device_id: int,
    duration: float,
    verbose: bool = False,
    on_sample: Callable[[HeartRateMeasurement], None] | None = None,
) -> int:
    """Bounded reconnects and best-effort disable, including cancellation/SIGTERM.

    Returns the number of stored notifications that carried a heart rate.
    """
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be finite and positive")
    loop = asyncio.get_running_loop()
    deadline = loop.time() + duration
    first_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM live_notifications").fetchone()[0]
    diagnostics = _Diagnostics(verbose)
    try:
        for attempt in range(4):
            if loop.time() >= deadline:
                break
            try:
                recorder = LiveRecorder(conn, device_id)
                await _session(factory(), recorder, deadline, diagnostics, on_sample)
                break
            except (ConnectionError, TimeoutError, OSError, BleakError) as err:
                log.warning("Live session ended: %s; reconnect %d/3", err, attempt + 1)
                if attempt == 3:
                    raise ConnectionError("live reconnect budget exhausted") from err
                await asyncio.sleep(min(2**attempt, max(0, deadline - loop.time())))
    finally:
        diagnostics.summary()
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM live_notifications WHERE id>? AND hr IS NOT NULL", (first_id,)
        ).fetchone()[0]
    )
