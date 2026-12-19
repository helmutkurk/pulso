"""Pure, explicitly conventional sleep planning (§6.8)."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import isfinite
from statistics import median
from typing import Literal
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class SleepPlan:
    date: str
    timezone: str
    wake_date: str
    bedtime_ts: int | None
    wake_ts: int | None
    habitual_wake_min: float | None
    need_min: float | None
    latency_min: float | None
    wake_nights: int
    latency_nights: int
    consistency: float | None
    quality: Literal["low", "insufficient"]
    evidence: Literal["convention"]
    reason: str


def plan_sleep(
    day: date,
    timezone: str,
    wake_timestamps: list[int],
    latencies_min: list[float],
    need_min: float | None,
    consistency: float | None = None,
) -> SleepPlan:
    """Plan the next wake date; callers provide only eligible completed nights."""
    zone = ZoneInfo(timezone)
    clocks = []
    for ts in wake_timestamps:
        local = datetime.fromtimestamp(ts, zone)
        minute = local.hour * 60 + local.minute + local.second / 60
        clocks.append(minute + 1440 if minute < 720 else minute)
    latency = [v for v in latencies_min if isfinite(v) and 0 <= v <= 180]
    wake_min = median(clocks) % 1440 if len(clocks) >= 5 else None
    typical = median(latency) if len(latency) >= 5 else None
    need = (
        need_min if need_min is not None and isfinite(need_min) and 420 <= need_min <= 600 else None
    )
    wake_day = day + timedelta(days=1)
    reason = ""
    wake_ts = bedtime = None
    if wake_min is None:
        reason = "At least five completed main-night awakenings in the last 14 dates are required."
    elif max(clocks) - min(clocks) > 360:
        reason = "Wake times span more than six hours; a mixed schedule needs a manual plan."
    elif need is None:
        reason = (
            "Adjusted sleep target unavailable: a valid adult target "
            "and seven preceding nights are required."
        )
    elif typical is None:
        reason = (
            "At least five measured onset latencies with a bedtime reference "
            "are required; no delay is assumed."
        )
    else:
        naive = datetime.combine(wake_day, datetime.min.time()) + timedelta(minutes=wake_min)
        candidates: set[int] = set()
        for fold in (0, 1):
            aware = naive.replace(tzinfo=zone, fold=fold)
            if datetime.fromtimestamp(aware.timestamp(), zone).replace(tzinfo=None) == naive:
                candidates.add(int(aware.timestamp()))
        if len(candidates) != 1:
            reason = (
                "The next habitual wake clock is ambiguous or nonexistent at a timezone transition."
            )
        else:
            wake_ts = candidates.pop()
            bedtime = round(wake_ts - 60 * (need + typical))
            reason = "Habitual wake minus adjusted sleep target and median measured onset latency."
    return SleepPlan(
        day.isoformat(),
        timezone,
        wake_day.isoformat(),
        bedtime,
        wake_ts,
        wake_min,
        need,
        typical,
        len(clocks),
        len(latency),
        consistency,
        "low" if bedtime is not None else "insufficient",
        "convention",
        reason,
    )
