"""Synthetic recipes of science.md §4 (HRV)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pulso.analytics import hrv
from tests.rr_synth import quiet_signals, recursive_rr, series_from_rr

AGE = 45


def _alternating(n: int, low: float = 950.0, high: float = 1050.0) -> list[float]:
    return [low if i % 2 == 0 else high for i in range(n)]


def _window(rr: list[float], t0: float = 0.0):
    """Series padded by one beat at each end; gate window is [10, 310) s."""
    series = series_from_rr(rr, t0=t0)
    hr, ang, worn = quiet_signals(400)
    return series, hrv.rr_artifact_mask(series, AGE), hr, ang, worn


def _rr_covering(seconds: float, vals: list[float]) -> list[float]:
    out: list[float] = []
    t = 0.0
    i = 0
    while t < seconds:
        out.append(vals[i % len(vals)])
        t += out[-1] / 1000.0
        i += 1
    return out


def test_rr_artifact_mask_constant_with_one_outlier() -> None:  # rr_artifact_mask
    rr = [1000.0] * 302
    rr[150] = 1600.0
    series = series_from_rr(rr)
    mask = hrv.rr_artifact_mask(series, AGE)
    assert mask.threshold_q == pytest.approx(0.30)
    assert mask.flagged[150] and mask.flagged.sum() == 1
    assert mask.neighbor_unchecked[0] and mask.neighbor_unchecked[-1]
    assert not mask.accepted[0] and not mask.accepted[-1]
    assert mask.accepted[149] and mask.accepted[151] and mask.accepted.sum() == 299


def test_rr_artifact_mask_range_split_missing_age_unverified() -> None:
    rr = np.array([1000.0] * 5 + [200.0] + [1000.0] * 5)
    mask = hrv.rr_artifact_mask(series_from_rr(rr), AGE)
    assert mask.flagged[5]
    assert mask.neighbor_unchecked[4] and mask.neighbor_unchecked[6]  # split at invalid entry
    assert hrv.rr_artifact_mask(series_from_rr(rr), None).reason == "age_missing"
    bad = hrv.RRSeries(rr, np.cumsum(rr) / 1000, np.zeros(rr.size, np.int64), order_verified=False)
    assert hrv.rr_artifact_mask(bad, AGE).reason == hrv.UNVERIFIED
    assert hrv.karlsson_threshold(90) == (pytest.approx(0.20), True)


def test_no_adjacency_across_run_boundary_or_rejected_beat() -> None:
    rr = _alternating(10)
    series = series_from_rr(rr)
    series = hrv.RRSeries(series.rr_ms, series.beat_end_s, np.array([0] * 5 + [1] * 5))
    accepted = np.ones(10, bool)
    first, _ = hrv.adjacent_pairs(series, accepted)
    assert 4 not in first.tolist() and first.size == 8
    accepted[3] = False
    first, _ = hrv.adjacent_pairs(series, accepted)
    assert 2 not in first.tolist() and 3 not in first.tolist()


def test_primitives_rmssd_ln_sdnn_pnn50() -> None:  # rmssd, ln_rmssd, sdnn, pnn50
    x = np.array(_alternating(300))
    a, b = x[:-1], x[1:]
    assert hrv.rmssd_ms(a, b) == pytest.approx(100.0)
    assert hrv.ln_rmssd(100.0).value == pytest.approx(4.605170186)
    assert hrv.sdnn_ms(np.array([950.0, 1050.0, 950.0, 1050.0])) == pytest.approx(
        math.sqrt(10000 / 3)
    )
    assert hrv.sdnn_ms(x) == pytest.approx(50 * math.sqrt(300 / 299))
    assert hrv.pnn50_pct(a, b) == 100.0
    x2 = np.array(_alternating(300, 975.0, 1025.0))
    assert hrv.pnn50_pct(x2[:-1], x2[1:]) == 0.0
    zero = hrv.ln_rmssd(0.0)
    assert zero.value is None and "zero_variability" in zero.reasons


def test_window_metrics_integration() -> None:  # rmssd/ln_rmssd/sdnn/pnn50 through the gate
    series, mask, hr, ang, worn = _window(_rr_covering(330, _alternating(2)), t0=0.0)
    gate, res = hrv.hrv_window_metrics(series, mask, 10, hr, ang, worn)
    assert gate.passed, gate.reasons
    assert res["rmssd"].value == pytest.approx(100.0)
    assert res["ln_rmssd"].value == pytest.approx(math.log(100.0))
    assert res["pnn50"].value == 100.0
    assert res["sdnn"].value == pytest.approx(50.0, rel=0.01)
    assert res["rmssd"].quality == "low"  # pulse-derived: never better than low


def test_constant_rr_has_null_ln_rmssd() -> None:
    series, mask, hr, ang, worn = _window([1000.0] * 340)
    _, res = hrv.hrv_window_metrics(series, mask, 10, hr, ang, worn)
    assert res["rmssd"].value == 0.0 and res["ln_rmssd"].value is None


def test_window_gate_failures() -> None:  # §4.2 required failure tests
    base = _rr_covering(330, _alternating(2))
    series, mask, hr, ang, worn = _window(base)
    art = list(base)
    for i in range(60, 60 + 20):  # >5% flagged intervals
        art[i] = 1600.0 if i % 2 else 500.0
    s2 = series_from_rr(art)
    gate = hrv.window_gate(s2, hrv.rr_artifact_mask(s2, AGE), 10, hr, ang, worn)
    assert not gate.passed and "more_than_5pct_flagged" in gate.reasons
    gappy = np.delete(np.asarray(base), np.arange(100, 160))  # 60 beats missing: gap and coverage
    s3 = series_from_rr(gappy)
    s3 = hrv.RRSeries(s3.rr_ms, s3.beat_end_s, s3.run_id)
    g3 = hrv.window_gate(s3, hrv.rr_artifact_mask(s3, AGE), 10, hr, ang, worn)
    assert not g3.passed
    tilt = np.radians(np.where(np.arange(len(ang)) // 5 % 2 == 0, 30.0, 50.0))
    moving = np.column_stack((np.cos(tilt), np.zeros(tilt.size), np.sin(tilt)))
    g4 = hrv.window_gate(series, mask, 10, hr, moving, worn)
    assert "not_quiet" in g4.reasons
    g5 = hrv.window_gate(series, mask, 10, hr, ang, np.zeros(len(ang), bool))
    assert "wear_not_known" in g5.reasons
    assert "window_outside_signal" in hrv.window_gate(series, mask, 300, hr, ang, worn).reasons
    unverified = hrv.RRSeries(series.rr_ms, series.beat_end_s, series.run_id, False)
    g6 = hrv.window_gate(unverified, mask, 10, hr, ang, worn)
    assert g6.quality == "unsupported"
    _, res = hrv.hrv_window_metrics(unverified, mask, 10, hr, ang, worn)
    assert res["rmssd"].quality == "unsupported" and res["rmssd"].value is None


def test_hundred_ms_artifact_cannot_inflate() -> None:
    base = _rr_covering(330, [1000.0])
    base[100] = 1100.0  # 100 ms excursion inside the filter threshold at most
    series, mask, hr, ang, worn = _window(base)
    _, res = hrv.hrv_window_metrics(series, mask, 10, hr, ang, worn)
    assert res["rmssd"].value is not None and res["rmssd"].value < 20.0


def test_nocturnal_selects_last_eligible_window() -> None:  # nocturnal_rmssd, nocturnal_ln_rmssd
    amps = (20.0, 30.0, 40.0)  # alternating ±a → RMSSD 2a = 40, 60, 80 ms
    rr: list[float] = []
    t = 0.0
    for w, amp in enumerate(amps):
        i = 0
        while t < (w + 1) * 300:
            x = 1000.0 + (amp if i % 2 == 0 else -amp)
            rr.append(x)
            t += x / 1000.0
            i += 1
    series = series_from_rr(rr)
    mask = hrv.rr_artifact_mask(series, AGE)
    end = 900
    hr, ang, worn = quiet_signals(end)
    sleep = np.ones(end, bool)
    res, ln = hrv.nocturnal_hrv(series, mask, hr, ang, worn, sleep, 0, end)
    assert res.value == pytest.approx(80.0, rel=0.02)
    assert ln.value == pytest.approx(math.log(80.0), abs=0.03)
    assert res.details["eligible_windows"] == 3
    sleep[600:] = False  # latest window rejected → only two remain → both null
    r2, l2 = hrv.nocturnal_hrv(series, mask, hr, ang, worn, sleep, 0, end)
    assert r2.value is None and l2.value is None


def test_spectral_lf_hf_recipe() -> None:  # lf_power, hf_power, lf_hf_ratio
    series = recursive_rr(330.0, t0=0.0)
    mask = hrv.rr_artifact_mask(series, AGE)
    hr, ang, worn = quiet_signals(340)
    win = hrv.spectral_window(series, mask, 10, hr, ang, worn)
    assert win.passed, win.reasons
    f = win.freq
    lf_peak = f[(f >= 0.04) & (f <= 0.15)][np.argmax(win.psd[(f >= 0.04) & (f <= 0.15)])]
    hf_peak = f[(f >= 0.15) & (f <= 0.40)][np.argmax(win.psd[(f >= 0.15) & (f <= 0.40)])]
    assert abs(lf_peak - 0.10) <= 0.005 and abs(hf_peak - 0.25) <= 0.005
    assert win.lf_power.value == pytest.approx(800.0, rel=0.15)
    assert win.hf_power.value == pytest.approx(200.0, rel=0.15)
    assert win.lf_hf_ratio.value == pytest.approx(4.0, rel=0.15)
    total = float(np.sum((win.psd[1:] + win.psd[:-1]) * np.diff(f)) / 2.0)
    assert total == pytest.approx(win.variance)


def test_spectral_constant_rr_and_unsupported() -> None:
    series, mask, hr, ang, worn = _window([1000.0] * 340)
    win = hrv.spectral_window(series, mask, 10, hr, ang, worn)
    assert win.lf_power.value == 0.0 and win.hf_power.value == 0.0
    assert win.lf_hf_ratio.value is None
    unverified = hrv.RRSeries(series.rr_ms, series.beat_end_s, series.run_id, False)
    w2 = hrv.spectral_window(unverified, mask, 10, hr, ang, worn)
    assert w2.lf_power.quality == "unsupported" and w2.lf_hf_ratio.value is None


def test_spectral_gate_nonstationary_and_gaps() -> None:
    drift = [1000.0 + 0.6 * i for i in range(400)]  # mean RR drifts >10% across window
    series, mask, hr, ang, worn = _window(drift)
    win = hrv.spectral_window(series, mask, 10, hr, ang, worn)
    assert not win.passed


def test_dfa_alpha1_analytic_and_failures() -> None:  # dfa_alpha1
    n = 240
    x = 1000.0 + 0.01 * (np.arange(1, n + 1) - 119.5)
    res = hrv.dfa_alpha1(x)
    s = np.arange(4, 17, dtype=float)
    f = 0.01 * np.sqrt((s**2 - 1) * (s**2 - 4) / 720.0)
    slope = np.polyfit(np.log(s), np.log(f), 1)[0]
    assert res.value == pytest.approx(slope, rel=1e-6) and slope == pytest.approx(2.09, abs=0.02)
    assert "outside_usual_range" in res.reasons
    assert hrv.dfa_alpha1(np.full(240, 1000.0)).value is None
    flags = np.ones(n, bool)
    flags[100] = False
    assert hrv.dfa_alpha1(x, flags).value is None
    assert hrv.dfa_alpha1(x[:150]).value is None
    assert hrv.dfa_alpha1(np.empty(0)).value is None


def test_unsorted_and_underage_rejected() -> None:
    series = series_from_rr(_alternating(10))
    shuffled = hrv.RRSeries(series.rr_ms, series.beat_end_s[::-1], series.run_id)
    assert hrv.rr_artifact_mask(shuffled, AGE).reason == "rr_not_time_sorted"
    assert hrv.rr_artifact_mask(series, 17).reason == "age_below_18"
    assert hrv.rr_artifact_mask(series, 80).age_extrapolated


def test_dfa_alpha1_windows_advance_5s() -> None:  # dfa_alpha1
    rr = 500.0 + 10.0 * np.sin(np.arange(300))  # 150 s, >=200 intervals per 120 s
    series = series_from_rr(rr)
    out = hrv.dfa_alpha1_windows(series, hrv.rr_artifact_mask(series, AGE))
    centers = [c for c, _ in out]
    assert len(out) > 2 and np.diff(centers) == pytest.approx(5.0, abs=0.6)
    assert out[0][1].value is None  # first beat of a run is neighbor_unchecked
    assert out[1][1].value is not None
    short = series_from_rr(rr[:100])
    assert hrv.dfa_alpha1_windows(short, hrv.rr_artifact_mask(short, AGE)) == []
