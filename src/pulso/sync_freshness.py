"""Shared complete-sync freshness policy; no strap I/O."""

from typing import TypedDict

# A daily reminder leaves time to bring the strap near the PC. Buffer exhaustion
# risk is an inference, not a measured capacity or a claim that 24 h loses data.
SYNC_OVERDUE_HOURS = 24
SYNC_REMINDER_INTERVAL_S = 12 * 3600


class SyncFreshness(TypedDict):
    sync_overdue: bool
    hours_since_complete_sync: float | None
    sync_freshness_reason: str | None


def sync_freshness(last_complete_s: float | None, now_s: float) -> SyncFreshness:
    if last_complete_s is None or last_complete_s > now_s:
        return {
            "sync_overdue": False,
            "hours_since_complete_sync": None,
            "sync_freshness_reason": "no_complete_sync"
            if last_complete_s is None
            else "clock_in_future",
        }
    hours = (now_s - last_complete_s) / 3600
    return {
        "sync_overdue": hours > SYNC_OVERDUE_HOURS,
        "hours_since_complete_sync": hours,
        "sync_freshness_reason": None,
    }
