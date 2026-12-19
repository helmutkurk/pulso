"""Nightly HRV, respiration and SpO2 from WHOOP 5.0 history records (science.md §4.6, §5.2, §5.3).

Methods ported from LeonardSEO wearable5.0 (MIT License, (c) 2026 LeonardSEO; see
THIRD_PARTY_NOTICES.md): ``python/whoop5/experimental.py`` (``rmssd_ms``, ``_clean_rr``,
``respiratory_rate``, ``spo2_windows``) and the nightly aggregation of
``re/validate_own_strap.py`` (``night_metrics``). Their own-strap comparison against WHOOP's
values over 31 nights is single-subject external validation, so quality is never above low.

Inputs are history records ``(unix, rr_ms)`` in time order, one per record second, where RR are
the strap's millisecond words. RR inside a 5-min window are concatenated in record order, as in
the source; the 200 ms step filter is what rejects the joins of missing beats.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ._signal import FloatArray, MetricResult, insufficient, quantile

EVIDENCE = "validated_elsewhere"
EXTERNAL = "validated_external_5_0"
RR_MIN_MS = 300.0
RR_MAX_MS = 2000.0
MAX_STEP_MS = 200.0
MIN_DIFFS = 10
WINDOW_S = 300
MIN_HRV_WINDOWS = 6  # Pulso convention: 30 min of scored windows
RESP_WINDOW_S = 60.0
RESP_FS_HZ = 4.0
RESP_LO_HZ = 0.1
RESP_HI_HZ = 0.5
RESP_STEP_HZ = 0.005
MIN_RESP_WINDOWS = 10  # Pulso convention: 10 scored minutes
SPO2_MIN_PCT = 70
SPO2_MAX_PCT = 100
SPO2_MAX_GAP_S = 2
SPO2_MIN_VALID_S = 5

Record = tuple[int, Sequence[float]]


def range_valid(rr: Sequence[float]) -> list[float]:
    """Intervals inside 300-2000 ms (physiological range of the source filter)."""
    return [float(x) for x in rr if RR_MIN_MS <= x <= RR_MAX_MS]


def clean_rr(rr: Sequence[float]) -> list[float]:
    """Source ``_clean_rr``: drop out-of-range intervals and steps of 200 ms or more.

    The comparison is against the previous in-range interval, kept or not, so one artifact
    removes itself and the next interval only when that one also jumps.
    """
    out: list[float] = []
    previous: float | None = None
    for x in range_valid(rr):
        if previous is None or abs(x - previous) < MAX_STEP_MS:
            out.append(x)
        previous = x
    return out


def successive_diffs(rr: Sequence[float]) -> FloatArray:
    """Source ``rmssd_ms`` differences: consecutive in-range intervals, |step| < 200 ms."""
    values = np.asarray(range_valid(rr), dtype=np.float64)
    diffs = np.diff(values)
    kept: FloatArray = diffs[np.abs(diffs) < MAX_STEP_MS]
    return kept


@dataclass(frozen=True)
class WindowHRV:
    """Time-domain values of one 5-min window (``rmssd`` None below 10 differences)."""

    start: int
    n_rr: int
    n_diffs: int
    n_rejected: int
    rmssd: float | None
    sdnn: float | None
    pnn50: float | None


def window_hrv(start: int, rr: Sequence[float]) -> WindowHRV:
    """RMSSD (source method), SDNN of cleaned intervals and pNN50 on the same differences."""
    diffs = successive_diffs(rr)
    cleaned = clean_rr(rr)
    rejected = len(rr) - len(cleaned)
    if diffs.size < MIN_DIFFS:
        return WindowHRV(start, len(rr), int(diffs.size), rejected, None, None, None)
    rmssd = float(np.sqrt(np.mean(diffs**2)))
    sdnn = float(np.std(cleaned, ddof=1)) if len(cleaned) >= 2 else None
    pnn50 = float(100.0 * np.mean(np.abs(diffs) > 50.0))
    return WindowHRV(start, len(rr), int(diffs.size), rejected, rmssd, sdnn, pnn50)


def window_records(records: Sequence[Record], onset: int, end: int) -> dict[int, list[float]]:
    """RR of records in ``[onset, end)`` grouped by 5-min bin start (anchored at onset)."""
    bins: dict[int, list[float]] = {}
    for unix, values in records:
        if onset <= unix < end:
            start = onset + (unix - onset) // WINDOW_S * WINDOW_S
            bins.setdefault(start, []).extend(float(v) for v in values)
    return bins


@dataclass(frozen=True)
class NightHRV:
    rmssd: MetricResult
    ln_rmssd: MetricResult
    sdnn: MetricResult
    pnn50: MetricResult
    windows: tuple[WindowHRV, ...]


def nightly_hrv(records: Sequence[Record], onset: int, end: int) -> NightHRV:
    """Night value = median of 5-min window values over the main sleep window.

    Needs at least six scored windows (Pulso convention). Details carry window counts, the
    share of intervals removed by the artifact filter and the share of the window covered by
    accepted intervals (``rr_coverage_pct``, sum of cleaned RR over elapsed time).
    """
    bins = window_records(records, onset, end)
    windows = tuple(window_hrv(s, bins[s]) for s in sorted(bins))
    scored = [w for w in windows if w.rmssd is not None]
    total_rr = sum(w.n_rr for w in windows)
    rejected = sum(w.n_rejected for w in windows)
    cleaned_s = sum(sum(clean_rr(bins[s])) for s in bins) / 1000.0
    details: dict[str, float | int | str | bool | None] = {
        "window_count": len(scored),
        "windows_total": len(windows),
        "rr_artifact_pct": 100.0 * rejected / total_rr if total_rr else None,
        "rr_coverage_pct": min(100.0, 100.0 * cleaned_s / (end - onset)) if end > onset else None,
    }
    names = (("rmssd", "ms"), ("ln_rmssd", "ln(ms)"), ("sdnn", "ms"), ("pnn50", "%"))
    if len(scored) < MIN_HRV_WINDOWS:
        why = ("fewer_than_6_hrv_windows",)
        r, ln, sd, pn = (insufficient(i, u, EVIDENCE, why, len(scored)) for i, u in names)
        return NightHRV(r, ln, sd, pn, windows)
    n = len(scored)
    rmssd = float(np.median([w.rmssd for w in scored if w.rmssd is not None]))
    sdnn_values = [w.sdnn for w in scored if w.sdnn is not None]
    pnn_values = [w.pnn50 for w in scored if w.pnn50 is not None]
    flags = (EXTERNAL,)
    own = ("pulso_extension_not_externally_validated",)

    def result(metric: str, unit: str, value: float, reasons: tuple[str, ...]) -> MetricResult:
        return MetricResult(metric, value, unit, "low", EVIDENCE, reasons, n, details)

    ln = (
        result("ln_rmssd", "ln(ms)", math.log(rmssd), flags)
        if rmssd > 0
        else insufficient("ln_rmssd", "ln(ms)", EVIDENCE, ("zero_variability",), n)
    )
    return NightHRV(
        result("rmssd", "ms", rmssd, flags),
        ln,
        result("sdnn", "ms", float(np.median(sdnn_values)), own),
        result("pnn50", "%", float(np.median(pnn_values)), own),
        windows,
    )


# ---- respiratory rate from R-R (source ``respiratory_rate``) -------------------------------


def respiratory_rates(rr_ms: Sequence[float]) -> list[float | None]:
    """Breaths/min per consecutive 60-s window of beat time; None for sparse windows.

    Cleaned intervals are cumulatively timed, linearly resampled at 4 Hz, mean- and linearly
    detrended and Hann-windowed. Power from a direct DFT every 0.005 Hz on 0.1 Hz to
    min(0.5 Hz, half the window's mean beat rate), weighted by f^2, gives the peak.
    """
    rr = np.asarray(clean_rr(rr_ms), dtype=np.float64)
    if rr.size == 0:
        return []
    times = np.cumsum(rr) / 1000.0
    n = int(RESP_WINDOW_S * RESP_FS_HZ)
    m = np.arange(n, dtype=np.float64)
    hann = 0.5 - 0.5 * np.cos(2 * np.pi * m / (n - 1))
    out: list[float | None] = []
    start = 0.0
    while start + RESP_WINDOW_S <= times[-1]:
        end = start + RESP_WINDOW_S
        i, j = np.searchsorted(times, start), np.searchsorted(times, end)
        sel_t, sel_v = times[i:j], rr[i:j]
        rate: float | None = None
        if sel_t.size >= max(4, RESP_WINDOW_S / 3):
            ys = np.interp(start + m / RESP_FS_HZ, sel_t, sel_v)
            ys = ys - ys.mean()
            xm = (n - 1) / 2
            slope = float(np.sum((m - xm) * ys) / np.sum((m - xm) ** 2))
            ys = (ys - slope * (m - xm)) * hann
            top = min(RESP_HI_HZ, 0.5 * sel_t.size / RESP_WINDOW_S)
            steps = math.floor((top - RESP_LO_HZ) / RESP_STEP_HZ + 1e-9) + 1
            if steps > 0:
                freqs = RESP_LO_HZ + RESP_STEP_HZ * np.arange(steps)
                w = 2 * np.pi * freqs[:, None] / RESP_FS_HZ * m[None, :]
                power = ((np.cos(w) @ ys) ** 2 + (np.sin(w) @ ys) ** 2) * freqs**2
                if power.sum() > 0:
                    rate = float(freqs[int(np.argmax(power))] * 60.0)
        out.append(rate)
        start = end
    return out


def nightly_respiratory_rate(rr_ms: Sequence[float]) -> MetricResult:
    """Median of the 60-s window rates over the night; needs ten rated windows."""
    metric, unit = "respiratory_rate_sleep", "breaths/min"
    rates = [r for r in respiratory_rates(rr_ms) if r is not None]
    if len(rates) < MIN_RESP_WINDOWS:
        return insufficient(
            metric, unit, EVIDENCE, ("fewer_than_10_breathing_windows",), len(rates)
        )
    arr = np.asarray(rates)
    details = {"window_count": len(rates), "iqr": quantile(arr, 0.75) - quantile(arr, 0.25)}
    return MetricResult(
        metric, float(np.median(arr)), unit, "low", EVIDENCE, (EXTERNAL,), len(rates), details
    )


# ---- SpO2 from R18 byte 82 (source ``spo2_windows``) ---------------------------------------


@dataclass(frozen=True)
class SpO2Window:
    start: int
    end: int
    seconds: int
    valid_seconds: int
    percent: float | None


def spo2_windows(rows: Sequence[tuple[int, int]]) -> list[SpO2Window]:
    """Runs of nonzero byte-82 seconds (gaps <=2 s) with the median of their 70-100 values.

    A window needs at least five valid seconds; status codes outside 70-100 never count.
    """
    groups: list[list[tuple[int, int]]] = []
    for unix, raw in sorted(rows):
        if raw == 0:
            continue
        if groups and unix - groups[-1][-1][0] > SPO2_MAX_GAP_S:
            groups.append([])
        if not groups:
            groups.append([])
        groups[-1].append((unix, raw))
    out = []
    for g in groups:
        valid = [v for _, v in g if SPO2_MIN_PCT <= v <= SPO2_MAX_PCT]
        pct = float(np.median(valid)) if len(valid) >= SPO2_MIN_VALID_S else None
        out.append(SpO2Window(g[0][0], g[-1][0], len(g), len(valid), pct))
    return out


def nightly_spo2(rows: Sequence[tuple[int, int]]) -> MetricResult:
    """Mean of the window medians inside the main sleep window (source nightly value)."""
    metric, unit = "spo2_sleep", "%"
    windows = spo2_windows(rows)
    values = [w.percent for w in windows if w.percent is not None]
    if not values:
        why = "no_spo2_window" if not windows else "no_valid_spo2_window"
        return insufficient(metric, unit, EVIDENCE, (why,), 0)
    details = {"window_count": len(values), "windows_total": len(windows)}
    return MetricResult(
        metric, float(np.mean(values)), unit, "low", EVIDENCE, (EXTERNAL,), len(values), details
    )


def daily_rr_quality(records: Sequence[Record], elapsed_s: int) -> tuple[float, float] | None:
    """``(rr_coverage_pct, rr_artifact_pct)`` over a day of history records, or None.

    Coverage is the cleaned RR time over elapsed time (capped at 100); artifacts are intervals
    removed by the source filter over all intervals. Pulso convention, descriptive only.
    """
    rr = [float(v) for _, values in records for v in values]
    if not rr or elapsed_s <= 0:
        return None
    cleaned = clean_rr(rr)
    coverage = min(100.0, 100.0 * sum(cleaned) / 1000.0 / elapsed_s)
    return coverage, 100.0 * (len(rr) - len(cleaned)) / len(rr)
