"""Low duty cycle BlueZ proximity watcher, passive when available.

It collects history in a subprocess, streams live heart rate only while a reader asks for it,
and publishes its state to live.json. Its own strap writes are those of `ble.live` and
`ble.alarm`.
"""

import asyncio
import logging
import re
import signal
import sqlite3
import sys
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from bleak import BleakScanner
from bleak.assigned_numbers import AdvertisementDataType
from bleak.exc import BleakError

from pulso import operations
from pulso.ble.alarm import reconcile_async
from pulso.ble.live import capture_live
from pulso.ble.state import LivePublisher
from pulso.ble.transport import BleakTransport, Transport
from pulso.operations import (
    ADDRESS,
    Settings,
    battery_observation,
    check_notifications,
    collection_lock,
    fresh,
    live_stream_lock,
    live_wanted_path,
    live_yield_path,
    load_settings,
    watcher_lock,
)
from pulso.pipeline import recompute
from pulso.protocol.heart_rate import HeartRateMeasurement
from pulso.store import connect, get_or_create_device
from pulso.sync_freshness import SYNC_REMINDER_INTERVAL_S, sync_freshness

log = logging.getLogger(__name__)

SCAN_INTERVAL_S = 60
RESUME_DELAY_S = 2
SYNC_EVERY_S = 1800
SYNC_TIMEOUT_S = 3300
WANTED_MAX_AGE_S = 90
YIELD_MAX_AGE_S = 5
LIVE_RETRY_S = 30
AWAY_AFTER_SCANS = 2
_STREAM_MAX_S = 86400
_PROGRESS = re.compile(r"chunks (\d+); .*page backlog (\d+)")
_DONE = ("complete", "no_ack_boundary")

SyncSpawner = Callable[[Path], Awaitable[asyncio.subprocess.Process]]


@dataclass
class Proximity:
    away: bool = True
    failures: int = 0
    retry_at: float = 0

    def due(self, present: bool, last_success: float | None, now: float) -> bool:
        if not present:
            self.away = True
            return False
        return now >= self.retry_at and (
            self.away or last_success is None or now - last_success > SYNC_EVERY_S
        )

    def next_sync(self, last_success: float | None, now: float) -> float:
        """Earliest time `due` can be true while the strap stays present."""
        if self.away or last_success is None:
            return max(self.retry_at, now)
        return max(self.retry_at, last_success + SYNC_EVERY_S, now)

    def reappeared(self) -> None:
        """Back after being away: earlier failures say nothing about the new encounter."""
        self.failures = 0
        self.retry_at = 0

    def finished(self, success: bool, now: float) -> None:
        self.away = False
        self.failures = 0 if success else min(self.failures + 1, 6)
        self.retry_at = now + (60 if success else min(3600, 60 * 2**self.failures))
        if not success:
            self.away = True


class NotConfigured(ValueError):
    """No strap address: not transient, so the watcher exits."""


_passive_supported = True


async def visible(address: str) -> bool:
    global _passive_supported
    if _passive_supported:
        # A BlueZ monitor pattern must contain bytes. Match all standard BLE flag
        # combinations (bits 0-4), rather than registering an invalid empty pattern.
        try:
            devices = await BleakScanner.discover(
                timeout=8,
                return_adv=False,
                scanning_mode="passive",
                bluez={
                    "or_patterns": [
                        (0, AdvertisementDataType.FLAGS, bytes([flags])) for flags in range(32)
                    ]
                },
            )
            return any(device.address.upper() == address.upper() for device in devices)
        except BleakError as err:
            # Stock BlueZ builds lack the experimental advertisement monitor. An
            # 8-second active scan per minute is the portable fallback; it only
            # listens for advertisements and never connects or writes.
            log.info("Passive scanning unavailable, using short active scans: %s", err)
            _passive_supported = False
    return await BleakScanner.find_device_by_address(address, timeout=8) is not None


async def _arm_alarms(path: Path, address: str) -> None:
    """Hold the next due alarm on the strap while it is in range; a failure never stops watch."""
    conn = connect(path)
    try:
        done = await reconcile_async(conn, address)
        if done.result is not None:
            log.info("alarm %s: %s", done.action, done.result.outcome.value)
    except (BleakError, OSError, RuntimeError, sqlite3.Error) as err:
        log.warning("alarm re-arm unavailable: %s", err)
    finally:
        conn.close()


async def spawn_sync(path: Path) -> asyncio.subprocess.Process:
    return await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "pulso.cli",
        "--db",
        str(path),
        "sync",
        "--ack",
        "--background",
        "--max",
        "3000",
        stdout=asyncio.subprocess.PIPE,
    )


def _wanted() -> bool:
    return fresh(live_wanted_path(), WANTED_MAX_AGE_S)


def _yield_requested() -> bool:
    return fresh(live_yield_path(), YIELD_MAX_AGE_S)


def _close_interrupted(conn: sqlite3.Connection) -> None:
    """A 'running' attempt while nobody holds the strap was killed before it could finish."""
    if conn.execute("SELECT 1 FROM sync_attempts WHERE outcome='running'").fetchone() is None:
        return  # leave the lock alone for other collectors
    try:
        with collection_lock():
            conn.execute(
                "UPDATE sync_attempts SET outcome='interrupted', finished_ms=started_ms "
                "WHERE outcome='running'"
            )
    except BlockingIOError:
        pass  # a sync is really running


def _recompute(path: Path) -> None:
    conn = connect(path)
    try:
        recompute(conn)
    finally:
        conn.close()


class Watcher:
    """One proximity loop. ``step`` does one round and returns how long to sleep."""

    def __init__(
        self,
        path: Path,
        *,
        scan: Callable[[str], Awaitable[bool]] = visible,
        transport: Callable[[str], Transport] = BleakTransport,
        spawn: SyncSpawner = spawn_sync,
    ) -> None:
        self.path = path
        self.proximity = Proximity()
        self.live = LivePublisher()
        self.present = False
        self._scan = scan
        self._transport = transport
        self._spawn = spawn
        self._missed = 0
        self._last_success: float | None = None
        self._live_retry_at = 0.0
        self._live_error: str | None = None
        self._wanted_seen = False
        self._errors = 0
        self._unrecorded_failure_ms: int | None = None

    def _refresh(self, settings: Settings) -> None:
        """Reload sync history and battery from the store."""
        label = f"ble:{str(settings.address).upper()}"
        conn = connect(self.path)
        try:
            _close_interrupted(conn)
            device_id = get_or_create_device(conn, label)
            success = conn.execute(
                "SELECT MAX(finished_ms)/1000.0 FROM sync_attempts "
                "WHERE outcome='complete' AND device_id=?",
                (device_id,),
            ).fetchone()[0]
            latest = conn.execute(
                "SELECT finished_ms, outcome FROM sync_attempts "
                "WHERE device_id=? AND outcome!='running' ORDER BY id DESC LIMIT 1",
                (device_id,),
            ).fetchone()
            battery = battery_observation(conn, device_id)
        finally:
            conn.close()
        previous = self._last_success
        if (
            previous is not None
            and success is not None
            and success > previous
            and sync_freshness(previous, success)["sync_overdue"]
        ):
            operations.notify(
                "sync-caught-up",
                "Pulso: la pulsera ha terminado de sincronizar el historial pendiente.",
                interval=SYNC_REMINDER_INTERVAL_S,
            )
        self._last_success = success
        self.live.state.last_complete_sync_ms = None if success is None else int(success * 1000)
        state = self.live.state
        state.device_name = settings.name
        state.battery_pct = None if battery is None else round(battery[0])
        state.battery_ms = None if battery is None else int(battery[1] * 1000)
        state.last_sync_ms = None if latest is None else latest[0]
        state.last_sync_outcome = None if latest is None else latest[1]
        failed = self._unrecorded_failure_ms
        if failed is not None and (state.last_sync_ms or 0) < failed:
            state.last_sync_ms, state.last_sync_outcome = failed, "failed"

    def _publish_resting(self, phase: str, message: str | None) -> None:
        state = self.live.state
        state.failures = self.proximity.failures
        state.next_sync_ms = (
            int(self.proximity.next_sync(self._last_success, time.time()) * 1000)
            if self.present
            else None
        )
        self.live.rest(phase, message)

    def _resting_message(self) -> str | None:
        if time.time() < self._live_retry_at and self._live_error:
            return self._live_error
        if not self.present:
            return "Strap not seen in the last Bluetooth scan."
        if self.proximity.failures:
            return "The last sync did not finish; Pulso will retry."
        return None

    async def step(self) -> float:
        settings = load_settings()
        address = settings.address
        if address is None:
            raise NotConfigured("Configure the strap with pulso setup --address ADDR first")
        conn = connect(self.path)
        try:
            check_notifications(conn)
        finally:
            conn.close()
        self._refresh(settings)
        present = await self._scan(address)
        if present:
            if self._missed >= AWAY_AFTER_SCANS:
                self.proximity.reappeared()
            self._missed = 0
        else:
            self._missed += 1
        self.present = present
        if present:
            await _arm_alarms(self.path, address)
        delay: float = SCAN_INTERVAL_S
        self._wanted_seen = _wanted()
        if self.proximity.due(present, self._last_success, time.time()):
            await self._sync(settings)
            if _wanted():
                delay = RESUME_DELAY_S
        elif (
            present
            and self._wanted_seen
            and not _yield_requested()
            and time.time() >= self._live_retry_at
            and await self._stream(settings, address)
        ):
            delay = RESUME_DELAY_S
        self._refresh(settings)
        if not self.present and self._other_collector():
            self._publish_resting("visible", "Another Pulso task is using the strap.")
        else:
            self._publish_resting("visible" if self.present else "away", self._resting_message())
        return delay

    def _other_collector(self) -> bool:
        try:
            with collection_lock():
                return False
        except BlockingIOError:
            return True

    async def _sync(self, settings: Settings) -> None:
        state = self.live.state
        state.failures = self.proximity.failures
        state.next_sync_ms = None
        self.live.rest("syncing", None)
        started_ms = time.time_ns() // 1_000_000
        code: int | None = None
        try:
            code = await self._run_sync_process()
        except TimeoutError:
            log.warning("History sync exceeded its time limit and was stopped")
        except OSError as err:
            log.warning("History sync could not run: %s", err)
        finally:
            outcome = self._attempt_outcome(started_ms)
            if code == 0 and outcome is None:
                # Nothing was attempted (strap gone or busy): retry without counting a failure.
                self.proximity.retry_at = time.time() + SCAN_INTERVAL_S
            else:
                success = code == 0 and outcome in _DONE
                self.proximity.finished(success, time.time())
                if not success and outcome is None:
                    self._unrecorded_failure_ms = time.time_ns() // 1_000_000

    async def _run_sync_process(self) -> int:
        process = await self._spawn(self.path)
        try:
            async with asyncio.timeout(SYNC_TIMEOUT_S):
                if process.stdout is not None:
                    while line := await process.stdout.readline():
                        text = line.decode(errors="replace").rstrip()
                        print(text, flush=True)  # keep the sync report in the journal
                        if found := _PROGRESS.match(text):
                            self.live.state.sync = {
                                "chunks": int(found[1]),
                                "backlog_pages": int(found[2]),
                            }
                            self.live.publish()
                return await process.wait()
        finally:
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), 20)
                except TimeoutError:
                    process.kill()
                    await process.wait()

    def _attempt_outcome(self, started_ms: int) -> str | None:
        """Outcome of the attempt this run recorded, closing it if the process died."""
        conn = connect(self.path)
        try:
            _close_interrupted(conn)
            row = conn.execute(
                "SELECT outcome FROM sync_attempts WHERE started_ms>=? ORDER BY id DESC LIMIT 1",
                (started_ms,),
            ).fetchone()
        finally:
            conn.close()
        return None if row is None else str(row[0])

    async def _stream(self, settings: Settings, address: str) -> bool:
        """Hold the live link while wanted and no sync is due. True if it stopped for that."""
        conn = connect(self.path)
        sampled = False
        stopped = False
        self._live_error = None
        try:
            with live_stream_lock():
                device_id = get_or_create_device(conn, f"ble:{address.upper()}")
                self.live.state.next_sync_ms = int(
                    self.proximity.next_sync(self._last_success, time.time()) * 1000
                )
                self.live.rest("connecting", None)
                task = asyncio.create_task(
                    capture_live(
                        lambda: self._transport(address),
                        conn,
                        device_id,
                        _STREAM_MAX_S,
                        on_sample=self._on_sample,
                    )
                )
                try:
                    while not task.done():
                        if (
                            not _wanted()
                            or _yield_requested()
                            or self.proximity.due(True, self._last_success, time.time())
                        ):
                            stopped = True
                            break
                        self.live.expire_sample()
                        await asyncio.wait({task}, timeout=1)
                finally:
                    task.cancel()  # capture_live disables realtime HR and disconnects
                    result = (await asyncio.gather(task, return_exceptions=True))[0]
                    sampled = self.live.state.hr_ms is not None
                if not stopped and isinstance(result, BaseException):
                    raise result
        except BlockingIOError:
            self._live_retry_at = time.time() + LIVE_RETRY_S
        except (BleakError, ConnectionError, TimeoutError, OSError) as err:
            log.warning("Live heart rate unavailable: %s", err)
            self._live_retry_at = time.time() + LIVE_RETRY_S
            self._live_error = "The live connection failed; Pulso will retry."
        finally:
            conn.close()
        if sampled:  # not reached when the watcher itself is being stopped
            self._publish_resting("visible" if self.present else "away", self._resting_message())
            await asyncio.to_thread(_recompute, self.path)
        return stopped

    def _on_sample(self, measurement: HeartRateMeasurement) -> None:
        self.live.sample(measurement)

    async def _sleep(self, delay: float) -> None:
        """Sleep, waking early when a reader starts asking for live data."""
        deadline = time.monotonic() + delay
        while (left := deadline - time.monotonic()) > 0:
            await asyncio.sleep(min(RESUME_DELAY_S, left))
            if (
                not self._wanted_seen  # a request that arrived after the last round
                and self.present
                and _wanted()
                and time.time() >= self._live_retry_at
            ):
                return

    async def run_once(self) -> float:
        """One step that never raises for a transient fault; it reports it instead."""
        try:
            delay = await self.step()
        except NotConfigured as err:
            self.live.rest("error", str(err))
            raise
        except Exception as err:  # the watcher must outlive any fault of one round
            message = ADDRESS.sub("strap", str(err) or type(err).__name__)[:200]
            log.warning("Proximity scan/collection unavailable: %s", message)
            self._errors = min(self._errors + 1, 10)
            self.proximity.finished(False, time.time())
            delay = min(600, SCAN_INTERVAL_S * self._errors)
            self.present = False
            self.live.state.failures = self.proximity.failures
            self.live.state.next_sync_ms = int((time.time() + delay) * 1000)
            self.live.rest("error", message)
            return delay
        self._errors = 0
        return delay

    async def run(self) -> None:
        heartbeat = asyncio.create_task(self.live.keep_alive())
        try:
            while True:
                # Each scan builds a new scanner so BlueZ restarts and suspend/resume do
                # not leave a stale monitor or connection.
                await self._sleep(await self.run_once())
        finally:
            heartbeat.cancel()


async def watch(path: Path) -> None:
    with watcher_lock():
        loop = asyncio.get_running_loop()
        task = asyncio.current_task()
        assert task is not None
        loop.add_signal_handler(signal.SIGTERM, task.cancel)
        watcher = Watcher(path)
        try:
            await watcher.run()
        finally:
            try:
                watcher.live.remove()  # only the owning watcher may remove its state
            finally:
                loop.remove_signal_handler(signal.SIGTERM)
