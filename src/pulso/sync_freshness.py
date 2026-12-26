"""Shared complete-sync freshness policy; no strap I/O."""

from typing import Literal, TypedDict

# A daily reminder leaves time to bring the strap near the PC. Buffer exhaustion
# risk is an inference, not a measured capacity or a claim that 24 h loses data.
SYNC_OVERDUE_HOURS = 24
# Escalation before the strap's rolling history (roughly two weeks, not measured) wraps.
SYNC_WARNING_HOURS = 3 * 24
SYNC_CRITICAL_HOURS = 7 * 24
SYNC_REMINDER_INTERVAL_S = 12 * 3600


SyncAlert = Literal["reminder", "warning", "critical"]


class SyncFreshness(TypedDict):
    sync_overdue: bool
    hours_since_complete_sync: float | None
    sync_freshness_reason: str | None
    sync_alert: SyncAlert | None


def _alert(hours: float) -> SyncAlert | None:
    if hours > SYNC_CRITICAL_HOURS:
        return "critical"
    if hours > SYNC_WARNING_HOURS:
        return "warning"
    return "reminder" if hours > SYNC_OVERDUE_HOURS else None


def sync_freshness(last_complete_s: float | None, now_s: float) -> SyncFreshness:
    if last_complete_s is None or last_complete_s > now_s:
        return {
            "sync_overdue": False,
            "hours_since_complete_sync": None,
            "sync_freshness_reason": "no_complete_sync"
            if last_complete_s is None
            else "clock_in_future",
            "sync_alert": None,
        }
    hours = (now_s - last_complete_s) / 3600
    return {
        "sync_overdue": hours > SYNC_OVERDUE_HOURS,
        "hours_since_complete_sync": hours,
        "sync_freshness_reason": None,
        "sync_alert": _alert(hours),
    }
