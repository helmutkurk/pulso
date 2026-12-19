"""Respiration estimate from respiratory sinus arrhythmia (science.md §5).

`respiratory_rate_sleep` is a single-HF-peak spectral estimate on sleep-labelled 5-min
windows. It is experimental, not measured airflow, and never better than ``low`` quality.
"""

from __future__ import annotations

import numpy as np

from ._signal import (
    BoolArray,
    FloatArray,
    MetricResult,
    band_integral,
    insufficient,
    quantile,
    unsupported,
)
from .hrv import (
    HF_BAND,
    UNVERIFIED,
    WINDOW_S,
    ArtifactMask,
    RRSeries,
    spectral_window,
)

METRIC = "respiratory_rate_sleep"
UNIT = "breaths/min"
EVIDENCE = "experimental"
EDGE_HZ = 0.01
PEAK_HALF_WIDTH_HZ = 0.03
MIN_PEAK_TO_MEDIAN = 5.0
MIN_HF_POWER = 1.0
MIN_WINDOWS = 3
MIN_SPAN_S = 30 * 60
MAX_IQR = 3.0


def window_breathing_hz(freq: FloatArray, psd: FloatArray) -> tuple[float | None, str | None]:
    """Peak frequency of the HF band for one spectrum, or ``(None, reason)``.

    The peak is the maximum of ``S`` on 0.15-0.40 Hz (earliest grid point on ties). It must
    lie >0.01 Hz from both search edges, carry >=50% of the HF power within +-0.03 Hz, reach
    >=5x the HF median and the HF power must be >=1 ms².
    """
    lo, hi = HF_BAND
    band = (freq >= lo - 1e-9) & (freq <= hi + 1e-9)
    f_b, s_b = freq[band], psd[band]
    if f_b.size == 0:
        return None, "empty_hf_band"
    k = int(np.argmax(s_b))
    f_star, peak = float(f_b[k]), float(s_b[k])
    if peak <= 0.0:
        return None, "no_hf_power"
    if f_star - lo <= EDGE_HZ + 1e-9 or hi - f_star <= EDGE_HZ + 1e-9:
        return None, "peak_at_search_edge"
    total = band_integral(freq, psd, lo, hi)
    if total < MIN_HF_POWER:
        return None, "hf_power_below_1ms2"
    near = band_integral(
        freq, psd, max(lo, f_star - PEAK_HALF_WIDTH_HZ), min(hi, f_star + PEAK_HALF_WIDTH_HZ)
    )
    if near < 0.5 * total:
        return None, "peak_not_dominant"
    median = float(np.median(s_b))
    if median > 0.0 and peak / median < MIN_PEAK_TO_MEDIAN:
        return None, "peak_to_median_below_5"
    return f_star, None


def respiratory_rate_sleep(
    series: RRSeries,
    mask: ArtifactMask,
    hr: FloatArray,
    angle: FloatArray,
    worn: BoolArray,
    sleep: BoolArray,
    onset: int,
    end: int,
) -> MetricResult:
    """`respiratory_rate_sleep` (§5): median of >=3 accepted windows spanning >=30 min.

    Windows are 300-s, anchored to ``onset`` and wholly inside the main sleep episode
    ``[onset, end)``; every second must be sleep-labelled and the window must pass the §4.4
    spectral gate. Value is ``60*f*`` per window; the nightly value is their median with
    IQR and count in ``details``. IQR >3 breaths/min is insufficient, not averaged.
    """
    if not series.order_verified or mask.reason is not None:
        return unsupported(METRIC, UNIT, EVIDENCE, (mask.reason or UNVERIFIED,))
    limit = min(end, hr.size, sleep.size)
    rates: list[float] = []
    starts: list[int] = []
    start = onset
    while start + WINDOW_S <= limit:
        if sleep[start : start + WINDOW_S].all():
            win = spectral_window(series, mask, start, hr, angle, worn)
            if win.passed:
                f_star, _ = window_breathing_hz(win.freq, win.psd)
                if f_star is not None:
                    rates.append(60.0 * f_star)
                    starts.append(start)
        start += WINDOW_S
    n = len(rates)
    if n < MIN_WINDOWS:
        return insufficient(METRIC, UNIT, EVIDENCE, ("fewer_than_3_accepted_windows",), n)
    span = starts[-1] + WINDOW_S - starts[0]
    if span < MIN_SPAN_S:
        return insufficient(METRIC, UNIT, EVIDENCE, ("accepted_windows_span_under_30min",), n)
    arr = np.asarray(rates)
    iqr = quantile(arr, 0.75) - quantile(arr, 0.25)
    details = {"window_count": n, "iqr": iqr, "span_s": span}
    if iqr > MAX_IQR:
        return MetricResult(
            METRIC,
            None,
            UNIT,
            "insufficient",
            EVIDENCE,
            ("spectral_inconsistency_iqr_over_3",),
            n,
            details,
        )
    return MetricResult(METRIC, float(np.median(arr)), UNIT, "low", EVIDENCE, (), n, details)
