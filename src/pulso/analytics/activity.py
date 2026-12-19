"""Activity analytics (science.md §7).

Metric ids: ``enmo`` (§7.1, R20), ``orientation_activity`` (§7.1),
``moderate_activity_minutes``, ``vigorous_activity_minutes``, ``mvpa_minutes``,
``weekly_moderate_equivalent_minutes`` (§7.2, R21, R22), ``sedentary_proxy_minutes``
(§7.3), ``steps`` (always unsupported). All are experimental proxies, quality low at best.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from pulso.analytics.baseline import MetricResult, Quality, insufficient, unsupported

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
SignalKind = Literal["raw", "gravity"]

EV = "experimental"


@dataclass(frozen=True)
class MinuteSeries:
    """Per-minute values (``nan`` = not enough valid samples) or an unsupported reason."""

    values: FloatArray | None
    quality: Quality
    reasons: tuple[str, ...] = ()


def enmo_minutes(
    x: FloatArray, y: FloatArray, z: FloatArray, kind: SignalKind, wear: BoolArray | None = None
) -> MinuteSeries:
    """``enmo`` in mg per minute: ``1000*max(|a|-1, 0)`` averaged over ≥48 known samples.

    Gravity-only fields are unsupported (the norm measures gravity-estimation error);
    1 Hz raw acceleration is an undersampled experimental proxy.
    """
    if kind != "raw":
        return MinuteSeries(None, "unsupported", ("gravity_only_signal",))
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
    if wear is not None:
        ok &= wear
    enmo = 1000 * np.maximum(np.sqrt(x**2 + y**2 + z**2) - 1, 0)
    n_min = x.size // 60
    e = np.where(ok, enmo, 0.0)[: n_min * 60].reshape(n_min, 60)
    cnt = ok[: n_min * 60].reshape(n_min, 60).sum(axis=1)
    out = np.full(n_min, np.nan)
    good = cnt >= 48
    out[good] = e.sum(axis=1)[good] / cnt[good]
    return MinuteSeries(out, "low")


def enmo_daily_mean(minute_enmo: FloatArray, wear_minutes: float) -> MetricResult:
    """Daily mean ENMO over accepted minutes; daily label needs ≥20 h wear, ≥80% motion."""
    ok = np.isfinite(minute_enmo)
    if not ok.any():
        return insufficient("enmo", "mg", EV, "no_accepted_minutes")
    complete = wear_minutes >= 1200 and ok.sum() >= 0.8 * wear_minutes
    reasons = () if complete else ("observed_portion",)
    return MetricResult("enmo", float(minute_enmo[ok].mean()), "mg", "low", EV, reasons)


def orientation_minutes(changes: FloatArray) -> MinuteSeries:
    """``orientation_activity``: mean 5-s orientation change per minute in °/5 s.

    ``changes`` are per-epoch angles between successive 5-s directions
    (``_signal.epoch_angle_changes``; NaN where an epoch or its predecessor is missing,
    so no difference crosses a gap). A minute needs ≥10 of its 12 differences.
    """
    d = np.asarray(changes, dtype=np.float64)
    n_min = d.size // 12
    seg = d[: n_min * 12].reshape(n_min, 12)
    ok = np.isfinite(seg)
    cnt = ok.sum(axis=1)
    out = np.full(n_min, np.nan)
    good = cnt >= 10
    out[good] = np.where(ok, seg, 0.0).sum(axis=1)[good] / cnt[good]
    return MinuteSeries(out, "low")


@dataclass(frozen=True)
class HrActivity:
    """HR-reserve based exposure minutes (§7.2) for the eligible seconds."""

    moderate: MetricResult
    vigorous: MetricResult
    mvpa: MetricResult
    flags: tuple[str, ...] = ()


def hr_activity_minutes(
    hr: FloatArray,
    eligible: BoolArray,
    hr_rest: float,
    hr_max: float,
    *,
    day_complete: bool = True,
) -> HrActivity:
    """Moderate (0.40≤r<0.60) and vigorous (0.60≤r≤1.00) minutes from HR reserve.

    ``eligible`` marks seconds in exercise candidates or user intervals. r>1 seconds are
    flagged and withheld. Coverage <90% of eligible seconds yields a partial value with a
    flag. With no eligible seconds the value is 0 only if ``day_complete``, else null.
    """
    if not (hr_max > hr_rest):
        raise ValueError("hr_max must exceed hr_rest")
    n_elig = int(eligible.sum())
    if n_elig == 0:
        res = [
            MetricResult(i, 0.0, "min", "low", EV)
            if day_complete
            else insufficient(i, "min", EV, "no_qualifying_intervals_incomplete_day")
            for i in ("moderate_activity_minutes", "vigorous_activity_minutes", "mvpa_minutes")
        ]
        return HrActivity(res[0], res[1], res[2])
    valid = eligible & np.isfinite(hr)
    r = (hr - hr_rest) / (hr_max - hr_rest)
    with np.errstate(invalid="ignore"):
        over = valid & (r > 1)
        mod = valid & (r >= 0.40) & (r < 0.60)
        vig = valid & (r >= 0.60) & (r <= 1.0)
    flags: list[str] = []
    if valid.sum() < 0.9 * n_elig:
        flags.append("partial_hr_coverage")
    if over.any():
        flags.append("reserve_above_1_withheld")
    m, v = float(mod.sum()) / 60, float(vig.sum()) / 60
    mk = MetricResult("moderate_activity_minutes", m, "min", "low", EV, tuple(flags))
    vk = MetricResult("vigorous_activity_minutes", v, "min", "low", EV, tuple(flags))
    ak = MetricResult("mvpa_minutes", m + v, "min", "low", EV, tuple(flags))
    return HrActivity(mk, vk, ak, tuple(flags))


@dataclass(frozen=True)
class ActivityDay:
    """One completed day for the weekly guideline equivalent."""

    moderate_min: float
    vigorous_min: float
    hr_coverage_pct: float
    wear_hours: float
    complete_log: bool = False


def weekly_moderate_equivalent_minutes(days: Sequence[ActivityDay]) -> MetricResult:
    """``moderate + 2*vigorous`` over 7 completed days (R21); null if any day is incomplete."""
    mid = "weekly_moderate_equivalent_minutes"
    if len(days) != 7:
        return insufficient(mid, "min", EV, "seven_completed_days_required")
    if not all(d.complete_log or (d.hr_coverage_pct >= 90 and d.wear_hours >= 20) for d in days):
        return insufficient(mid, "min", EV, "incomplete_day")
    total = sum(d.moderate_min + 2 * d.vigorous_min for d in days)
    return MetricResult(mid, float(total), "min", "low", EV)


@dataclass(frozen=True)
class Sedentary:
    """``sedentary_proxy_minutes`` and the time excluded from the count."""

    result: MetricResult
    excluded_minutes: int


def sedentary_proxy_minutes(
    labels: NDArray[np.int8],
    orientation: FloatArray,
    median_reserve: FloatArray,
    *,
    wear_hours: float = 24.0,
) -> Sedentary:
    """Minutes known awake (label 0) with orientation ≤1° and median HR reserve <0.40.

    Minutes with ``nan`` orientation or reserve (under 80% valid worn data) are excluded,
    as are sleep (1) and unknown (-1) minutes. Daily label needs ≥20 h wear and ≥80% of
    waking minutes valid; otherwise the value is an observed portion.
    """
    awake = labels == 0
    valid = awake & np.isfinite(orientation) & np.isfinite(median_reserve)
    with np.errstate(invalid="ignore"):
        sed = valid & (orientation <= 1.0) & (median_reserve < 0.40)
    excluded = int(labels.size - valid.sum())
    reasons: list[str] = []
    if wear_hours < 20 or (awake.any() and valid.sum() < 0.8 * awake.sum()):
        reasons.append("observed_portion")
    return Sedentary(
        MetricResult("sedentary_proxy_minutes", float(sed.sum()), "min", "low", EV, tuple(reasons)),
        excluded,
    )


def steps() -> MetricResult:
    """Steps stay null, never zero: the F57 counter decodes but no step reference validates it.

    LeonardSEO wearable5.0 decodes the same counter without comparing it with counted steps or
    giving a scale; an owner day suggested about twice a phone's count (science.md §12).
    """
    return unsupported("steps", "count", "unsupported", "steps_counter_unvalidated")
