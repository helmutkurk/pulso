"""Data quality and availability metrics (science.md §2). All are ``convention`` metrics."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np

from ._signal import (
    BoolArray,
    FloatArray,
    IntArray,
    MetricResult,
    Quality,
    insufficient,
    unsupported,
    valid_hr_mask,
)

EVIDENCE = "convention"
WEAR_UNKNOWN, WEAR_PROBABLE_ON, WEAR_ON, WEAR_OFF = 0, 1, 2, 3
SEGMENT_GAP_S = 300

SignalKind = Literal["hr", "motion", "rr"]


def wear_state(
    hr: FloatArray,
    events: Sequence[tuple[int, bool]] = (),
    record_present: BoolArray | None = None,
) -> tuple[IntArray, int]:
    """§2.1 per-second wear state and the count of ``off_hr_conflict`` seconds.

    ``events`` are decoded on/off events ``(second, is_on)``. An event applies until the next
    event within an uninterrupted history segment (a record gap >300 s ends propagation);
    explicit off beats HR. Without an event, valid HR gives ``probable_on`` else unknown.
    """
    n = hr.size
    present = np.ones(n, dtype=bool) if record_present is None else record_present
    hr_ok = valid_hr_mask(hr)
    state = np.where(hr_ok, WEAR_PROBABLE_ON, WEAR_UNKNOWN).astype(np.int64)
    # segment id: increments after any gap of >300 consecutive missing records
    seg = np.zeros(n, dtype=np.int64)
    gap = 0
    current = 0
    for i in range(n):
        if present[i]:
            gap = 0
        else:
            gap += 1
            if gap == SEGMENT_GAP_S + 1:
                current += 1
        seg[i] = current
    ordered = sorted(events)
    explicit = np.full(n, -1, dtype=np.int64)
    for k, (start, is_on) in enumerate(ordered):
        stop = ordered[k + 1][0] if k + 1 < len(ordered) else n
        start = max(start, 0)
        stop = min(stop, n)
        if start >= stop:
            continue
        changed = np.nonzero(seg[start:stop] != seg[start])[0]
        if changed.size:  # propagation ends at the first segment break after the event
            stop = start + int(changed[0])
        span = np.arange(start, stop)
        explicit[span] = WEAR_ON if is_on else WEAR_OFF
    state = np.where(explicit >= 0, explicit, state)
    conflicts = int(np.count_nonzero((explicit == WEAR_OFF) & hr_ok))
    return state, conflicts


def wear_minutes(state: IntArray) -> MetricResult:
    """`wear_minutes`: seconds ``on`` or ``probable_on`` divided by 60."""
    confirmed = int(np.count_nonzero(state == WEAR_ON))
    probable = int(np.count_nonzero(state == WEAR_PROBABLE_ON))
    off = int(np.count_nonzero(state == WEAR_OFF))
    unknown = int(np.count_nonzero(state == WEAR_UNKNOWN))
    total = confirmed + probable
    details = {
        "confirmed_min": confirmed / 60.0,
        "probable_min": probable / 60.0,
        "unknown_min": unknown / 60.0,
        "off_min": off / 60.0,
    }
    if total == 0 and off == 0:
        return insufficient("wear_minutes", "min", EVIDENCE, ("no_wear_evidence",))
    if total == 0:
        return MetricResult(
            "wear_minutes", 0.0, "min", "low", EVIDENCE, ("observed_off_only",), 0, details
        )
    quality: Quality = "low" if probable else "ok"
    reasons = ("probable_on_present",) if probable else ()
    return MetricResult(
        "wear_minutes", total / 60.0, "min", quality, EVIDENCE, reasons, total, details
    )


def _coverage(metric_id: str, valid: BoolArray, elapsed_seconds: int) -> MetricResult:
    if elapsed_seconds <= 0:
        return insufficient(metric_id, "%", EVIDENCE, ("empty_interval",))
    n_valid = int(np.count_nonzero(valid))
    return MetricResult(
        metric_id, 100.0 * n_valid / elapsed_seconds, "%", "ok", EVIDENCE, (), n_valid
    )


def hr_coverage_pct(
    hr: FloatArray, worn: BoolArray, elapsed_seconds: int | None = None
) -> MetricResult:
    """`hr_coverage_pct`: valid worn HR seconds over requested elapsed seconds."""
    valid = valid_hr_mask(hr) & worn
    return _coverage(
        "hr_coverage_pct", valid, hr.size if elapsed_seconds is None else elapsed_seconds
    )


def accel_coverage_pct(
    vector_valid: BoolArray,
    worn: BoolArray,
    semantics_known: bool,
    elapsed_seconds: int | None = None,
) -> MetricResult:
    """`accel_coverage_pct`: valid worn motion vectors; unsupported if semantics unknown."""
    if not semantics_known:
        return unsupported("accel_coverage_pct", "%", EVIDENCE, ("unknown_acceleration_semantics",))
    return _coverage(
        "accel_coverage_pct",
        vector_valid & worn,
        vector_valid.size if elapsed_seconds is None else elapsed_seconds,
    )


def union_length(
    starts: FloatArray, ends: FloatArray, window_start: float, window_end: float
) -> float:
    """Length of the union of ``[start,end)`` intervals clipped to the window."""
    lo = np.clip(starts, window_start, window_end)
    hi = np.clip(ends, window_start, window_end)
    keep = hi > lo
    if not keep.any():
        return 0.0
    order = np.argsort(lo[keep], kind="stable")
    lo, hi = lo[keep][order], hi[keep][order]
    total = 0.0
    cur_lo, cur_hi = float(lo[0]), float(hi[0])
    for a, b in zip(lo[1:], hi[1:], strict=True):
        if a > cur_hi:
            total += cur_hi - cur_lo
            cur_lo, cur_hi = float(a), float(b)
        else:
            cur_hi = max(cur_hi, float(b))
    return total + cur_hi - cur_lo


def rr_coverage_pct(
    rr_ms: FloatArray,
    beat_end_s: FloatArray,
    accepted: BoolArray,
    window_start: float,
    window_end: float,
    timing_verified: bool,
) -> MetricResult:
    """`rr_coverage_pct`: union of accepted ``[end-RR/1000,end)`` intervals over the window."""
    if not timing_verified:
        return unsupported("rr_coverage_pct", "%", EVIDENCE, ("rr_order_or_timing_unverified",))
    span = window_end - window_start
    if span <= 0:
        return insufficient("rr_coverage_pct", "%", EVIDENCE, ("empty_interval",))
    ends = beat_end_s[accepted]
    starts = ends - rr_ms[accepted] / 1000.0
    cov = 100.0 * union_length(starts, ends, window_start, window_end) / span
    return MetricResult("rr_coverage_pct", cov, "%", "ok", EVIDENCE, (), int(accepted.sum()))


def rr_density(
    n_original: int, n_accepted: int, elapsed_seconds: float
) -> tuple[MetricResult, MetricResult]:
    """`rr_density` (intervals/s) and `rr_retention_pct`; neither establishes continuity."""
    if elapsed_seconds <= 0 or n_original < 0:
        bad = insufficient("rr_density", "intervals/s", EVIDENCE, ("empty_interval",))
        return bad, insufficient("rr_retention_pct", "%", EVIDENCE, ("empty_interval",))
    density = MetricResult(
        "rr_density", n_original / elapsed_seconds, "intervals/s", "ok", EVIDENCE, (), n_original
    )
    if n_original == 0:
        retention = insufficient("rr_retention_pct", "%", EVIDENCE, ("no_original_intervals",))
    else:
        retention = MetricResult(
            "rr_retention_pct", 100.0 * n_accepted / n_original, "%", "ok", EVIDENCE, (), n_accepted
        )
    return density, retention


def rr_artifact_pct(n_flagged: int, n_original: int, order_verified: bool) -> MetricResult:
    """`rr_artifact_pct`: 100 * flagged / original; null without intervals or verified order."""
    if not order_verified:
        return unsupported("rr_artifact_pct", "%", EVIDENCE, ("rr_order_or_timing_unverified",))
    if n_original <= 0:
        return insufficient("rr_artifact_pct", "%", EVIDENCE, ("no_original_intervals",))
    return MetricResult(
        "rr_artifact_pct", 100.0 * n_flagged / n_original, "%", "ok", EVIDENCE, (), n_original
    )


def _display_quality(score: float) -> Quality:
    if score >= 95.0:
        return "ok"
    if score >= 80.0:
        return "low"
    return "insufficient"


def signal_quality_score(
    kind: SignalKind,
    coverage_pct: float,
    n_accepted: int = 0,
    n_original: int = 0,
) -> MetricResult:
    """`signal_quality_score`: HR/motion → coverage %; RR → coverage * retention fraction."""
    if kind == "rr":
        if n_original <= 0:
            return insufficient(
                "signal_quality_score", "points", EVIDENCE, ("no_original_intervals",)
            )
        score = coverage_pct * (n_accepted / n_original)
    else:
        score = coverage_pct
    return MetricResult(
        "signal_quality_score",
        score,
        "points",
        _display_quality(score),
        EVIDENCE,
        (),
        n_accepted,
        {"signal": kind},
    )


UNSUPPORTED_METRICS = {
    "blood_pressure": "unsupported_signal",
    "arrhythmia": "unsupported_signal",
    "temperature": "unsupported_signal",
    "apnea_hypopnea_index": "unsupported_signal",
    "stress_index": "not_standardized",
    "sdnn_24h": "invalid_duration_equivalence",
    "tdee": "unmodeled_energy_components",
}


def unsupported_metric(metric_id: str) -> MetricResult:
    """§12 capability answer: always null with its reason, whatever data is available."""
    return unsupported(metric_id, "", "unsupported", (UNSUPPORTED_METRICS[metric_id],))
