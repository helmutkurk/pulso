"""Synthetic RR builders for HRV and respiration tests (invented signals only)."""

from __future__ import annotations

import numpy as np

from pulso.analytics.hrv import RRSeries


def series_from_rr(rr_ms: list[float] | np.ndarray, t0: float = 0.0, run: int = 0) -> RRSeries:
    rr = np.asarray(rr_ms, dtype=np.float64)
    ends = t0 + np.cumsum(rr) / 1000.0
    return RRSeries(rr, ends, np.full(rr.size, run, dtype=np.int64))


def recursive_rr(
    duration_s: float,
    lf_ms: float = 40.0,
    hf_ms: float = 20.0,
    lf_hz: float = 0.1,
    hf_hz: float = 0.25,
    t0: float = 0.0,
) -> RRSeries:
    """§4.4 recipe: ``x_i = 1000 + a*sin(2 pi f1 t_(i-1)) + b*sin(2 pi f2 t_(i-1))`` ms."""
    rr: list[float] = []
    ends: list[float] = []
    t = t0
    while t < t0 + duration_s:
        x = 1000.0 + lf_ms * np.sin(2 * np.pi * lf_hz * t) + hf_ms * np.sin(2 * np.pi * hf_hz * t)
        t += x / 1000.0
        rr.append(x)
        ends.append(t)
    n = len(rr)
    return RRSeries(np.asarray(rr), np.asarray(ends), np.zeros(n, dtype=np.int64))


def quiet_signals(n: int, hr: float = 60.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per-second HR, still orientation (unit gravity vectors, n x 3) and worn mask."""
    return np.full(n, hr), np.tile([0.0, 0.5, np.sqrt(0.75)], (n, 1)), np.ones(n, dtype=bool)
