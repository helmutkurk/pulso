"""Heart-rate variability (science.md §4): artifact mask, time-domain, nocturnal, LF/HF, DFA.

All intervals are *accepted pulse intervals* (not proven NN); HRV from this strap is a
pulse-derived estimate and ``quality`` is never better than ``low``. RR is never filled,
interpolated or joined across gaps.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ._signal import (
    BoolArray,
    FloatArray,
    IntArray,
    MetricResult,
    band_integral,
    insufficient,
    mean_angle_change,
    quantile,
    trapezoid,
    unsupported,
    valid_hr_mask,
    valid_rows,
)
from .quality import union_length

WINDOW_S = 300
EVIDENCE = "experimental"
RR_MIN_MS = 300.0
RR_MAX_MS = 2000.0
MAX_FILTER_ITERATIONS = 20
LF_BAND = (0.04, 0.15)
HF_BAND = (0.15, 0.40)
UNVERIFIED = "rr_order_or_timing_unverified"


@dataclass(frozen=True)
class RRSeries:
    """Decoded RR intervals with verified ordering.

    ``run_id`` labels uninterrupted runs of consecutive unique intervals; intervals with
    different ids are never adjacent. ``beat_end_s`` is the verified beat-end time.
    """

    rr_ms: FloatArray
    beat_end_s: FloatArray
    run_id: IntArray
    order_verified: bool = True
    require_complete_run: bool = False

    @property
    def size(self) -> int:
        return int(self.rr_ms.size)

    @property
    def start_s(self) -> FloatArray:
        return self.beat_end_s - self.rr_ms / 1000.0


@dataclass(frozen=True)
class ArtifactMask:
    """§4.1 result aligned to the original intervals."""

    accepted: BoolArray
    flagged: BoolArray
    neighbor_unchecked: BoolArray
    threshold_q: float | None
    reason: str | None = None
    age_extrapolated: bool = False


def karlsson_threshold(age: float) -> tuple[float, bool]:
    """Adult Karlsson threshold ``0.40-(min(age,75)-15)*0.20/60``; True if extrapolated."""
    return 0.40 - (min(age, 75.0) - 15.0) * (0.20 / 60.0), age > 75.0


def rr_artifact_mask(series: RRSeries, age: float | None) -> ArtifactMask:
    """`rr_artifact_mask` (§4.1): range check plus iterated Karlsson neighbour filter.

    Invalid entries (nonfinite or outside 300-2000 ms) split runs. Interior survivors are
    marked when ``|RR-m|>q*m`` with m the mean of the surviving neighbours, iterated up to
    20 times with simultaneous removal. Run endpoints get only the range check and are
    flagged ``neighbor_unchecked`` (excluded from HRV). Missing age → no mask (reason set).
    """
    n = series.size
    none = np.zeros(n, dtype=bool)
    if age is None or not np.isfinite(age):
        return ArtifactMask(none, none.copy(), none.copy(), None, "age_missing")
    if age < 18:
        return ArtifactMask(none, none.copy(), none.copy(), None, "age_below_18")
    if not series.order_verified:
        return ArtifactMask(none, none.copy(), none.copy(), None, UNVERIFIED)
    if np.any(np.diff(series.beat_end_s) <= 0):
        return ArtifactMask(none, none.copy(), none.copy(), None, "rr_not_time_sorted")
    q, extrapolated = karlsson_threshold(age)
    rr = series.rr_ms
    with np.errstate(invalid="ignore"):
        invalid = ~np.isfinite(rr) | (rr < RR_MIN_MS) | (rr > RR_MAX_MS)
    flagged = invalid.copy()
    unchecked = np.zeros(n, dtype=bool)
    # subruns: consecutive valid entries sharing a run id
    i = 0
    while i < n:
        if invalid[i]:
            i += 1
            continue
        j = i + 1
        while j < n and not invalid[j] and series.run_id[j] == series.run_id[i]:
            j += 1
        idx = np.arange(i, j)
        unchecked[idx[0]] = unchecked[idx[-1]] = True
        alive = idx.copy()
        for _ in range(MAX_FILTER_ITERATIONS):
            if alive.size < 3:
                break
            vals = rr[alive]
            m = (vals[:-2] + vals[2:]) / 2.0
            bad = np.abs(vals[1:-1] - m) > q * m
            if not bad.any():
                break
            flagged[alive[1:-1][bad]] = True
            keep = np.ones(alive.size, dtype=bool)
            keep[1:-1] = ~bad
            alive = alive[keep]
        i = j
    accepted = ~flagged & ~unchecked
    return ArtifactMask(accepted, flagged, unchecked, q, age_extrapolated=extrapolated)


def adjacent_pairs(series: RRSeries, accepted: BoolArray) -> tuple[IntArray, IntArray]:
    """Index pairs ``(i, i+1)`` where both intervals are accepted and consecutive in one run."""
    if series.size < 2:
        empty = np.empty(0, dtype=np.int64)
        return empty, empty
    ok = accepted[:-1] & accepted[1:] & (series.run_id[:-1] == series.run_id[1:])
    first = np.nonzero(ok)[0].astype(np.int64)
    return first, first + 1


# ---- primitive arithmetic (no window gate) -------------------------------------------------


def rmssd_ms(first: FloatArray, second: FloatArray) -> float:
    """sqrt(mean of squared successive differences over adjacent accepted pairs)."""
    return float(np.sqrt(np.mean((second - first) ** 2)))


def sdnn_ms(x: FloatArray) -> float:
    """Sample standard deviation (divisor n-1) of accepted intervals."""
    return float(np.std(x, ddof=1))


def pnn50_pct(first: FloatArray, second: FloatArray) -> float:
    """100 * share of adjacent differences strictly greater than 50 ms."""
    return float(100.0 * np.mean(np.abs(second - first) > 50.0))


# ---- shared resting-window gate (§4.2) -----------------------------------------------------


@dataclass(frozen=True)
class WindowGate:
    """Outcome of the §4.2 gate with all actual counts."""

    passed: bool
    quality: str
    reasons: tuple[str, ...]
    start_s: int
    n_original: int = 0
    n_accepted: int = 0
    n_pairs: int = 0
    flagged_pct: float | None = None
    rr_coverage_pct: float = 0.0
    max_rr_gap_s: float = 0.0
    hr_coverage_pct: float = 0.0
    motion_coverage_pct: float = 0.0
    angle_change: float | None = None
    idx: IntArray = field(default_factory=lambda: np.empty(0, dtype=np.int64))
    accepted_idx: IntArray = field(default_factory=lambda: np.empty(0, dtype=np.int64))


def _max_uncovered_gap(starts: FloatArray, ends: FloatArray, lo: float, hi: float) -> float:
    a = np.clip(starts, lo, hi)
    b = np.clip(ends, lo, hi)
    keep = b > a
    if not keep.any():
        return hi - lo
    a, b = a[keep], b[keep]
    order = np.argsort(a, kind="stable")
    a, b = a[order], b[order]
    cursor = lo
    worst = 0.0
    for s, e in zip(a, b, strict=True):
        worst = max(worst, float(s) - cursor)
        cursor = max(cursor, float(e))
    return max(worst, hi - cursor)


def window_gate(
    series: RRSeries,
    mask: ArtifactMask,
    start_s: int,
    hr: FloatArray,
    angle: FloatArray,
    worn: BoolArray,
) -> WindowGate:
    """§4.2 shared resting-window gate for the 300-s window ``[start_s, start_s+300)``.

    ``hr``/``angle``/``worn`` are per-second arrays on the same time origin as the RR.
    Intervals belong to the window when their start time lies inside it.
    """
    end_s = start_s + WINDOW_S
    if not series.order_verified:
        return WindowGate(False, "unsupported", (UNVERIFIED,), start_s)
    if mask.reason is not None:
        return WindowGate(False, "unsupported", (mask.reason,), start_s)
    if start_s < 0 or end_s > hr.size or end_s > angle.shape[0] or end_s > worn.size:
        return WindowGate(False, "insufficient", ("window_outside_signal",), start_s)
    starts = series.start_s
    idx = np.nonzero((starts >= start_s) & (starts < end_s))[0].astype(np.int64)
    acc_idx = idx[mask.accepted[idx]]
    n_orig = int(idx.size)
    flagged_pct = 100.0 * int(mask.flagged[idx].sum()) / n_orig if n_orig else None
    # Coverage intersects every accepted interval with the window, straddling ones included.
    a_starts, a_ends = starts[mask.accepted], series.beat_end_s[mask.accepted]
    cov = 100.0 * union_length(a_starts, a_ends, float(start_s), float(end_s)) / WINDOW_S
    gap = _max_uncovered_gap(a_starts, a_ends, float(start_s), float(end_s))
    first, second = adjacent_pairs(series, mask.accepted)
    in_win = np.zeros(series.size, dtype=bool)
    in_win[idx] = True
    n_pairs = int(np.count_nonzero(in_win[first] & in_win[second]))
    hr_cov = 100.0 * float(np.count_nonzero(valid_hr_mask(hr[start_s:end_s]))) / WINDOW_S
    ang_w = angle[start_s:end_s]
    motion_cov = 100.0 * float(np.count_nonzero(valid_rows(ang_w))) / WINDOW_S
    change = mean_angle_change(ang_w)
    worn_pct = 100.0 * float(np.count_nonzero(worn[start_s:end_s])) / WINDOW_S
    reasons: list[str] = []
    if idx.size and np.unique(series.run_id[idx]).size != 1:
        reasons.append("rr_window_crosses_runs")
    if series.require_complete_run and idx.size:
        run = series.run_id[idx[0]]
        members = series.run_id == run
        if np.min(starts[members]) > start_s + 0.001 or np.max(series.beat_end_s[members]) < end_s:
            reasons.append("rr_window_outside_live_run")
    if worn_pct < 90.0:
        reasons.append("wear_not_known")
    if hr_cov < 90.0:
        reasons.append("hr_coverage_below_90pct")
    if cov < 90.0:
        reasons.append("rr_coverage_below_90pct")
    if acc_idx.size < 240:
        reasons.append("fewer_than_240_accepted_intervals")
    if n_pairs < 200:
        reasons.append("fewer_than_200_adjacent_pairs")
    if gap > 5.0:
        reasons.append("rr_gap_over_5s")
    if flagged_pct is None or flagged_pct > 5.0:
        reasons.append("more_than_5pct_flagged")
    if motion_cov < 90.0:
        reasons.append("motion_coverage_below_90pct")
    elif change is None or change > 1.0:
        reasons.append("not_quiet")
    passed = not reasons
    return WindowGate(
        passed,
        "low" if passed else "insufficient",
        tuple(reasons),
        start_s,
        n_orig,
        int(acc_idx.size),
        n_pairs,
        flagged_pct,
        cov,
        gap,
        hr_cov,
        motion_cov,
        change,
        idx,
        acc_idx,
    )


def _gate_counts(g: WindowGate) -> dict[str, float | int | None]:
    return {
        "n_original": g.n_original,
        "n_accepted": g.n_accepted,
        "n_pairs": g.n_pairs,
        "flagged_pct": g.flagged_pct,
        "rr_coverage_pct": g.rr_coverage_pct,
        "max_rr_gap_s": g.max_rr_gap_s,
        "start_s": g.start_s,
    }


def hrv_window_metrics(
    series: RRSeries,
    mask: ArtifactMask,
    start_s: int,
    hr: FloatArray,
    angle: FloatArray,
    worn: BoolArray,
) -> tuple[WindowGate, dict[str, MetricResult]]:
    """`rmssd`, `ln_rmssd`, `sdnn`, `pnn50` for one 300-s window passing the §4.2 gate."""
    gate = window_gate(series, mask, start_s, hr, angle, worn)
    ids = {"rmssd": "ms", "ln_rmssd": "ln(ms)", "sdnn": "ms", "pnn50": "%"}
    if not gate.passed:
        build = unsupported if gate.quality == "unsupported" else insufficient
        return gate, {
            k: build(k, u, EVIDENCE, gate.reasons, gate.n_accepted) for k, u in ids.items()
        }
    first_i, second_i = adjacent_pairs(series, mask.accepted)
    in_win = np.zeros(series.size, dtype=bool)
    in_win[gate.idx] = True
    sel = in_win[first_i] & in_win[second_i]
    a, b = series.rr_ms[first_i[sel]], series.rr_ms[second_i[sel]]
    details = _gate_counts(gate)
    n = gate.n_accepted
    flags = ("age_extrapolation",) if mask.age_extrapolated else ()
    rmssd = rmssd_ms(a, b)
    out = {
        "rmssd": MetricResult("rmssd", rmssd, "ms", "low", EVIDENCE, flags, n, details),
        "sdnn": MetricResult(
            "sdnn",
            sdnn_ms(series.rr_ms[gate.accepted_idx]),
            "ms",
            "low",
            EVIDENCE,
            flags,
            n,
            details,
        ),
        "pnn50": MetricResult("pnn50", pnn50_pct(a, b), "%", "low", EVIDENCE, flags, n, details),
        "ln_rmssd": ln_rmssd(rmssd, n, details),
    }
    return gate, out


def ln_rmssd(
    rmssd: float, n: int = 0, details: dict[str, float | int | None] | None = None
) -> MetricResult:
    """`ln_rmssd`: ``ln(RMSSD/1 ms)``; zero RMSSD → null with ``zero_variability``."""
    if rmssd <= 0.0:
        return insufficient("ln_rmssd", "ln(ms)", EVIDENCE, ("zero_variability",), n)
    return MetricResult(
        "ln_rmssd", float(np.log(rmssd)), "ln(ms)", "low", EVIDENCE, (), n, details or {}
    )


# ---- nocturnal selector (§4.3) -------------------------------------------------------------


def nocturnal_hrv(
    series: RRSeries,
    mask: ArtifactMask,
    hr: FloatArray,
    angle: FloatArray,
    worn: BoolArray,
    sleep: BoolArray,
    onset: int,
    end: int,
) -> tuple[MetricResult, MetricResult]:
    """`nocturnal_rmssd`, `nocturnal_ln_rmssd` (§4.3): last eligible window of the final 90 min.

    Windows are anchored to ``onset`` and lie wholly in the final 90 min of ``[onset, end)``.
    Eligible: passes §4.2, all minutes sleep, HR IQR <=5 bpm, first/last 60-s median HR
    differ by <=5 bpm. Needs >=3 eligible windows; the LAST one is returned.
    """
    names = (("nocturnal_rmssd", "ms"), ("nocturnal_ln_rmssd", "ln(ms)"))
    region_start = end - 90 * 60
    eligible: list[tuple[int, WindowGate, dict[str, MetricResult]]] = []
    start = onset
    while start + WINDOW_S <= end:
        if start >= region_start and start + WINDOW_S <= min(hr.size, sleep.size):
            sl = slice(start, start + WINDOW_S)
            if sleep[sl].all():
                gate, res = hrv_window_metrics(series, mask, start, hr, angle, worn)
                h = hr[sl][valid_hr_mask(hr[sl])]
                if gate.passed and h.size and res["rmssd"].value is not None:
                    iqr = quantile(h, 0.75) - quantile(h, 0.25)
                    head, tail = hr[start : start + 60], hr[start + 240 : start + 300]
                    hv, tv = head[valid_hr_mask(head)], tail[valid_hr_mask(tail)]
                    stable = (
                        hv.size > 0
                        and tv.size > 0
                        and abs(float(np.median(hv)) - float(np.median(tv))) <= 5.0
                    )
                    if iqr <= 5.0 and stable:
                        eligible.append((start, gate, res))
        start += WINDOW_S
    if len(eligible) < 3:
        why = ("fewer_than_3_eligible_windows",)
        return tuple(  # type: ignore[return-value]
            insufficient(i, u, EVIDENCE, why, len(eligible)) for i, u in names
        )
    sel_start, gate, res = eligible[-1]
    details = {
        **_gate_counts(gate),
        "eligible_windows": len(eligible),
        "selected_start_s": sel_start,
    }
    r = res["rmssd"]
    ln = res["ln_rmssd"]
    return (
        MetricResult(
            "nocturnal_rmssd", r.value, "ms", r.quality, EVIDENCE, r.reasons, r.n, details
        ),
        MetricResult(
            "nocturnal_ln_rmssd",
            ln.value,
            "ln(ms)",
            ln.quality,
            EVIDENCE,
            ln.reasons,
            ln.n,
            details,
        ),
    )


# ---- Lomb-Scargle spectrum (§4.4) ----------------------------------------------------------

_FREQ = np.arange(1, 751, dtype=np.float64) / 1500.0


def lomb_scargle_psd(t: FloatArray, y: FloatArray) -> tuple[FloatArray, FloatArray, float] | None:
    """Variance-normalised Lomb-Scargle spectrum of detrended RR on the Pulso grid.

    Returns ``(freq_hz, S_ms2_per_hz, v)`` or None when a frequency has a degenerate
    denominator. ``y`` is detrended by an intercept + time slope; S integrates to ``v``.
    """
    t0 = t - t.mean()
    design = np.column_stack((np.ones_like(t0), t0))
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ coef
    v = float(np.mean(resid**2))
    if v <= 1e-12:
        return _FREQ, np.zeros_like(_FREQ), 0.0
    w = 2.0 * np.pi * _FREQ[:, None]
    arg = 2.0 * w * t0[None, :]
    tau = np.arctan2(np.sin(arg).sum(axis=1), np.cos(arg).sum(axis=1)) / (2.0 * w[:, 0])
    phase = w * (t0[None, :] - tau[:, None])
    c, s = np.cos(phase), np.sin(phase)
    cc, ss = (c**2).sum(axis=1), (s**2).sum(axis=1)
    band = (LF_BAND[0] - 1e-9 <= _FREQ) & (HF_BAND[1] + 1e-9 >= _FREQ)
    if (cc[band] <= 1e-12).any() or (ss[band] <= 1e-12).any():
        return None
    # Degenerate frequencies outside the needed bands carry no power.
    usable = (cc > 1e-12) & (ss > 1e-12)
    power = np.zeros_like(_FREQ)
    power[usable] = 0.5 * (
        (resid @ c[usable].T) ** 2 / cc[usable] + (resid @ s[usable].T) ** 2 / ss[usable]
    )
    integral = trapezoid(power, _FREQ)
    if integral <= 0:
        return None
    return _FREQ, power * v / integral, v


@dataclass(frozen=True)
class SpectralWindow:
    """§4.4 outcome for one window: gate, spectrum and band results."""

    gate: WindowGate
    reasons: tuple[str, ...]
    freq: FloatArray
    psd: FloatArray
    variance: float
    lf_power: MetricResult
    hf_power: MetricResult
    lf_hf_ratio: MetricResult

    @property
    def passed(self) -> bool:
        return not self.reasons and self.gate.passed


def spectral_window(
    series: RRSeries,
    mask: ArtifactMask,
    start_s: int,
    hr: FloatArray,
    angle: FloatArray,
    worn: BoolArray,
) -> SpectralWindow:
    """`lf_power`, `hf_power`, `lf_hf_ratio` for one 300-s window (§4.4).

    Extra gates over §4.2: >=95% RR coverage, <=2% flagged, max RR gap <=3 s, >=240 accepted
    points, and first/last 60-s mean RR within 10% of the window mean.
    """
    gate = window_gate(series, mask, start_s, hr, angle, worn)
    empty = np.empty(0)
    ids = (("lf_power", "ms^2"), ("hf_power", "ms^2"), ("lf_hf_ratio", ""))

    def fail(reasons: tuple[str, ...]) -> SpectralWindow:
        build = unsupported if gate.quality == "unsupported" else insufficient
        lf, hf, ratio = (build(i, u, EVIDENCE, reasons, gate.n_accepted) for i, u in ids)
        return SpectralWindow(gate, reasons, empty, empty, 0.0, lf, hf, ratio)

    if not gate.passed:
        return fail(gate.reasons)
    reasons: list[str] = []
    if gate.rr_coverage_pct < 95.0:
        reasons.append("rr_coverage_below_95pct")
    if gate.flagged_pct is not None and gate.flagged_pct > 2.0:
        reasons.append("more_than_2pct_flagged")
    if gate.max_rr_gap_s > 3.0:
        reasons.append("rr_gap_over_3s")
    ai = gate.accepted_idx
    ends = series.beat_end_s[ai]
    rr = series.rr_ms[ai]
    head = rr[ends < start_s + 60]
    tail = rr[ends >= start_s + WINDOW_S - 60]
    if head.size == 0 or tail.size == 0:
        reasons.append("window_edges_empty")
    elif abs(head.mean() - tail.mean()) > 0.10 * rr.mean():
        reasons.append("nonstationary_mean_rr")
    if reasons:
        return fail(tuple(reasons))
    spec = lomb_scargle_psd(ends, rr)
    if spec is None:
        return fail(("degenerate_spectrum",))
    freq, psd, v = spec
    lf = band_integral(freq, psd, *LF_BAND)
    hf = band_integral(freq, psd, *HF_BAND)
    n = gate.n_accepted
    flags = ("review_large_power",) if max(lf, hf) > 10000.0 else ()
    details = _gate_counts(gate)
    lf_r = MetricResult("lf_power", lf, "ms^2", "low", EVIDENCE, flags, n, details)
    hf_r = MetricResult("hf_power", hf, "ms^2", "low", EVIDENCE, flags, n, details)
    if hf > 1e-6:
        ratio = MetricResult("lf_hf_ratio", lf / hf, "", "low", EVIDENCE, flags, n, details)
    else:
        ratio = insufficient("lf_hf_ratio", "", EVIDENCE, ("hf_power_too_small",), n)
    return SpectralWindow(gate, (), freq, psd, v, lf_r, hf_r, ratio)


# ---- DFA alpha1 (§4.5) ---------------------------------------------------------------------


def dfa_alpha1(rr_ms: FloatArray, accepted: BoolArray | None = None) -> MetricResult:
    """`dfa_alpha1` (§4.5) for one complete consecutive accepted RR run.

    Needs >=200 intervals and >=120 s; any non-accepted interior beat (``accepted`` False)
    gives null. F(s) for s=4..16 uses blocks from both ends; alpha1 is the OLS slope of
    ``ln F`` on ``ln s``. ``R²<0.90`` lowers quality. Constant input → null.
    """
    metric = "dfa_alpha1"
    n = int(rr_ms.size)
    if accepted is not None and not bool(np.all(accepted)):
        return insufficient(metric, "", EVIDENCE, ("interior_beat_missing_or_flagged",), n)
    if n < 200 or float(rr_ms.sum()) / 1000.0 < 120.0:
        return insufficient(metric, "", EVIDENCE, ("fewer_than_200_intervals_or_120s",), n)
    y = np.cumsum(rr_ms - rr_ms.mean())
    scales = np.arange(4, 17)
    logf = np.empty(scales.size)
    for k, s in enumerate(scales):
        blocks = n // s
        usable = blocks * s
        segs = [y[:usable].reshape(blocks, s), y[n - usable :].reshape(blocks, s)]
        x = np.arange(s, dtype=np.float64)
        design = np.column_stack((np.ones(s), x))
        proj = design @ np.linalg.pinv(design)
        sq = 0.0
        for seg in segs:
            res = seg - seg @ proj.T
            sq += float((res**2).sum())
        f = np.sqrt(sq / (2 * usable))
        if f <= 1e-12:
            return insufficient(metric, "", EVIDENCE, ("zero_fluctuation",), n)
        logf[k] = np.log(f)
    logs = np.log(scales.astype(np.float64))
    slope, intercept = np.polyfit(logs, logf, 1)
    pred = slope * logs + intercept
    ss_res = float(((logf - pred) ** 2).sum())
    ss_tot = float(((logf - logf.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    reasons: tuple[str, ...] = ()
    if r2 < 0.90:
        reasons = ("r2_below_0.90",)
    if not 0.0 <= slope <= 2.0:
        reasons = (*reasons, "outside_usual_range")
    return MetricResult(metric, float(slope), "", "low", EVIDENCE, reasons, n, {"r2": float(r2)})


DFA_WINDOW_S = 120.0
DFA_STEP_S = 5.0


def dfa_alpha1_windows(series: RRSeries, mask: ArtifactMask) -> list[tuple[float, MetricResult]]:
    """`dfa_alpha1` series (§4.5) as ``(window_center_s, result)`` pairs, advanced by 5 s.

    Each window starts at the first beat of a 5-s grid position and takes consecutive beats of
    one run until they add up to 120 s; the label is the center of that span. A run shorter
    than 120 s yields nothing; a flagged or unchecked beat inside a window gives a null.
    """
    if not series.order_verified or mask.reason is not None or series.size == 0:
        return []
    out: list[tuple[float, MetricResult]] = []
    starts = series.start_s
    for run in np.unique(series.run_id):
        idx = np.nonzero(series.run_id == run)[0]
        total = np.concatenate(([0.0], np.cumsum(series.rr_ms[idx]) / 1000.0))
        grid = float(starts[idx[0]])
        while True:
            first = int(np.searchsorted(starts[idx], grid))
            if first >= idx.size:
                break
            stop = int(np.searchsorted(total, total[first] + DFA_WINDOW_S - 1e-9))
            if stop > idx.size:
                break
            sel = idx[first:stop]
            center = (float(starts[sel[0]]) + float(series.beat_end_s[sel[-1]])) / 2.0
            out.append((center, dfa_alpha1(series.rr_ms[sel], mask.accepted[sel])))
            grid += DFA_STEP_S
    return out
