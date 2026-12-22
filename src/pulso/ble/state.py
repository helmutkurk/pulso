"""The live state file (schema 1) that `pulso watch` publishes for the API and the bar."""

import asyncio
import logging
import time
from dataclasses import asdict

from pulso.live_state import SCHEMA, LiveSnapshot
from pulso.operations import atomic_json, live_path
from pulso.protocol.heart_rate import HeartRateMeasurement
from pulso.sync_freshness import sync_freshness

log = logging.getLogger(__name__)

KEEP_ALIVE_S = 5
SAMPLE_MAX_AGE_S = 5
RR_KEPT = 20


class LivePublisher:
    def __init__(self) -> None:
        self.state = LiveSnapshot()

    def publish(self) -> None:
        """Write atomically; a full or read-only disk must not stop collection."""
        freshness = sync_freshness(
            None
            if self.state.last_complete_sync_ms is None
            else self.state.last_complete_sync_ms / 1000,
            time.time(),
        )
        self.state.sync_overdue = freshness["sync_overdue"]
        self.state.hours_since_complete_sync = freshness["hours_since_complete_sync"]
        self.state.sync_freshness_reason = freshness["sync_freshness_reason"]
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
        observed_ms = time.time_ns() // 1_000_000
        if (
            state.hr_ms is not None
            and not 0 <= observed_ms - state.hr_ms <= SAMPLE_MAX_AGE_S * 1000
        ):
            state.rr_ms = []
        worn = measurement.contact is not False
        state.phase = "live"
        state.message = None if worn else "The strap reports no skin contact."
        state.hr_bpm = measurement.hr or None if worn else None
        state.hr_ms = observed_ms
        usable_rr = worn and bool(measurement.rr_ms) and 0 not in measurement.rr_ms
        state.rr_ms = [*state.rr_ms, *measurement.rr_ms][-RR_KEPT:] if usable_rr else []
        self.publish()

    def expire_sample(self) -> None:
        """Never keep showing measurements that stopped arriving."""
        state = self.state
        limit_ms = time.time() * 1000 - SAMPLE_MAX_AGE_S * 1000
        if (state.hr_bpm is not None or state.rr_ms) and (state.hr_ms or 0) < limit_ms:
            state.hr_bpm, state.rr_ms = None, []
            self.publish()

    async def keep_alive(self) -> None:
        """Refresh the file while a long step (scan, sync, sleep) runs."""
        while True:
            await asyncio.sleep(KEEP_ALIVE_S)
            self.publish()

    def remove(self) -> None:
        live_path().unlink(missing_ok=True)
