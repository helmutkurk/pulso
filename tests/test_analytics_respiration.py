"""Synthetic recipes of science.md §5 (respiration)."""

from __future__ import annotations

import numpy as np
import pytest

from pulso.analytics import hrv, respiration
from pulso.analytics._signal import MetricResult
from tests.rr_synth import quiet_signals, recursive_rr, series_from_rr

N = 2400  # 40 min: eight 5-min windows


def _run(series: hrv.RRSeries, sleep_until: int = N) -> MetricResult:
    mask = hrv.rr_artifact_mask(series, 45)
    hr, angle, worn = quiet_signals(N)
    sleep = np.arange(N) < sleep_until
    return respiration.respiratory_rate_sleep(series, mask, hr, angle, worn, sleep, 0, N)


def test_respiratory_rate_sleep_15_per_minute() -> None:  # respiratory_rate_sleep
    res = _run(recursive_rr(N + 10.0, lf_ms=0.0, hf_ms=40.0))
    assert res.value == pytest.approx(15.0, abs=0.3)
    assert res.quality == "low" and res.details["window_count"] >= 3


def test_too_few_windows_is_null() -> None:
    res = _run(recursive_rr(N + 10.0, lf_ms=0.0, hf_ms=40.0), sleep_until=600)
    assert res.value is None and res.quality == "insufficient"


def test_flat_and_low_frequency_only_are_null() -> None:
    assert _run(series_from_rr([1000.0] * (N + 10))).value is None
    assert _run(_pure_lf()).value is None


def _pure_lf() -> hrv.RRSeries:
    """Intervals that are exactly a 0.10 Hz sinusoid of their own beat-end time.

    The recursive generator is not used here: its one-beat lag adds a 0.20 Hz harmonic of
    about 1.7 ms², which passes the §5 gate of 1 ms².
    """
    t, rr = 0.0, []
    while t < N + 10.0:
        x = 1000.0
        for _ in range(20):  # fixed point of x = 1000 + 40 sin(2 pi 0.1 (t + x/1000))
            x = 1000.0 + 40.0 * float(np.sin(2 * np.pi * 0.1 * (t + x / 1000.0)))
        t += x / 1000.0
        rr.append(x)
    return series_from_rr(rr)


def test_empty_and_unverified() -> None:
    assert _run(series_from_rr([])).value is None
    base = series_from_rr([1000.0] * 100)
    unverified = hrv.RRSeries(base.rr_ms, base.beat_end_s, base.run_id, False)
    assert _run(unverified).quality == "unsupported"
