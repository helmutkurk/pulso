"""The live state file (schema 1) that `pulso watch` publishes for the API and the bar."""

import asyncio
import logging
import time
from dataclasses import asdict, dataclass, field

from pulso.operations import atomic_json, live_path
from pulso.protocol.heart_rate import HeartRateMeasurement

log = logging.getLogger(__name__)

SCHEMA = 1
KEEP_ALIVE_S = 5
SAMPLE_MAX_AGE_S = 5
RR_KEPT = 20


@dataclass
class LiveSnapshot:
    phase: str = "away"
    device_name: str = "Strap"
    battery_pct: int | None = None
    battery_ms: int | None = None
    last_sync_ms: int | None = None
    last_sync_outcome: str | None = None
    next_sync_ms: int | None = None
    failures: int = 0
    sync: dict[str, int] | None = None
    hr_bpm: int | None = None
    hr_ms: int | None = None
    rr_ms: list[int] = field(default_factory=list)
    message: str | None = None


class LivePublisher:
    def __init__(self) -> None:
        self.state = LiveSnapshot()

    def publish(self) -> None:
        """Write atomically; a full or read-only disk must not stop collection."""
        try:
            atomic_json(
                live_path(),
                {"schema": SCHEMA, "updated_ms": time.time_ns() // 1_000_000, **asdict(self.state)},
            )
        except OSError as err:
            log.warning("cannot publish live state: %s", err)

    def rest(self, phase: str, message: str | None) -> None:
        """Enter a phase without measurements or sync progress, and publish it."""
        state = self.state
        state.phase, state.message = phase, message
        state.sync, state.hr_bpm, state.hr_ms, state.rr_ms = None, None, None, []
        self.publish()

    def sample(self, measurement: HeartRateMeasurement) -> None:
        state = self.state
        worn = measurement.contact is not False
        state.phase = "live"
        state.message = None if worn else "The strap reports no skin contact."
        state.hr_bpm = measurement.hr or None if worn else None
        state.hr_ms = time.time_ns() // 1_000_000
        state.rr_ms = [*state.rr_ms, *measurement.rr_ms][-RR_KEPT:] if worn else []
        self.publish()

    def expire_sample(self) -> None:
        """Never keep showing a heart rate that stopped arriving."""
        state = self.state
        limit_ms = time.time() * 1000 - SAMPLE_MAX_AGE_S * 1000
        if state.hr_bpm is not None and (state.hr_ms or 0) < limit_ms:
            state.hr_bpm, state.rr_ms = None, []
            self.publish()

    async def keep_alive(self) -> None:
        """Refresh the file while a long step (scan, sync, sleep) runs."""
        while True:
            await asyncio.sleep(KEEP_ALIVE_S)
            self.publish()

    def remove(self) -> None:
        live_path().unlink(missing_ok=True)
