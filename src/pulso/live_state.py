"""Shared JSON contract for the watcher publisher and local live-state readers."""

from dataclasses import dataclass, field

SCHEMA = 1


@dataclass
class LiveSnapshot:
    phase: str = "away"
    device_name: str = "Strap"
    battery_pct: int | None = None
    battery_ms: int | None = None
    last_sync_ms: int | None = None
    last_sync_outcome: str | None = None
    last_complete_sync_ms: int | None = None
    sync_overdue: bool = False
    hours_since_complete_sync: float | None = None
    sync_freshness_reason: str | None = "no_complete_sync"
    next_sync_ms: int | None = None
    failures: int = 0
    sync: dict[str, int] | None = None
    hr_bpm: int | None = None
    hr_ms: int | None = None
    rr_ms: list[int] = field(default_factory=list)
    message: str | None = None
