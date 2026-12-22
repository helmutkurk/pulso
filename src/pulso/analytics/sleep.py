"""Sleep analytics (science.md §6): window, sleep/wake, accounting, regularity, target.

Metric ids: ``sleep_window`` (§6.1), ``sleep_wake_epoch`` (§6.2), ``total_sleep_time``,
``sleep_onset_latency``, ``wake_after_sleep_onset``, ``sleep_efficiency``,
``sleep_maintenance_efficiency``, ``sleep_midpoint``, ``sleep_duration_24h`` (§6.3),
``sleep_regularity_index`` (§6.4), ``sleep_target``, ``sleep_shortfall_7d`` (§6.5).
The classification is an experimental 1 Hz + HR adaptation of angle-based methods
(R14, R15); every result is an estimate with ``quality`` low at best. Sleep stages are
estimated separately (``sleep_stages``, §6.6).

Inputs are 1 Hz grids starting at ``start_s`` (UTC epoch seconds, aligned to a minute):
gravity axes in g, HR in bpm, a boolean wear mask; missing samples are ``nan``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray

from pulso.analytics._signal import epoch_angle_changes, orientation_vectors
from pulso.analytics.baseline import MetricResult, Quality, insufficient, unsupported

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

EPOCH_S = 5
EPOCHS_PER_MIN = 12
MIN_EPOCHS_30MIN = 360
SLEEP, WAKE, UNKNOWN = 1, 0, -1
FULL_WEAR_S = 16 * 3600
PARTIAL_WEAR_S = 6 * 3600
PARTIAL_THRESHOLD_DEG = 5.0
PARTIAL_FLAG = "partial_day_interval"
Mode = Literal["full", "partial"]


def interval_mode(
    hr_ok: BoolArray, wear: BoolArray, motion_ok: BoolArray | None = None
) -> Mode | None:
    """Coverage gate of §6.1: ``full`` interval, ``partial`` (night-only) interval, or None.

    Full: ≥16 h wear and ≥80% HR (and motion) coverage of the whole grid. Partial:
    ≥6 h wear and ≥80% HR (and motion) coverage of the observed span, the first to the
    last worn second.
    """
    checks = [hr_ok] if motion_ok is None else [hr_ok, motion_ok]
    worn = int(wear.sum())
    if worn >= FULL_WEAR_S and all(c.mean() >= 0.8 for c in checks):
        return "full"
    if worn < PARTIAL_WEAR_S:
        return None
    idx = np.flatnonzero(wear)
    span = slice(int(idx[0]), int(idx[-1]) + 1)
    return "partial" if all(c[span].mean() >= 0.8 for c in checks) else None


def max_run(mask: BoolArray) -> int:
    """Length of the longest run of ``True`` in ``mask``."""
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def runs(mask: BoolArray) -> list[tuple[int, int]]:
    """Half-open ``(start, end)`` index pairs of maximal ``True`` runs."""
    if mask.size == 0:
        return []
    padded = np.concatenate(([False], mask, [False])).astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def epoch_orientation_changes(
    x: FloatArray, y: FloatArray, z: FloatArray, wear: BoolArray | None = None
) -> FloatArray:
    """Axis-free orientation change per 5-s epoch in degrees (§6.1 adapted steps 1-4).

    Rolling 5-s median per axis with the 0.5-1.5 g norm gate, unit mean direction per
    epoch (≥4 valid seconds), then ``d[k]`` = angle between directions ``k-1`` and ``k``.
    Non-worn seconds are missing. Invariant to any fixed rotation of the sensor axes.
    """
    xyz = np.column_stack((x, y, z)).astype(np.float64)
    if wear is not None:
        xyz[~wear] = np.nan
    return epoch_angle_changes(orientation_vectors(xyz))


def _motion_feature(d: FloatArray) -> FloatArray:
    """Centered 5-min median of ``d`` (60 epochs, ≥54 valid) — §6.1 step 5."""
    padded = np.concatenate((np.full(29, np.nan), d, np.full(30, np.nan)))
    win = sliding_window_view(padded, 60)
    ok = np.isfinite(win).sum(axis=1) >= 54
    out = np.full(d.size, np.nan)
    if ok.any():
        out[ok] = np.nanmedian(win[ok], axis=1)
    return out


@dataclass(frozen=True)
class SleepWindow:
    """Result of ``sleep_window`` (§6.1). ``window`` is ``(start_s, end_s)`` in UTC."""

    window: tuple[int, int] | None
    duration_min: float | None
    local_date: str | None
    naps: tuple[tuple[int, int], ...]
    threshold_deg: float | None
    quality: Quality
    reasons: tuple[str, ...]
    evidence: str = "experimental"
    flags: tuple[str, ...] = ()

    @property
    def partial(self) -> bool:
        """True when the partial-day mode of §6.1 produced this result."""
        return PARTIAL_FLAG in self.flags


def _fail(quality: Quality, *reasons: str) -> SleepWindow:
    return SleepWindow(None, None, None, (), None, quality, reasons)


def _percentile(a: FloatArray, q: float) -> float:
    return float(np.percentile(a, q))


def find_sleep_window(
    x: FloatArray,
    y: FloatArray,
    z: FloatArray,
    hr: FloatArray,
    wear: BoolArray,
    start_s: int,
    *,
    tz: str = "UTC",
) -> SleepWindow:
    """``sleep_window``: main sleep-period estimate over one noon-to-noon interval.

    Implements adapted §6.1: axis-free orientation-change feature, threshold
    ``max(0.1, 15*P10)``, runs ≥30 min, merge across <60 min with ≥90% known data
    or a bounded missing gap; main candidate 3-14 h with HR and coverage corroboration.
    The longest wins (ties: earliest). An interval with <16 h but ≥6 h wear uses
    partial-day mode: fixed 5° threshold, HR compared with the observed span,
    flag ``partial_day_interval``.
    Quality is at best low. Callers must only pass vectors whose gravity/g semantics are
    established; the sensor axis mapping is not needed.
    """
    n = hr.size
    motion_ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(z) & wear
    hr_ok = np.isfinite(hr) & wear
    mode = interval_mode(hr_ok, wear, motion_ok)
    if mode is None:
        return _fail(
            "insufficient",
            "less than 16 h wear with 80% HR/motion coverage, or less than 6 h wear with "
            "80% coverage of the observed span",
        )
    flags = (PARTIAL_FLAG,) if mode == "partial" else ()

    m = _motion_feature(epoch_orientation_changes(x, y, z, wear))
    known_m = np.isfinite(m)
    if not known_m.any():
        return _fail("insufficient", "no motion feature")
    threshold = (
        PARTIAL_THRESHOLD_DEG if mode == "partial" else max(0.1, 15 * _percentile(m[known_m], 10))
    )
    with np.errstate(invalid="ignore"):
        quiet = m < threshold

    # Window continuity only: never fill m, orientation changes, or minute labels.
    # A 5-min raw dropout expands through adjacent differences and the 5-min filter.
    norm = np.sqrt(x * x + y * y + z * z)
    raw_motion_ok = motion_ok & (norm >= 0.5) & (norm <= 1.5)
    short_missing = np.zeros(m.size, dtype=bool)
    for a, b in runs(~known_m):
        missing_s = int((~raw_motion_ok[a * EPOCH_S : b * EPOCH_S]).sum())
        if (b - a) * EPOCH_S <= 600 and 0 < missing_s <= 300:
            short_missing[a:b] = True

    merged: list[tuple[int, int]] = []
    for s, e in (r for r in runs(quiet) if r[1] - r[0] >= MIN_EPOCHS_30MIN):
        if merged:
            ps, pe = merged[-1]
            gap = known_m[pe:s]
            observed_gap = gap.mean() >= 0.9 and max_run(~gap) <= 60
            missing_gap = not gap.any() and short_missing[pe:s].all()
            if s - pe < 720 and (observed_gap or missing_gap):
                merged[-1] = (ps, e)
                continue
        merged.append((s, e))

    hr_all = float(np.median(hr[hr_ok]))

    def accepted(s: int, e: int) -> bool:
        seg_hr = hr[s * EPOCH_S : e * EPOCH_S]
        seg_ok = hr_ok[s * EPOCH_S : e * EPOCH_S]
        if (
            seg_ok.mean() < 0.9
            or known_m[s:e].mean() < 0.9
            or max_run(~(known_m[s:e] | short_missing[s:e])) > 60
        ):
            return False
        return float(np.median(seg_hr[seg_ok])) <= hr_all + 5

    mains: list[tuple[int, int]] = []
    naps: list[tuple[int, int]] = []
    for s, e in merged:
        dur = (e - s) * EPOCH_S
        if not accepted(s, e):
            continue
        if 3 * 3600 <= dur <= 14 * 3600:
            mains.append((s, e))
        elif 1800 <= dur < 3 * 3600:
            naps.append((s, e))
    if not mains:
        return SleepWindow(
            None,
            None,
            None,
            tuple(_abs(p, start_s) for p in naps),
            threshold,
            "low",
            ("no_main_candidate",),
            flags=flags,
        )
    s, e = max(mains, key=lambda p: (p[1] - p[0], -p[0]))
    w = _abs((s, e), start_s)
    local = datetime.fromtimestamp(w[1], ZoneInfo(tz)).date().isoformat()
    assert n >= e * EPOCH_S
    return SleepWindow(
        w,
        (w[1] - w[0]) / 60,
        local,
        tuple(_abs(p, start_s) for p in naps),
        threshold,
        "low",
        (),
        flags=flags,
    )


def _abs(p: tuple[int, int], start_s: int) -> tuple[int, int]:
    return start_s + p[0] * EPOCH_S, start_s + p[1] * EPOCH_S


@dataclass(frozen=True)
class SleepWakeLabels:
    """``sleep_wake_epoch`` labels per clock-aligned minute from ``origin_s``.

    ``labels``: 1 sleep, 0 wake, -1 unknown. ``flags`` carries ``naps_may_be_missed``.
    """

    origin_s: int
    labels: NDArray[np.int8] | None
    quality: Quality
    flags: tuple[str, ...]
    evidence: str = "experimental"


def sleep_wake_minutes(
    changes: FloatArray,
    hr: FloatArray,
    wear: BoolArray,
    windows: Sequence[tuple[int, int]],
    start_s: int,
    *,
    allow_partial: bool = False,
) -> SleepWakeLabels:
    """``sleep_wake_epoch`` (§6.2): minute labels from sustained inactivity plus HR.

    ``changes`` is ``epoch_orientation_changes``. A sustained-inactivity bout is ≥5 min
    of consecutive known ``d ≤ 5°``. A minute needs ≥48/60 valid HR seconds and ≥10/12
    known changes, else unknown. Inside
    ``windows`` it is sleep when ≥10/12 epochs are in a bout and median HR ≤ P60 + 5.
    With ``allow_partial`` a partial-day interval (§6.1) is labelled too; P60 then comes
    from the observed span only and the flags carry ``partial_day_interval``.
    """
    hr_ok = np.isfinite(hr) & wear
    mode = interval_mode(hr_ok, wear)
    if mode is None or (mode == "partial" and not allow_partial):
        return SleepWakeLabels(start_s, None, "insufficient", ("incomplete_analysis_interval",))
    p60 = _percentile(hr[hr_ok], 60)
    d = changes
    with np.errstate(invalid="ignore"):
        low = d <= 5
    in_bout = np.zeros(d.size, dtype=bool)
    for s, e in runs(low):
        if e - s >= 60:
            in_bout[s:e] = True
    n_min = min(hr.size // 60, d.size // EPOCHS_PER_MIN)
    labels = np.full(n_min, UNKNOWN, dtype=np.int8)
    for i in range(n_min):
        sec = slice(i * 60, (i + 1) * 60)
        ep = slice(i * EPOCHS_PER_MIN, (i + 1) * EPOCHS_PER_MIN)
        if hr_ok[sec].sum() < 48 or np.isfinite(d[ep]).sum() < 10:
            continue
        t0 = start_s + i * 60
        inside = any(s <= t0 and t0 + 60 <= e for s, e in windows)
        asleep = (
            inside and in_bout[ep].sum() >= 10 and float(np.median(hr[sec][hr_ok[sec]])) <= p60 + 5
        )
        labels[i] = SLEEP if asleep else WAKE
    flags = ("naps_may_be_missed", PARTIAL_FLAG) if mode == "partial" else ("naps_may_be_missed",)
    return SleepWakeLabels(start_s, labels, "low", flags)


@dataclass(frozen=True)
class SleepAccounting:
    """Sleep accounting metrics of §6.3 for one main window."""

    total_sleep_time: MetricResult
    sleep_onset_latency: MetricResult
    wake_after_sleep_onset: MetricResult
    sleep_efficiency: MetricResult
    sleep_maintenance_efficiency: MetricResult
    sleep_midpoint: MetricResult
    onset_s: int | None
    final_awakening_s: int | None


_ACCOUNTING_IDS = (
    ("total_sleep_time", "min"),
    ("sleep_onset_latency", "min"),
    ("wake_after_sleep_onset", "min"),
    ("sleep_efficiency", "%"),
    ("sleep_maintenance_efficiency", "%"),
    ("sleep_midpoint", "h"),
)


def _all_insufficient(reason: str) -> SleepAccounting:
    r = [insufficient(i, u, "experimental", reason) for i, u in _ACCOUNTING_IDS]
    return SleepAccounting(r[0], r[1], r[2], r[3], r[4], r[5], None, None)


def _slice(labels: NDArray[np.int8], origin_s: int, s: int, e: int) -> NDArray[np.int8]:
    return labels[max(0, (s - origin_s) // 60) : max(0, (e - origin_s) // 60)]


def account_sleep(
    labels: NDArray[np.int8],
    origin_s: int,
    window: tuple[int, int] | None,
    *,
    tz: str = "UTC",
    bed_s: int | None = None,
    rise_s: int | None = None,
) -> SleepAccounting:
    """TST, latency, WASO, efficiencies and midpoint from minute labels (§6.3).

    Requires ≥90% known labels, no unknown run >5 min and ≥1 sleep minute in the main
    ``window``. Latency and time-in-bed efficiency need the user-entered ``bed_s``
    (and ``rise_s``); without them they are null, never zero. TST is the lower bound
    (known sleep minutes); the upper bound adds unknown minutes (``extra['upper']``).
    """
    if window is None:
        return _all_insufficient("no_main_candidate")
    seg = _slice(labels, origin_s, *window)
    if seg.size == 0:
        return _all_insufficient("empty_window")
    known = seg != UNKNOWN
    if known.mean() < 0.9 or max_run(~known) > 5 or not (seg == SLEEP).any():
        return _all_insufficient("known labels <90%, unknown run >5 min, or no sleep minute")

    sleep_idx = np.flatnonzero(seg == SLEEP)
    on_min, off_min = int(sleep_idx[0]), int(sleep_idx[-1]) + 1
    onset = window[0] + on_min * 60
    final = window[0] + off_min * 60
    inner = seg[on_min:off_min]
    n_unknown = int((inner == UNKNOWN).sum())
    sleep_min = float((inner == SLEEP).sum())
    wake_min = float((inner == WAKE).sum())
    ev = "experimental"
    q: Quality = "low"

    tst = MetricResult(
        "total_sleep_time",
        sleep_min,
        "min",
        q,
        ev,
        extra={"lower": sleep_min, "upper": sleep_min + n_unknown},
    )
    waso = MetricResult(
        "wake_after_sleep_onset",
        wake_min,
        "min",
        q,
        ev,
        extra={"lower": wake_min, "upper": wake_min + n_unknown},
    )
    maint = MetricResult("sleep_maintenance_efficiency", 100 * sleep_min / (inner.size), "%", q, ev)
    mid_s = onset + (final - onset) / 2
    local = datetime.fromtimestamp(mid_s, ZoneInfo(tz))
    mid = MetricResult(
        "sleep_midpoint",
        local.hour + local.minute / 60 + local.second / 3600,
        "h",
        q,
        ev,
        extra={"utc_s": mid_s},
    )

    latency = insufficient("sleep_onset_latency", "min", ev, "bed_time_not_supplied")
    if bed_s is not None and bed_s <= onset:
        pre = _slice(labels, origin_s, bed_s, onset)
        if bed_s < origin_s or onset > origin_s + labels.size * 60 or (pre == UNKNOWN).any():
            latency = insufficient("sleep_onset_latency", "min", ev, "unknown_minutes_before_onset")
        else:
            latency = MetricResult("sleep_onset_latency", (onset - bed_s) / 60, "min", q, ev)
    if bed_s is not None and bed_s > onset:
        latency = insufficient("sleep_onset_latency", "min", ev, "bed_after_sleep_onset")
    eff = insufficient("sleep_efficiency", "%", ev, "diary_bed_and_rise_time_not_supplied")
    if bed_s is not None and rise_s is not None and rise_s > bed_s:
        observed = sleep_window_efficiency(labels, origin_s, (bed_s, rise_s))
        if bed_s > onset or rise_s < final:
            eff = insufficient("sleep_efficiency", "%", ev, "diary_does_not_enclose_sleep")
        elif observed.value is None:
            eff = insufficient("sleep_efficiency", "%", ev, "bed_interval_labels_incomplete")
        else:
            eff = MetricResult(
                "sleep_efficiency",
                100 * sleep_min / ((rise_s - bed_s) / 60),
                "%",
                q,
                ev,
                extra={
                    "time_in_bed_min": (rise_s - bed_s) / 60,
                    "lower": 100 * sleep_min / ((rise_s - bed_s) / 60),
                    "upper": 100 * (sleep_min + n_unknown) / ((rise_s - bed_s) / 60),
                },
            )
    return SleepAccounting(tst, latency, waso, eff, maint, mid, onset, final)


def sleep_duration_24h(
    labels: NDArray[np.int8], origin_s: int, interval: tuple[int, int], *, has_candidate: bool
) -> MetricResult:
    """``sleep_duration_24h``: sleep minutes (main sleep plus naps) in the accounting day.

    Needs ≥90% known labels and no unknown run >30 min; with no candidate the day is
    null rather than zero (§6.3).
    """
    ev = "experimental"
    seg = _slice(labels, origin_s, *interval)
    if seg.size == 0:
        return insufficient("sleep_duration_24h", "min", ev, "empty_interval")
    known = seg != UNKNOWN
    if known.mean() < 0.9 or max_run(~known) > 30:
        return insufficient("sleep_duration_24h", "min", ev, "labels_incomplete")
    if not has_candidate:
        return insufficient("sleep_duration_24h", "min", ev, "no_candidate")
    return MetricResult("sleep_duration_24h", float((seg == SLEEP).sum()), "min", "low", ev)


def sleep_regularity_index(
    labels: NDArray[np.int8], *, offset_changed: bool = False
) -> MetricResult:
    """``sleep_regularity_index`` (R18): ``200*A/N-100`` over the trailing 7x24 h.

    ``labels`` are minute labels (1/0, -1 unknown), at least 10080 long; the last 10080
    are used. Needs ≥5 of 6 day pairs with ≥80% paired minutes and ≥80% overall.
    """
    ev = "validated_elsewhere"
    if offset_changed:
        return insufficient("sleep_regularity_index", "points", ev, "timezone_offset_change")
    if labels.size < 7 * 1440:
        return insufficient("sleep_regularity_index", "points", ev, "less than 7 days")
    days = labels[-7 * 1440 :].reshape(7, 1440)
    a, b = days[:-1], days[1:]
    paired = (a != UNKNOWN) & (b != UNKNOWN)
    per_day = paired.mean(axis=1)
    if (per_day >= 0.8).sum() < 5 or paired.mean() < 0.8:
        return insufficient("sleep_regularity_index", "points", ev, "insufficient paired minutes")
    agree = ((a == b) & paired).sum()
    return MetricResult(
        "sleep_regularity_index",
        float(200 * agree / paired.sum() - 100),
        "points",
        "low",
        ev,
        ("experimental_sleep_labels",),
    )


def sleep_target(age_years: int | None, override_min: float | None = None) -> MetricResult:
    """``sleep_target``: 480 min default (Pulso convention), editable 420-540; adults only."""
    ev = "convention"
    if age_years is None or age_years < 18:
        return unsupported("sleep_target", "min", ev, "adult_profile_required")
    if override_min is None:
        return MetricResult("sleep_target", 480.0, "min", "low", ev, (CONVENTION_REASON,))
    if not 420 <= override_min <= 540:
        return insufficient("sleep_target", "min", ev, "override_outside_420_540")
    return MetricResult("sleep_target", float(override_min), "min", "low", ev, (CONVENTION_REASON,))


def sleep_shortfall_7d(
    daily_min: Sequence[float | None], target_min: float | Sequence[float]
) -> MetricResult:
    """``sleep_shortfall_7d``: ``sum(max(0, target-sleep))`` over 7 completed days.

    Any missing day gives null; surplus on one day never repays another.
    """
    ev = "convention"
    days = [d for d in daily_min if d is not None]
    if len(daily_min) != 7 or len(days) != 7:
        return insufficient("sleep_shortfall_7d", "min", ev, "seven_complete_days_required")
    targets = [float(target_min)] * 7 if isinstance(target_min, int | float) else list(target_min)
    total = sum(max(0.0, t - d) for t, d in zip(targets, days, strict=True))
    return MetricResult("sleep_shortfall_7d", total, "min", "low", ev)


CONVENTION_REASON = "pulso_convention_not_biological_need"


def _valid_target(value: float | None) -> bool:
    return value is not None and np.isfinite(value) and 420 <= value <= 540


def sleep_debt(daily_min: Sequence[float | None], target_min: float | None) -> MetricResult:
    """Decayed shortfall of the preceding seven main nights, oldest first (§6.7)."""
    if not _valid_target(target_min):
        return insufficient("sleep_debt", "min", "convention", "valid_sleep_target_required")
    if len(daily_min) != 7 or any(d is None or not np.isfinite(d) or d < 0 for d in daily_min):
        return insufficient("sleep_debt", "min", "convention", "seven_complete_nights_required")
    assert target_min is not None
    debt = sum(
        0.5**k * max(target_min - d, 0.0)
        for k, d in enumerate(reversed(daily_min))
        if d is not None
    )
    return MetricResult("sleep_debt", debt, "min", "low", "convention", (CONVENTION_REASON,))


def sleep_need(target_min: float | None, debt_min: float | None) -> MetricResult:
    """Adjusted planning target with repayment capped at one hour (§6.7)."""
    if not _valid_target(target_min):
        return insufficient("sleep_need", "min", "convention", "valid_sleep_target_required")
    if debt_min is not None and (not np.isfinite(debt_min) or debt_min < 0):
        return insufficient("sleep_need", "min", "convention", "sleep_debt_required")
    debt_available = debt_min is not None
    debt_min = debt_min if debt_available else 0.0
    assert target_min is not None and debt_min is not None
    return MetricResult(
        "sleep_need",
        target_min + min(debt_min, 60.0),
        "min",
        "low",
        "convention",
        (CONVENTION_REASON, *(() if debt_available else ("debt_not_yet_available",))),
        extra={"repayment_min": min(debt_min, 60.0)},
    )


def sleep_performance(tst_min: float | None, need_min: float | None) -> MetricResult:
    """Percent of the debt-adjusted target achieved, capped at 100 (§6.7)."""
    if need_min is None or not np.isfinite(need_min) or not 420 <= need_min <= 600:
        return insufficient(
            "sleep_performance", "%", "convention", "adjusted_sleep_target_required"
        )
    if tst_min is None or not np.isfinite(tst_min) or tst_min < 0:
        return insufficient("sleep_performance", "%", "convention", "main_night_sleep_required")
    return MetricResult(
        "sleep_performance",
        100 * min(tst_min / need_min, 1.0),
        "%",
        "low",
        "convention",
        (CONVENTION_REASON,),
        extra={"sleep_need_min": need_min, "total_sleep_time_min": tst_min},
    )


def sleep_window_efficiency(
    labels: NDArray[np.int8], origin_s: int, window: tuple[int, int] | None
) -> MetricResult:
    """Observed sleep as a fraction of the detected window, not time in bed (§6.3b)."""
    metric_id = "sleep_window_efficiency"
    if window is None:
        return insufficient(metric_id, "%", "convention", "no_main_candidate")
    start, end = window
    if end <= start or start < origin_s or end > origin_s + labels.size * 60:
        return insufficient(metric_id, "%", "convention", "complete_window_required")
    first = (start - origin_s) // 60
    last = (end - origin_s + 59) // 60
    seg = labels[first:last]
    minute_starts = origin_s + np.arange(first, last) * 60
    seconds = np.minimum(minute_starts + 60, end) - np.maximum(minute_starts, start)
    known = (seg == SLEEP) | (seg == WAKE)
    elapsed = end - start
    longest_gap = max((int(seconds[a:b].sum()) for a, b in runs(~known)), default=0)
    if seconds[known].sum() / elapsed < 0.9 or longest_gap > 300 or not (seg == SLEEP).any():
        return insufficient(metric_id, "%", "convention", "window_labels_incomplete_or_no_sleep")
    sleep_s = int(seconds[seg == SLEEP].sum())
    value = 100 * sleep_s / elapsed
    return MetricResult(
        metric_id,
        value,
        "%",
        "low",
        "convention",
        ("window_based_estimate",),
        extra={
            "lower": value,
            "upper": 100 * (sleep_s + int(seconds[~known].sum())) / elapsed,
            "window_min": elapsed / 60,
        },
    )
