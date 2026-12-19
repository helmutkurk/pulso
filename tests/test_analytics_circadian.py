"""Synthetic recipes for science.md §10 (circadian)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pulso.analytics import circadian as ci


def _day(fn) -> np.ndarray:  # type: ignore[no-untyped-def]
    t = (np.arange(86400) // 300 + 0.5) * 300 / 3600
    return fn(t).astype(float)


def _cos(peak: float, mesor: float = 70.0, amp: float = 10.0):  # type: ignore[no-untyped-def]
    return lambda t: mesor + amp * np.cos(2 * math.pi * (t - peak) / 24)


def test_cosinor_mesor_amplitude_acrophase() -> None:
    r = ci.hr_cosinor(_day(_cos(15)))
    assert r.mesor == pytest.approx(70, abs=1e-6)
    assert r.amplitude == pytest.approx(10, abs=1e-6)
    assert r.acrophase_h == pytest.approx(15, abs=1e-6)


def test_cosinor_shifted_peak() -> None:
    assert ci.hr_cosinor(_day(_cos(23.5))).acrophase_h == pytest.approx(23.5, abs=1e-6)


def test_cosinor_constant_gives_zero_amplitude_null_phase() -> None:
    r = ci.hr_cosinor(np.full(86400, 70.0))
    assert r.mesor == pytest.approx(70)
    assert r.amplitude == pytest.approx(0, abs=1e-9)
    assert r.acrophase_h is None


def test_cosinor_missing_half_day_and_offset_change_null() -> None:
    hr = _day(_cos(15))
    hr[43200:] = np.nan
    r = ci.hr_cosinor(hr)
    assert r.mesor is None and r.amplitude is None and r.acrophase_h is None
    assert r.quality == "insufficient"
    r2 = ci.hr_cosinor(_day(_cos(15)), offset_changed=True)
    assert r2.mesor is None and "timezone_offset_change" in r2.reasons


def test_cosinor_weak_rhythm_withholds_phase() -> None:
    r = ci.hr_cosinor(_day(_cos(15, amp=0.5)))
    assert r.amplitude == pytest.approx(0.5, abs=1e-6)
    assert r.acrophase_h is None and "weak_rhythm" in r.reasons


def _square() -> np.ndarray:
    return np.repeat(np.tile(np.r_[np.zeros(12), np.ones(12)], 7), 60).astype(float)


def test_is_iv_square_wave() -> None:
    r = ci.interdaily_stability_variability(_square())
    assert r.interdaily_stability == pytest.approx(1.0)
    assert r.intradaily_variability == pytest.approx(52 / 167)


def test_is_iv_alternating_hourly() -> None:
    r = ci.interdaily_stability_variability(np.repeat(np.tile([0.0, 1.0], 84), 60))
    assert r.intradaily_variability == pytest.approx(4.0)


def test_is_iv_constant_and_gaps_null() -> None:
    r = ci.interdaily_stability_variability(np.zeros(7 * 1440))
    assert r.interdaily_stability is None and r.intradaily_variability is None
    x = _square()
    x[:7] = np.nan
    assert ci.interdaily_stability_variability(x).interdaily_stability is None
    assert ci.interdaily_stability_variability(_square()[:-1]).interdaily_stability is None
    assert ci.interdaily_stability_variability(_square(), offset_changed=True).quality == (
        "insufficient"
    )
