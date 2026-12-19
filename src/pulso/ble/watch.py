"""Low duty cycle BlueZ proximity watcher, passive when available; never writes to the strap."""

import asyncio
import logging
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from bleak import BleakScanner
from bleak.assigned_numbers import AdvertisementDataType
from bleak.exc import BleakError

from pulso.ble.alarm import reconcile_async
from pulso.operations import check_notifications, load_settings
from pulso.store import connect

log = logging.getLogger(__name__)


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
            self.away or last_success is None or now - last_success > 1800
        )

    def finished(self, success: bool, now: float) -> None:
        self.away = False
        self.failures = 0 if success else min(self.failures + 1, 6)
        self.retry_at = now + (60 if success else min(3600, 60 * 2**self.failures))
        if not success:
            self.away = True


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


async def watch(path: Path) -> None:
    proximity = Proximity()
    while True:
        settings = load_settings()
        if settings.address is None:
            raise ValueError("Configure the strap with pulso setup --address ADDR first")
        conn = connect(path)
        try:
            check_notifications(conn)
            last = conn.execute(
                "SELECT MAX(finished_ms)/1000.0 FROM sync_attempts WHERE outcome='complete' "
                "AND device_id=(SELECT id FROM devices WHERE label=?)",
                (f"ble:{settings.address.upper()}",),
            ).fetchone()[0]
        finally:
            conn.close()
        try:
            present = await visible(settings.address)
            if present:
                await _arm_alarms(path, settings.address)
            if proximity.due(present, last, time.time()):
                process = await asyncio.create_subprocess_exec(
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
                )
                try:
                    code = await asyncio.wait_for(process.wait(), 3300)
                    proximity.finished(code == 0, time.time())
                finally:
                    if process.returncode is None:
                        process.terminate()
                        try:
                            await asyncio.wait_for(process.wait(), 20)
                        except TimeoutError:
                            process.kill()
                            await process.wait()
        except (BleakError, OSError, TimeoutError, RuntimeError) as err:
            log.warning("Proximity scan/collection unavailable: %s", err)
            proximity.finished(False, time.time())
        # Recreate the scanner each time so BlueZ restarts and suspend/resume do
        # not leave a stale monitor or connection. Scan duty cycle is 8/68 seconds.
        await asyncio.sleep(max(60, proximity.retry_at - time.time()))
