"""History R-R nightly methods (science.md §4.6, §5.0, §5.2) on synthetic data only."""

import math

import numpy as np
import pytest

from pulso.analytics import history_rr as h

ONSET = 1_700_000_000


def records_from_beats(rr: list[float], onset: int = ONSET) -> list[tuple[int, list[float]]]:
    """Place beats into the record second in which they end (as the strap reports them)."""
    out: dict[int, list[float]] = {}
    clock = 0.0
    for value in rr:
        clock += value / 1000.0
        out.setdefault(onset + int(clock), []).append(value)
    return sorted(out.items())


def alternating(seconds: int, low: float = 950.0, high: float = 1050.0) -> list[float]:
    beats = []
    total = 0.0
    while total < seconds * 1000:
        value = low if len(beats) % 2 == 0 else high
        beats.append(value)
        total += value
    return beats


def test_clean_rr_matches_source_semantics() -> None:
    # out-of-range values never become the comparison; a step-rejected value does
    assert h.clean_rr([1000, 250, 1010, 1600, 1620, 1000]) == [1000, 1010, 1620]
    assert h.clean_rr([]) == []


def test_window_time_domain_values() -> None:
    rr = alternating(300)
    w = h.window_hrv(ONSET, rr)
    n = len(rr)
    assert w.rmssd == pytest.approx(100.0)
    assert w.pnn50 == pytest.approx(100.0)
    assert w.sdnn == pytest.approx(50.0 * math.sqrt(n / (n - 1)), rel=1e-3)
    smooth = h.window_hrv(ONSET, alternating(300, 975, 1025))
    assert smooth.pnn50 == 0.0 and smooth.rmssd == pytest.approx(50.0)


def test_artifact_cannot_inflate_rmssd() -> None:
    rr = alternating(300)
    clean = h.window_hrv(ONSET, rr).rmssd
    rr[100] = 1600.0  # both adjacent steps exceed 200 ms and are dropped
    rr[200] = 120.0  # outside 300-2000 ms
    result = h.window_hrv(ONSET, rr).rmssd
    assert clean is not None and result is not None
    assert result <= clean and result == pytest.approx(clean, rel=0.01)


def test_window_needs_ten_differences() -> None:
    assert h.window_hrv(ONSET, [1000.0] * 10).rmssd is None
    assert h.window_hrv(ONSET, [1000.0] * 11).rmssd == 0.0


def test_night_is_median_of_windows_with_minimum_count() -> None:
    records: list[tuple[int, list[float]]] = []
    amplitudes = [20, 40, 60, 80, 100, 120]
    for k, amp in enumerate(amplitudes):
        beats = alternating(300, 1000 - amp / 2, 1000 + amp / 2)
        records += records_from_beats(beats, ONSET + 300 * k)
    night = h.nightly_hrv(records, ONSET, ONSET + 1800)
    assert night.rmssd.value == pytest.approx(70.0, rel=1e-2)
    assert night.ln_rmssd.value == pytest.approx(math.log(night.rmssd.value or 0))
    assert night.rmssd.details["window_count"] == 6
    assert night.rmssd.quality == "low" and h.EXTERNAL in night.rmssd.reasons
    assert "pulso_extension_not_externally_validated" in night.sdnn.reasons
    short = h.nightly_hrv(records, ONSET, ONSET + 1500)
    assert short.rmssd.value is None and short.rmssd.reasons == ("fewer_than_6_hrv_windows",)


def test_night_reports_coverage_and_artifacts() -> None:
    beats = alternating(1800)
    beats[50] = 2500.0
    night = h.nightly_hrv(records_from_beats(beats), ONSET, ONSET + 1800)
    assert night.rmssd.details["rr_artifact_pct"] == pytest.approx(100 / len(beats), rel=0.01)
    coverage = night.rmssd.details["rr_coverage_pct"]
    assert isinstance(coverage, float) and 99.0 < coverage <= 100.0


def test_constant_rr_gives_null_ln_rmssd() -> None:
    records = records_from_beats([1000.0] * 1800)
    night = h.nightly_hrv(records, ONSET, ONSET + 1800)
    assert night.rmssd.value == 0.0
    assert night.ln_rmssd.value is None and night.ln_rmssd.reasons == ("zero_variability",)


def rsa_beats(seconds: float, breath_hz: float, amp: float = 50.0) -> list[float]:
    beats, t = [], 0.0
    while t < seconds:
        value = 1000.0 + amp * math.sin(2 * math.pi * breath_hz * t)
        beats.append(value)
        t += value / 1000.0
    return beats


@pytest.mark.parametrize(("hz", "expected"), [(0.15, 9.0), (0.25, 15.0), (0.3, 18.0)])
def test_respiratory_rate_recovers_synthetic_rsa(hz: float, expected: float) -> None:
    rates = [r for r in h.respiratory_rates(rsa_beats(900, hz)) if r is not None]
    assert len(rates) >= 10
    assert float(np.median(rates)) == pytest.approx(expected, abs=0.3)
    night = h.nightly_respiratory_rate(rsa_beats(900, hz))
    assert night.value == pytest.approx(expected, abs=0.3)
    assert night.quality == "low" and night.details["window_count"] >= 10


def test_respiratory_rate_needs_rhythm_and_windows() -> None:
    assert h.nightly_respiratory_rate([1000.0] * 900).value is None
    assert h.nightly_respiratory_rate(rsa_beats(300, 0.25)).value is None


def spo2_window(start: int, values: list[int]) -> list[tuple[int, int]]:
    return [(start + i, v) for i, v in enumerate(values)]


def test_spo2_window_median_and_status_codes() -> None:
    values = [16, 16, 97, 98, 98, 98, 99, 98, 160, 98] + [97] * 20
    (window,) = h.spo2_windows([(ONSET - 5, 0), *spo2_window(ONSET, values)])
    assert window.seconds == 30 and window.valid_seconds == 27
    assert window.percent == 97.0
    sparse = h.spo2_windows(spo2_window(ONSET, [32, 97, 32, 98, 32, 96, 32, 99] + [32] * 22))
    assert sparse[0].percent is None


def test_spo2_night_is_mean_of_window_medians() -> None:
    rows = spo2_window(ONSET, [96] * 30) + spo2_window(ONSET + 1200, [98] * 30)
    rows += spo2_window(ONSET + 2400, [160] * 30)
    night = h.nightly_spo2(rows)
    assert night.value == pytest.approx(97.0)
    assert night.details == {"window_count": 2, "windows_total": 3}
    assert h.nightly_spo2(spo2_window(ONSET, [0] * 30)).reasons == ("no_spo2_window",)
    assert h.nightly_spo2(spo2_window(ONSET, [128] * 30)).reasons == ("no_valid_spo2_window",)


def test_spo2_gap_over_two_seconds_splits_windows() -> None:
    rows = spo2_window(ONSET, [95] * 10) + spo2_window(ONSET + 13, [99] * 10)
    assert [w.percent for w in h.spo2_windows(rows)] == [95.0, 99.0]


def test_daily_rr_quality() -> None:
    beats = alternating(600)
    beats[10] = 250.0
    coverage, artifacts = h.daily_rr_quality(records_from_beats(beats), 1200) or (0.0, 0.0)
    assert coverage == pytest.approx(50.0, abs=0.3)
    assert artifacts == pytest.approx(100 / len(beats))
    assert h.daily_rr_quality([], 1200) is None
