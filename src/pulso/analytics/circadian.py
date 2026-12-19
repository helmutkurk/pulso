"""Circadian pattern estimates (science.md §10, R33, R34).

Metric ids: ``hr_cosinor_mesor``, ``hr_cosinor_amplitude``, ``hr_cosinor_acrophase``
(§10.1), ``interdaily_stability``, ``intradaily_variability`` (§10.2). These describe
observed behaviour, not the endogenous clock. Insufficient input returns ``None`` values.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from pulso.analytics.baseline import Quality
from pulso.analytics.sleep import max_run

FloatArray = NDArray[np.float64]

BIN_S = 300
N_BINS = 288


@dataclass(frozen=True)
class Cosinor:
    """24-h HR cosinor fit; ``acrophase_h`` is the hour of peak in [0, 24)."""

    mesor: float | None
    amplitude: float | None
    acrophase_h: float | None
    r2: float | None
    n_bins: int
    quality: Quality
    reasons: tuple[str, ...] = ()
    evidence: str = "experimental"


def _null(n_bins: int, quality: Quality, *reasons: str) -> Cosinor:
    return Cosinor(None, None, None, None, n_bins, quality, reasons)


def hr_cosinor(hr: FloatArray, *, offset_changed: bool = False) -> Cosinor:
    """OLS fit ``M + b cos(2πt/24) + c sin(2πt/24)`` to 288 five-minute median HR bins.

    ``hr`` is one local 24 h day at 1 Hz (86400 samples). Bins need ≥240 accepted
    (25-240 bpm) seconds; ≥231 valid bins, ≥18 distinct hours and no gap >2 h required.
    Acrophase is withheld (``weak_rhythm``) when amplitude <1 bpm or R² <0.10.
    """
    if offset_changed:
        return _null(0, "insufficient", "timezone_offset_change")
    if hr.size != N_BINS * BIN_S:
        return _null(0, "insufficient", "not_a_24h_day")
    h = np.where((hr >= 25) & (hr <= 240), hr, np.nan).reshape(N_BINS, BIN_S)
    cnt = np.isfinite(h).sum(axis=1)
    valid = cnt >= 240
    meds = np.full(N_BINS, np.nan)
    if valid.any():
        meds[valid] = np.nanmedian(h[valid], axis=1)
    n_valid = int(valid.sum())
    hours = np.unique((np.flatnonzero(valid) * BIN_S) // 3600)
    if n_valid < 231 or hours.size < 18 or max_run(~valid) > 24:
        return _null(n_valid, "insufficient", "coverage_gate_not_met")
    t = (np.flatnonzero(valid) + 0.5) * BIN_S / 3600
    y = meds[valid]
    design = np.column_stack(
        (np.ones_like(t), np.cos(2 * math.pi * t / 24), np.sin(2 * math.pi * t / 24))
    )
    if np.linalg.matrix_rank(design) < 3:
        return _null(n_valid, "insufficient", "rank_deficient_design")
    coef, *_ = np.linalg.lstsq(design, y, rcond=None)
    mesor, b, c = (float(v) for v in coef)
    amp = math.hypot(b, c)
    sst = float(((y - y.mean()) ** 2).sum())
    sse = float(((y - design @ coef) ** 2).sum())
    r2 = 1 - sse / sst if sst > 0 else None
    reasons: list[str] = []
    phase: float | None = (math.atan2(c, b) % (2 * math.pi)) * 24 / (2 * math.pi)
    if amp < 1e-9:
        phase = None
        reasons.append("no_rhythm")
    elif amp < 1 or (r2 is not None and r2 < 0.10):
        phase = None
        reasons.append("weak_rhythm")
    if not 25 <= mesor <= 240:
        reasons.append("mesor_outside_input_range")
    return Cosinor(mesor, amp, phase, r2, n_valid, "low", tuple(reasons))


@dataclass(frozen=True)
class RestActivityRhythm:
    """Interdaily stability and intradaily variability over 7 complete days."""

    interdaily_stability: float | None
    intradaily_variability: float | None
    quality: Quality
    reasons: tuple[str, ...] = ()
    evidence: str = "experimental"


def interdaily_stability_variability(
    minute_proxy: FloatArray, *, offset_changed: bool = False
) -> RestActivityRhythm:
    """IS and IV (R34) from 7x1440 minute values of ``orientation_activity``.

    Hourly means need ≥54 of 60 valid minutes; all 168 hours must be valid; total
    variance must be positive. IS=N*Σ(h̄-x̄)²/(p*D); IV=N*Σ(Δx)²/((N-1)*D).
    """
    if offset_changed:
        return RestActivityRhythm(None, None, "insufficient", ("timezone_offset_change",))
    if minute_proxy.size != 7 * 1440:
        return RestActivityRhythm(None, None, "insufficient", ("seven_complete_days_required",))
    mins = minute_proxy.reshape(168, 60)
    ok = np.isfinite(mins)
    cnt = ok.sum(axis=1)
    if (cnt < 54).any():
        return RestActivityRhythm(None, None, "insufficient", ("missing_hourly_bin",))
    x = np.where(ok, mins, 0.0).sum(axis=1) / cnt
    n, p = 168, 24
    xbar = float(x.mean())
    d = float(((x - xbar) ** 2).sum())
    if d <= 0:
        return RestActivityRhythm(None, None, "insufficient", ("zero_variance",))
    hbar = x.reshape(7, 24).mean(axis=0)
    is_ = n * float(((hbar - xbar) ** 2).sum()) / (p * d)
    iv = n * float((np.diff(x) ** 2).sum()) / ((n - 1) * d)
    return RestActivityRhythm(is_, iv, "low")
