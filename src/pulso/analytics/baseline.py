"""Personal baselines and unusual-pattern flags (science.md §11).

Metric ids: ``personal_baseline``, ``personal_deviation``, ``unusual_pattern_flag``
(evidence ``convention``/``experimental``; references R35, R36). Also hosts the small
``MetricResult`` container shared by the sleep, activity, circadian and recovery modules.
All functions are pure; missing days are ``nan`` and insufficient input returns ``None``
values, never zero.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from numpy.typing import NDArray

METHOD_VERSION = "science_v1"

Quality = Literal["ok", "low", "insufficient", "unsupported"]
FloatArray = NDArray[np.float64]

#: Scale floors of §11.1 in each metric's own unit.
SCALE_FLOORS: dict[str, float] = {"rhr_sleep": 2.0, "ln_rmssd": 0.05, "resp_rate": 1.0}
#: Minimum valid days for the rolling windows (7, 28, 60 days), preceding days only.
ROLLING_MIN_VALID: dict[int, int] = {7: 5, 28: 14, 60: 30}


@dataclass(frozen=True)
class MetricResult:
    """A scalar metric with the quality contract of science.md §1."""

    id: str
    value: float | None
    unit: str
    quality: Quality
    evidence: str
    reasons: tuple[str, ...] = ()
    extra: dict[str, float | str | None] = field(default_factory=dict)
    method_version: str = METHOD_VERSION


def insufficient(metric_id: str, unit: str, evidence: str, *reasons: str) -> MetricResult:
    """Null result for input that does not meet the metric's gate."""
    return MetricResult(metric_id, None, unit, "insufficient", evidence, tuple(reasons))


def unsupported(metric_id: str, unit: str, evidence: str, *reasons: str) -> MetricResult:
    """Null result for a metric the signal cannot support."""
    return MetricResult(metric_id, None, unit, "unsupported", evidence, tuple(reasons))


@dataclass(frozen=True)
class PersonalBaseline:
    """``personal_baseline``: median and MAD of the preceding 28 days (§11.1)."""

    median: float | None
    mad: float | None
    count: int
    quality: Quality
    reasons: tuple[str, ...] = ()
    method_version: str = METHOD_VERSION


@dataclass(frozen=True)
class PersonalDeviation:
    """``personal_deviation``: raw delta and robust z against a baseline (§11.1)."""

    delta: float | None
    z: float | None
    quality: Quality
    reasons: tuple[str, ...] = ()
    method_version: str = METHOD_VERSION


def _valid(values: Sequence[float | None] | FloatArray) -> FloatArray:
    arr = np.array([np.nan if v is None else v for v in values], dtype=np.float64)
    arr[~np.isfinite(arr)] = np.nan
    return arr


def median_mad(values: Sequence[float | None] | FloatArray) -> tuple[float, float, int] | None:
    """Median, ``median(|x-m|)`` and count of the finite values; ``None`` if empty."""
    arr = _valid(values)
    arr = arr[~np.isnan(arr)]
    if arr.size == 0:
        return None
    m = float(np.median(arr))
    return m, float(np.median(np.abs(arr - m))), int(arr.size)


def personal_baseline(prior_days: Sequence[float | None] | FloatArray) -> PersonalBaseline:
    """Median/MAD of the preceding 28 calendar days, oldest first, today excluded.

    ``prior_days`` holds one slot per calendar day (``nan``/``None`` when missing); only
    the last 28 slots are used. Needs ≥14 valid days and ≥5 in the most recent 7.
    """
    arr = _valid(prior_days)[-28:]
    valid_total = int(np.count_nonzero(~np.isnan(arr)))
    valid_recent = int(np.count_nonzero(~np.isnan(arr[-7:])))
    reasons: list[str] = []
    if valid_total < 14:
        reasons.append(f"{valid_total} of 14 required valid days in the last 28")
    if valid_recent < 5:
        reasons.append(f"{valid_recent} of 5 required valid days in the last 7")
    if reasons:
        return PersonalBaseline(None, None, valid_total, "insufficient", tuple(reasons))
    stats = median_mad(arr)
    assert stats is not None
    return PersonalBaseline(stats[0], stats[1], stats[2], "low")


def personal_deviation(
    today: float | None, baseline: PersonalBaseline, metric: str
) -> PersonalDeviation:
    """``delta = today - median`` and ``z = delta / max(1.4826*MAD, floor)`` (§11.1).

    ``metric`` selects the scale floor: ``rhr_sleep`` (2 bpm), ``ln_rmssd`` (0.05),
    ``resp_rate`` (1 breath/min). z is a robust descriptive score, not a p-value.
    """
    if today is None or not math.isfinite(today):
        return PersonalDeviation(None, None, "insufficient", ("no current value",))
    if baseline.median is None or baseline.mad is None:
        return PersonalDeviation(None, None, "insufficient", ("baseline not available",))
    scale = max(1.4826 * baseline.mad, SCALE_FLOORS[metric])
    delta = today - baseline.median
    return PersonalDeviation(delta, delta / scale, "low")


def rolling_median_mad(
    series: Sequence[float | None] | FloatArray, window: int, min_valid: int | None = None
) -> tuple[FloatArray, FloatArray, NDArray[np.int64]]:
    """Trailing median/MAD over the ``window`` days before each day (day itself excluded).

    Returns ``(median, mad, count)`` arrays aligned with ``series``; entries with fewer
    than ``min_valid`` valid days (default from ``ROLLING_MIN_VALID``) are ``nan``.
    """
    arr = _valid(series)
    need = ROLLING_MIN_VALID.get(window, window // 2 + 1) if min_valid is None else min_valid
    med = np.full(arr.size, np.nan)
    mad = np.full(arr.size, np.nan)
    cnt = np.zeros(arr.size, dtype=np.int64)
    for i in range(arr.size):
        chunk = arr[max(0, i - window) : i]
        chunk = chunk[~np.isnan(chunk)]
        cnt[i] = chunk.size
        if chunk.size >= need:
            m = float(np.median(chunk))
            med[i] = m
            mad[i] = float(np.median(np.abs(chunk - m)))
    return med, mad, cnt


def rolling_baselines(
    series: Sequence[float | None] | FloatArray,
) -> dict[int, tuple[FloatArray, FloatArray, NDArray[np.int64]]]:
    """Rolling 7/28/60-day median/MAD baselines (``personal_baseline`` trend lines)."""
    return {w: rolling_median_mad(series, w) for w in (7, 28, 60)}


@dataclass(frozen=True)
class DailyDeviations:
    """Today's (or yesterday's) deviations of the three §11.2 signals."""

    rhr: PersonalDeviation | None
    ln_rmssd: PersonalDeviation | None
    resp: PersonalDeviation | None


def _complete(d: DailyDeviations | None) -> bool:
    return d is not None and all(
        c is not None and c.z is not None and c.delta is not None
        for c in (d.rhr, d.ln_rmssd, d.resp)
    )


def _candidate(d: DailyDeviations) -> bool:
    assert d.rhr and d.ln_rmssd and d.resp
    assert d.rhr.z is not None and d.rhr.delta is not None
    assert d.ln_rmssd.z is not None and d.ln_rmssd.delta is not None
    assert d.resp.z is not None and d.resp.delta is not None
    elevated_rhr = d.rhr.z >= 2 and d.rhr.delta >= 3
    depressed_hrv = d.ln_rmssd.z <= -2 and d.ln_rmssd.delta <= math.log(0.90)
    elevated_resp = d.resp.z >= 2 and d.resp.delta >= 2
    return elevated_rhr and depressed_hrv and elevated_resp


def unusual_pattern_flag(
    today: DailyDeviations, yesterday: DailyDeviations | None
) -> tuple[Literal["true", "false", "unknown"], str | None]:
    """``unusual_pattern_flag`` (§11.2): returns ``(state, reason)``.

    True only when RHR up, HRV down and respiration up on two consecutive days. A
    missing component is ``unknown``; a candidate today without a usable yesterday is
    ``unknown`` (``awaiting_second_day``). Never a diagnosis; unknown is not reassurance.
    """
    if not _complete(today):
        return "unknown", "missing_component"
    if not _candidate(today):
        return "false", None
    if yesterday is None or not _complete(yesterday):
        return "unknown", "awaiting_second_day"
    return ("true", None) if _candidate(yesterday) else ("false", None)
