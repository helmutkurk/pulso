"""Short strap sessions for alarms and haptics: hello, clock check, one command, disconnect.

Writes only commands 19, 66 and 69 (plus hello and GET_CLOCK) through `CommandGuard` with
ACKs disabled, so a session can never acknowledge or trim history. Every session holds the
shared collection lock, so it never overlaps sync, watch collection or live capture.
"""

import asyncio
import logging
import sqlite3
import time
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from enum import StrEnum

from bleak.exc import BleakError

from pulso.ble.guard import CommandGuard
from pulso.ble.transport import (
    COMMAND_RESPONSE_UUID,
    COMMAND_UUID,
    DATA_UUID,
    DIAGNOSTIC_UUID,
    EVENTS_UUID,
    BleakTransport,
    DeviceNotFoundError,
    Transport,
)
from pulso.operations import collection_lock, load_settings
from pulso.protocol import ForbiddenCommandError, FrameError, Reassembler, build_command
from pulso.protocol.commands import (
    CMD_CLIENT_HELLO,
    CMD_DISABLE_ALARM,
    CMD_GET_CLOCK,
    CMD_RUN_HAPTIC_PATTERN_MAVERICK,
    CMD_SET_ALARM_TIME,
    DISABLE_ALL_ALARMS_BODY,
    alarm_body,
    build_client_hello,
    haptic_body,
)
from pulso.protocol.records import PKT_COMMAND_RESPONSE, CommandResponse, decode_command_response
from pulso.store import alarms as store

log = logging.getLogger(__name__)

RESULT_PENDING = 2
RESULT_SUCCESS = 1
MAX_CLOCK_SKEW_S = 120
RESPONSE_TIMEOUT_S = 10.0
SESSION_TIMEOUT_S = 60.0
CLOCK_FRACTION_TICKS = 32768
_CHANNELS = (COMMAND_RESPONSE_UUID, EVENTS_UUID, DATA_UUID, DIAGNOSTIC_UUID)

TransportFactory = Callable[[], Transport]


class AlarmOutcome(StrEnum):
    OK = "ok"
    BUSY = "busy"
    NOT_IN_RANGE = "not_in_range"
    CONNECTION_FAILED = "connection_failed"
    CLOCK_SKEW = "clock_skew"
    CLOCK_UNREADABLE = "clock_unreadable"
    NO_RESPONSE = "no_response"
    REJECTED = "rejected"
    INVALID = "invalid"


@dataclass(frozen=True, slots=True)
class AlarmResult:
    outcome: AlarmOutcome
    message: str
    clock_offset_s: float | None = None
    strap_result: str | None = None

    @property
    def ok(self) -> bool:
        return self.outcome is AlarmOutcome.OK


def _fail(outcome: AlarmOutcome, message: str, offset: float | None = None) -> AlarmResult:
    return AlarmResult(outcome, message, offset)


class _Link:
    """Sequenced requests and final-response correlation over one connection."""

    def __init__(self, transport: Transport) -> None:
        self._transport = transport
        self._guard = CommandGuard(self._write, no_ack=True)
        self._reassembler = Reassembler()
        self._pending: dict[tuple[int, int], asyncio.Future[CommandResponse]] = {}
        self._seq = 1
        self.disconnected = False

    async def _write(self, frame: bytes) -> None:
        if not self._transport.is_connected:
            raise ConnectionError("strap disconnected before write")
        await self._transport._write(COMMAND_UUID, frame)

    def next_seq(self) -> int:
        self._seq = self._seq % 255 + 1
        if self._seq == 1:
            self._seq = 2
        return self._seq

    def on_disconnect(self) -> None:
        self.disconnected = True
        for future in self._pending.values():
            if not future.done():
                future.set_exception(ConnectionError("strap disconnected during request"))

    def on_response_data(self, data: bytes) -> None:
        for item in self._reassembler.feed(data):
            if isinstance(item, FrameError) or item.packet_type != PKT_COMMAND_RESPONSE:
                continue
            if len(item.inner) < 5:
                continue
            response = decode_command_response(item.inner)
            if response.result == RESULT_PENDING:
                continue
            future = self._pending.get((response.command, response.origin_sequence))
            if future is not None and not future.done():
                future.set_result(response)

    async def request(self, frame: bytes, command: int, sequence: int) -> CommandResponse | None:
        """Send and wait for the final (non-pending) response; None after the timeout."""
        future: asyncio.Future[CommandResponse] = asyncio.get_running_loop().create_future()
        self._pending[(command, sequence)] = future
        try:
            await self._guard.send(frame)
            return await asyncio.wait_for(future, RESPONSE_TIMEOUT_S)
        except TimeoutError:
            return None
        finally:
            self._pending.pop((command, sequence), None)
            if future.done() and not future.cancelled():
                future.exception()

    async def command(self, command: int, body: bytes) -> CommandResponse | None:
        sequence = self.next_seq()
        return await self.request(build_command(command, sequence, body), command, sequence)


def strap_clock(response: CommandResponse) -> float | None:
    """Strap time in seconds from a GET_CLOCK reply (revision 1), or None if unusable."""
    body = response.body
    if response.result != RESULT_SUCCESS or len(body) < 5 or body[0] != 1:
        return None
    unix = int.from_bytes(body[1:5], "little")
    if unix == 0:
        return None
    fraction = int.from_bytes(body[5:7], "little") if len(body) >= 7 else 0
    return unix + fraction / CLOCK_FRACTION_TICKS


async def _converse(
    link: _Link,
    command: int,
    body: bytes,
    *,
    check_clock: bool,
) -> AlarmResult:
    hello = await link.request(build_client_hello(), CMD_CLIENT_HELLO, 1)
    if hello is None:
        return _fail(AlarmOutcome.NO_RESPONSE, "The strap did not answer the hello.")
    offset: float | None = None
    if check_clock:
        clock = await link.command(CMD_GET_CLOCK, b"\x01")
        strap_time = None if clock is None else strap_clock(clock)
        if strap_time is None:
            return _fail(
                AlarmOutcome.CLOCK_UNREADABLE,
                "Could not read the strap clock, so the alarm was not armed.",
            )
        offset = strap_time - time.time()
        if abs(offset) > MAX_CLOCK_SKEW_S:
            return _fail(
                AlarmOutcome.CLOCK_SKEW,
                f"The strap clock differs from this PC by {abs(offset):.0f} s "
                f"(limit {MAX_CLOCK_SKEW_S} s); the alarm would fire at the wrong time. "
                "Pulso does not set the strap clock.",
                offset,
            )
    reply = await link.command(command, body)
    if reply is None:
        return _fail(AlarmOutcome.NO_RESPONSE, "The strap did not confirm the command.", offset)
    if reply.result != RESULT_SUCCESS:
        return AlarmResult(
            AlarmOutcome.REJECTED,
            f"The strap answered {reply.result_name} ({reply.result}).",
            offset,
            reply.result_name,
        )
    return AlarmResult(AlarmOutcome.OK, "Confirmed by the strap.", offset, reply.result_name)


async def _session(
    factory: TransportFactory, command: int, body: bytes, *, check_clock: bool
) -> AlarmResult:
    transport = factory()
    link = _Link(transport)
    try:
        async with asyncio.timeout(SESSION_TIMEOUT_S):
            try:
                await transport.connect(link.on_disconnect)
                for uuid in _CHANNELS:
                    if transport.has_characteristic(uuid):
                        await transport.start_notify(
                            uuid,
                            link.on_response_data
                            if uuid == COMMAND_RESPONSE_UUID
                            else (lambda _data: None),
                        )
            except DeviceNotFoundError:
                return _fail(AlarmOutcome.NOT_IN_RANGE, "The strap is not in range.")
            except (ConnectionError, OSError, BleakError) as err:
                log.warning("alarm session connect failed: %s", err)
                return _fail(AlarmOutcome.CONNECTION_FAILED, "Could not connect to the strap.")
            return await _converse(link, command, body, check_clock=check_clock)
    except ForbiddenCommandError as err:
        return _fail(AlarmOutcome.INVALID, str(err))
    except (ConnectionError, OSError, BleakError) as err:
        log.warning("alarm session lost the link: %s", err)
        return _fail(AlarmOutcome.CONNECTION_FAILED, "The strap link was lost during the command.")
    except TimeoutError:
        return _fail(AlarmOutcome.NO_RESPONSE, "The strap session timed out.")
    finally:
        if transport.is_connected:
            try:
                async with asyncio.timeout(5):
                    await transport.disconnect()
            except (TimeoutError, ConnectionError, OSError, BleakError) as err:
                log.warning("disconnect after alarm session failed: %s", err)


def _default_factory(address: str) -> TransportFactory:
    return lambda: BleakTransport(address)


async def arm_alarm_async(
    address: str,
    wake_epoch: int,
    duration: int,
    *,
    factory: TransportFactory | None = None,
) -> AlarmResult:
    """Arm alarm slot 1 for `wake_epoch` (UTC seconds). The caller holds the collection lock."""
    try:
        body = alarm_body(wake_epoch, duration)
        build_command(CMD_SET_ALARM_TIME, 2, body)  # window check before any connection
    except ForbiddenCommandError as err:
        return _fail(AlarmOutcome.INVALID, str(err))
    return await _session(
        factory or _default_factory(address), CMD_SET_ALARM_TIME, body, check_clock=True
    )


async def disable_alarm_async(
    address: str, *, factory: TransportFactory | None = None
) -> AlarmResult:
    """Disable every strap alarm. The caller holds the collection lock."""
    return await _session(
        factory or _default_factory(address),
        CMD_DISABLE_ALARM,
        DISABLE_ALL_ALARMS_BODY,
        check_clock=False,
    )


async def test_buzz_async(address: str, *, factory: TransportFactory | None = None) -> AlarmResult:
    """One short vibration. The caller holds the collection lock."""
    return await _session(
        factory or _default_factory(address),
        CMD_RUN_HAPTIC_PATTERN_MAVERICK,
        haptic_body(1),
        check_clock=False,
    )


test_buzz_async.__test__ = False  # type: ignore[attr-defined]  # not a pytest test


def _locked(run: Callable[[], AlarmResult]) -> AlarmResult:
    try:
        with collection_lock():
            return run()
    except BlockingIOError:
        return _fail(AlarmOutcome.BUSY, "A sync, watch collection or live capture holds the strap.")


def arm_alarm(
    address: str, wake_epoch: int, duration: int, *, factory: TransportFactory | None = None
) -> AlarmResult:
    return _locked(
        lambda: asyncio.run(arm_alarm_async(address, wake_epoch, duration, factory=factory))
    )


def disable_alarm(address: str, *, factory: TransportFactory | None = None) -> AlarmResult:
    return _locked(lambda: asyncio.run(disable_alarm_async(address, factory=factory)))


def test_buzz(address: str, *, factory: TransportFactory | None = None) -> AlarmResult:
    return _locked(lambda: asyncio.run(test_buzz_async(address, factory=factory)))


test_buzz.__test__ = False  # type: ignore[attr-defined]  # not a pytest test


def strap_address(conn: sqlite3.Connection, override: str | None = None) -> str | None:
    """Configured strap address, else the last strap that was synced."""
    configured = override or load_settings().address
    if configured:
        return configured.upper()
    row = conn.execute(
        "SELECT label FROM devices WHERE label LIKE 'ble:%' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return str(row[0])[4:] if row else None


@dataclass(frozen=True, slots=True)
class Reconciled:
    action: str  # none | wait | arm | disable
    result: AlarmResult | None


async def reconcile_async(
    conn: sqlite3.Connection,
    address: str | None,
    *,
    force: bool = False,
    locked: bool = False,
    factory: TransportFactory | None = None,
    now: Callable[[], float] = time.time,
) -> Reconciled:
    """Make the strap hold the next due alarm; write at most once per change.

    `locked` means the caller already holds the collection lock (a flock cannot be taken
    twice by one process). Nothing is written when the strap already holds the right alarm.
    """
    plan = store.plan(conn, now(), force=force)
    if plan.action in ("none", "wait"):
        return Reconciled(plan.action, None)
    if address is None:
        return Reconciled(
            plan.action,
            _fail(AlarmOutcome.NOT_IN_RANGE, "No strap is configured; run pulso setup."),
        )
    guard: AbstractContextManager[None] = nullcontext() if locked else collection_lock()
    try:
        with guard:
            if plan.due is not None:
                result = await arm_alarm_async(
                    address, plan.due.epoch, plan.due.alarm.duration_s, factory=factory
                )
            else:
                result = await disable_alarm_async(address, factory=factory)
    except BlockingIOError:
        return Reconciled(plan.action, _fail(AlarmOutcome.BUSY, "The strap is busy."))
    stamp = now()
    store.record_attempt(conn, plan.due, result.outcome.value, result.message, stamp)
    if result.ok:
        if plan.due is not None:
            store.record_armed(conn, plan.due, stamp)
        else:
            store.record_disarmed(conn)
    return Reconciled(plan.action, result)


def reconcile(
    conn: sqlite3.Connection,
    address: str | None,
    *,
    force: bool = False,
    locked: bool = False,
    factory: TransportFactory | None = None,
) -> Reconciled:
    return asyncio.run(reconcile_async(conn, address, force=force, locked=locked, factory=factory))
