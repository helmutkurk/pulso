"""Heart-rate metrics (science.md §3): descriptive HR, resting HR, HRmax, zones, HRR.

Callers pass HR already preprocessed once over the original series (``_signal.clean_hr``,
§1.2); these functions only apply the accepted 25-240 bpm range.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from ._signal import (
    BoolArray,
    FloatArray,
    MetricResult,
    insufficient,
    longest_gap,
    mean_angle_change,
    minute_orientation_activity,
    quantile,
    reserve_fraction,
    unsupported,
    valid_hr_mask,
    valid_references,
    valid_rows,
)

WINDOW_S = 300
MIN_VALID_SECONDS = 60

ZONE_BUCKETS = (
    "below_zone",
    "zone_1",
    "zone_2",
    "zone_3",
    "zone_4",
    "zone_5",
    "above_reference",
)
_ZONE_EDGES = (0.5, 0.6, 0.7, 0.8, 0.9)
#: Zone display edges fitted to WHOOP's workout zones by LeonardSEO wearable5.0 (ZR-1, §3.2b).
WHOOP_ZONE_EDGES = (0.4, 0.6, 0.7, 0.8, 0.9)
WHOOP_ZONE_SCHEME = "hrr_40_60_70_80_90"


def _descriptive(metric_id: str, hr: FloatArray, reducer: str) -> MetricResult:
    ok = valid_hr_mask(hr)
    n = int(ok.sum())
    evidence = "standard"
    if n < MIN_VALID_SECONDS:
        return insufficient(metric_id, "bpm", evidence, ("fewer_than_60_valid_seconds",), n)
    values = hr[ok]
    if reducer == "min":
        value = float(values.min())
    elif reducer == "avg":
        value = float(values.mean())
    else:
        value = float(values.max())
    return MetricResult(metric_id, value, "bpm", "ok", evidence, (), n)


def hr_min(hr: FloatArray) -> MetricResult:
    """`hr_min` (§3.1): minimum accepted sample; needs >=60 valid seconds."""
    return _descriptive("hr_min", hr, "min")


def hr_avg(hr: FloatArray) -> MetricResult:
    """`hr_avg` (§3.1): mean of accepted samples; gaps are not time-weighted."""
    return _descriptive("hr_avg", hr, "avg")


def hr_max(hr: FloatArray) -> MetricResult:
    """`hr_max` (§3.1): maximum accepted sample; not a physiological HRmax."""
    return _descriptive("hr_max", hr, "max")


def _quiet_window_ok(
    hr_w: FloatArray, angle_w: FloatArray, *, daytime: bool
) -> tuple[bool, float | None]:
    """Shared window conditions of §3.1; returns (eligible, median HR)."""
    ok = valid_hr_mask(hr_w)
    if ok.mean() < 0.9 or longest_gap(ok) > 10:
        return False, None
    if daytime and valid_rows(angle_w).mean() < 0.9:
        return False, None
    change = mean_angle_change(angle_w)
    if change is None or change > 1.0:
        return False, None
    values = hr_w[ok]
    if daytime and quantile(values, 0.75) - quantile(values, 0.25) > 5.0:
        return False, None
    return True, float(np.median(values))


def resting_hr_sleep(
    hr: FloatArray,
    angle: FloatArray,
    sleep: BoolArray,
    onset: int,
    end: int,
    episode_eligible: bool,
) -> MetricResult:
    """`resting_hr_sleep` (§3.1): median of 5-min window medians inside the main sleep window.

    Windows are anchored to ``onset``, wholly inside ``[onset, end)``, fully sleep-labelled,
    >=90% HR coverage, no HR gap >10 s, mean 5-s angle change <=1 deg. Needs >=6 windows.
    """
    evidence = "experimental"
    if not episode_eligible:
        return insufficient("resting_hr_sleep", "bpm", evidence, ("no_eligible_sleep_episode",))
    medians: list[float] = []
    start = onset
    while start + WINDOW_S <= min(end, hr.size):
        sl = slice(start, start + WINDOW_S)
        if sleep[sl].all():
            ok, med = _quiet_window_ok(hr[sl], angle[sl], daytime=False)
            if ok and med is not None:
                medians.append(med)
        start += WINDOW_S
    if len(medians) < 6:
        return insufficient(
            "resting_hr_sleep", "bpm", evidence, ("fewer_than_6_accepted_windows",), len(medians)
        )
    value = float(np.median(medians))
    reasons = ("outside_resting_context",) if value > 120.0 else ()
    return MetricResult("resting_hr_sleep", value, "bpm", "low", evidence, reasons, len(medians))


def resting_hr_daytime(
    hr: FloatArray,
    angle: FloatArray,
    sleep: BoolArray,
    exercise: BoolArray,
) -> MetricResult:
    """`resting_hr_daytime` (§3.1): 20th percentile of quiet 5-min window medians.

    Windows are anchored to the array start (local midnight), exclude sleep candidates and
    30 min after any exercise second, and need >=90% HR/motion coverage, no gap >10 s,
    angle change <=1 deg and HR IQR <=5 bpm. Needs >=3 eligible windows.
    """
    evidence = "experimental"
    after = np.zeros(hr.size, dtype=bool)
    for idx in np.nonzero(exercise)[0]:
        after[idx : idx + 1800 + 1] = True
    blocked = sleep | exercise | after
    medians: list[float] = []
    for start in range(0, hr.size - WINDOW_S + 1, WINDOW_S):
        sl = slice(start, start + WINDOW_S)
        if blocked[sl].any():
            continue
        ok, med = _quiet_window_ok(hr[sl], angle[sl], daytime=True)
        if ok and med is not None:
            medians.append(med)
    if len(medians) < 3:
        return insufficient(
            "resting_hr_daytime", "bpm", evidence, ("fewer_than_3_eligible_windows",), len(medians)
        )
    value = quantile(np.asarray(medians), 0.20)
    reasons = ("outside_resting_context",) if value > 120.0 else ()
    return MetricResult("resting_hr_daytime", value, "bpm", "low", evidence, reasons, len(medians))


REST_FROM_SLEEP = "rest_reference_from_sleep"


def hr_rest_reference(
    prior_daytime: FloatArray,
    override: float | None = None,
    sleep_resting: FloatArray | None = None,
) -> MetricResult:
    """HRrest for zones and load (§3.1), first match wins:

    1. user override;
    2. median of `resting_hr_daytime` over the preceding seven calendar days (NaN = no
       value), at least 3 days;
    3. transitional fallback: median of `resting_hr_sleep` over the current day and the
       preceding seven (NaN = no value), at least 1 value; quality ``low`` with the reason
       ``rest_reference_from_sleep`` (sleeping HR is a few bpm below waking rest);
    4. otherwise insufficient.
    """
    metric, evidence = "hr_rest_reference", "experimental"
    if override is not None:
        if not (np.isfinite(override) and 25.0 <= override <= 120.0):
            return insufficient(metric, "bpm", evidence, ("invalid_override",))
        return MetricResult(metric, float(override), "bpm", "ok", "standard", ("user_supplied",))
    days = np.asarray(prior_daytime, dtype=np.float64)[-7:]
    days = days[np.isfinite(days)]
    if days.size >= 3:
        return MetricResult(
            metric, float(np.median(days)), "bpm", "low", evidence, (), int(days.size)
        )
    asleep = np.empty(0) if sleep_resting is None else np.asarray(sleep_resting, dtype=np.float64)
    asleep = asleep[-8:]
    asleep = asleep[np.isfinite(asleep)]
    if asleep.size >= 1:
        return MetricResult(
            metric,
            float(np.median(asleep)),
            "bpm",
            "low",
            evidence,
            (REST_FROM_SLEEP,),
            int(asleep.size),
        )
    return insufficient(metric, "bpm", evidence, ("fewer_than_3_valid_days",), int(days.size))


def hrmax_estimate(
    age: float,
    equation: Literal["tanaka", "gulati"] = "tanaka",
    override: float | None = None,
    hr_rest: float | None = None,
) -> MetricResult:
    """`hrmax_estimate` (§3.2): Tanaka ``208-0.7*age`` or Gulati ``206-0.88*age``.

    A valid user override bypasses prediction. Ages outside 18-81 are ``extrapolated``.
    """
    if override is not None:
        floor = 25.0 if hr_rest is None else hr_rest
        if not np.isfinite(override) or not (80.0 <= override <= 230.0) or override <= floor:
            return insufficient("hrmax_estimate", "bpm", "standard", ("invalid_override",))
        return MetricResult(
            "hrmax_estimate",
            float(override),
            "bpm",
            "ok",
            "standard",
            ("user_supplied",),
            0,
            {"equation": "override"},
        )
    if not np.isfinite(age) or age < 18:
        return unsupported("hrmax_estimate", "bpm", "standard", ("unsupported_age",))
    value = 208.0 - 0.7 * age if equation == "tanaka" else 206.0 - 0.88 * age
    extrapolated = age > 81
    return MetricResult(
        "hrmax_estimate",
        value,
        "bpm",
        "low" if extrapolated else "ok",
        "validated_elsewhere",
        ("extrapolated",) if extrapolated else (),
        0,
        {"equation": equation},
    )


@dataclass(frozen=True)
class ZoneMinutes:
    """`hr_zone_minutes` result: minutes per bucket plus unknown minutes and quality."""

    minutes: dict[str, float]
    unknown_minutes: float
    quality: Literal["ok", "low", "insufficient"]
    reasons: tuple[str, ...]
    boundaries_bpm: tuple[float, ...]
    id: str = "hr_zone_minutes"


def hr_zone_minutes(
    hr: FloatArray,
    hr_rest: float,
    hr_max: float,
    session: bool = False,
    edges: tuple[float, ...] = _ZONE_EDGES,
) -> ZoneMinutes:
    """`hr_zone_minutes` (§3.2): Karvonen reserve buckets; unknown seconds kept separately.

    Values above 100% reserve go to ``above_reference`` and are never clamped. A session
    label needs >=90% HR coverage, otherwise the result is observed-only (``low``).
    """
    boundaries = tuple(hr_rest + p * (hr_max - hr_rest) for p in (*edges, 1.0))
    empty = dict.fromkeys(ZONE_BUCKETS, 0.0)
    if not valid_references(hr_rest, hr_max):
        return ZoneMinutes(
            empty, hr.size / 60.0, "insufficient", ("invalid_references",), boundaries
        )
    ok = valid_hr_mask(hr)
    n_valid = int(ok.sum())
    unknown = float(hr.size - n_valid) / 60.0
    if n_valid < MIN_VALID_SECONDS:
        return ZoneMinutes(
            empty, unknown, "insufficient", ("fewer_than_60_valid_seconds",), boundaries
        )
    r = reserve_fraction(hr[ok], hr_rest, hr_max)
    counts = np.zeros(len(ZONE_BUCKETS))
    counts[0] = np.count_nonzero(r < edges[0])
    for i in range(1, 5):
        counts[i] = np.count_nonzero((r >= edges[i - 1]) & (r < edges[i]))
    counts[5] = np.count_nonzero((r >= edges[4]) & (r <= 1.0))
    counts[6] = np.count_nonzero(r > 1.0)
    minutes = {b: float(c) / 60.0 for b, c in zip(ZONE_BUCKETS, counts, strict=True)}
    reasons: tuple[str, ...] = ()
    quality: Literal["ok", "low", "insufficient"] = "ok"
    if session and n_valid / hr.size < 0.9:
        quality, reasons = "low", ("observed_only_coverage_below_90pct",)
    return ZoneMinutes(minutes, unknown, quality, reasons, boundaries)


def exercise_candidates(
    hr: FloatArray, angle: FloatArray, hr_rest: float, hr_max: float
) -> list[tuple[int, int]]:
    """Automatic exercise candidates (§3.3), as ``(start_s, end_s)`` second ranges.

    A minute is active with >=54 accepted HR seconds, median reserve >=0.40, >=48 valid
    motion seconds and mean 5-s angle change >1 deg. Bridge at most two known inactive
    minutes; require >=10 active minutes and >=60% active occupancy. At most two missing
    motion minutes with elevated observed HR may bridge; >=80% motion coverage is required.
    Bridged bouts require three active minutes at >=0.60 reserve or a ten-minute continuous
    active core. Unknown HR breaks runs.
    """
    if not valid_references(hr_rest, hr_max):
        return []
    n_min = min(hr.size, angle.shape[0]) // 60
    activity = minute_orientation_activity(angle[: n_min * 60])
    active = np.zeros(n_min, dtype=bool)
    known = np.zeros(n_min, dtype=bool)
    bridgeable = np.zeros(n_min, dtype=bool)
    vigorous = np.zeros(n_min, dtype=bool)
    ok = valid_hr_mask(hr)
    for m in range(n_min):
        seg = slice(m * 60, (m + 1) * 60)
        if ok[seg].sum() < 54:
            continue
        known[m] = np.isfinite(activity[m])
        med_r = float(np.median(reserve_fraction(hr[seg][ok[seg]], hr_rest, hr_max)))
        bridgeable[m] = known[m] or med_r >= 0.40
        active[m] = med_r >= 0.40 and activity[m] > 1.0
        vigorous[m] = active[m] and med_r >= 0.60

    def accepted(start: int, end: int, count: int) -> bool:
        span = end - start + 1
        return bool(
            count >= 10
            and count / span >= 0.6
            and known[start : end + 1].mean() >= 0.8
            and (
                vigorous[start : end + 1].sum() >= 3
                or (
                    span >= 10
                    and np.convolve(active[start : end + 1], np.ones(10), mode="valid").max() == 10
                )
            )
        )

    bouts: list[tuple[int, int]] = []
    indices = np.flatnonzero(active)
    if not indices.size:
        return bouts
    start = end = int(indices[0])
    count = 1
    for index in indices[1:]:
        minute = int(index)
        if minute - end <= 3 and bridgeable[end + 1 : minute].all():
            end = minute
            count += 1
        else:
            if accepted(start, end, count):
                bouts.append((start * 60, (end + 1) * 60))
            start = end = minute
            count = 1
    if accepted(start, end, count):
        bouts.append((start * 60, (end + 1) * 60))
    return bouts


def heart_rate_recovery_60s(
    hr: FloatArray,
    angle: FloatArray,
    t0: int,
    hr_rest: float,
    hr_max: float,
    user_stop: bool,
) -> MetricResult:
    """`heart_rate_recovery_60s` (§3.3): ``median(HR[t0-5,t0)) - median(HR[t0+55,t0+65))``.

    Needs >=4/5 and >=8/10 valid seconds, >=90% HR coverage over ``[t0-60,t0+120)`` and a
    pre-stop median reserve >=0.60. For an automatic candidate stop (``user_stop=False``)
    the next two minutes must also be still (angle change <=1 deg). Negative values stay
    negative with ``hr_did_not_fall``.
    """
    evidence = "experimental"
    metric = "heart_rate_recovery_60s"
    if not valid_references(hr_rest, hr_max):
        return insufficient(metric, "bpm", evidence, ("invalid_references",))
    if t0 < 60 or t0 + 120 > hr.size:
        return insufficient(metric, "bpm", evidence, ("incomplete_recovery_window",))
    ok = valid_hr_mask(hr)
    if ok[t0 - 60 : t0 + 120].mean() < 0.9:
        return insufficient(metric, "bpm", evidence, ("hr_coverage_below_90pct",))
    pre_ok, post_ok = ok[t0 - 5 : t0], ok[t0 + 55 : t0 + 65]
    if pre_ok.sum() < 4 or post_ok.sum() < 8:
        return insufficient(metric, "bpm", evidence, ("missing_endpoint_samples",))
    pre = float(np.median(hr[t0 - 5 : t0][pre_ok]))
    post = float(np.median(hr[t0 + 55 : t0 + 65][post_ok]))
    if reserve_fraction(np.asarray([pre]), hr_rest, hr_max)[0] < 0.60:
        return insufficient(metric, "bpm", evidence, ("pre_stop_reserve_below_0.60",))
    reasons: tuple[str, ...] = ()
    if not user_stop:
        change = mean_angle_change(angle[t0 : t0 + 120])
        if change is None or change > 1.0:
            return insufficient(metric, "bpm", evidence, ("no_still_period_after_stop",))
        reasons = ("possible_post_activity_hr_recovery",)
    value = pre - post
    if value < 0:
        reasons = (*reasons, "hr_did_not_fall")
    return MetricResult(
        metric, value, "bpm", "low", evidence, reasons, int(pre_ok.sum() + post_ok.sum())
    )
