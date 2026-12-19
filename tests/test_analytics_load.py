"""Synthetic recipes of science.md §8.1-§8.3 (load, strain, ACWR)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pulso.analytics import load as ld

REST, MAX = 60.0, 180.0


def _hr_at(r: float, minutes: int = 30) -> np.ndarray:
    return np.full(minutes * 60, REST + r * (MAX - REST))


def _all(hr: np.ndarray) -> np.ndarray:
    return np.ones(hr.size, dtype=bool)


def test_trimp_banister() -> None:  # trimp_banister
    hr = _hr_at(0.5)
    male = ld.trimp_banister(hr, _all(hr), REST, MAX, "male")
    female = ld.trimp_banister(hr, _all(hr), REST, MAX, "female")
    assert male.value == pytest.approx(9.6 * math.exp(0.96))
    assert male.value == pytest.approx(25.0739, abs=2e-3)
    assert female.value == pytest.approx(12.9 * math.exp(0.835))
    assert female.value == pytest.approx(29.732, abs=2e-3)
    assert ld.trimp_banister(hr, _all(hr), REST, MAX, None).quality == "unsupported"


def test_trimp_integrated_matches_banister_for_constant_and_differs_otherwise() -> None:
    hr = _hr_at(0.5)
    integ = ld.trimp_integrated(hr, _all(hr), REST, MAX, "male").value
    assert integ == pytest.approx(ld.trimp_banister(hr, _all(hr), REST, MAX, "male").value)
    mixed = np.concatenate([_hr_at(0.0, 15), _hr_at(1.0, 15)])
    got = ld.trimp_integrated(mixed, _all(mixed), REST, MAX, "male").value
    assert got == pytest.approx(9.6 * math.exp(1.92))
    assert got != pytest.approx(ld.trimp_banister(mixed, _all(mixed), REST, MAX, "male").value)


def test_trimp_integrated_union_counts_overlap_once() -> None:
    hr = _hr_at(0.5, 60)
    mask = ld.intervals_to_mask(hr.size, [(0, 1800), (900, 2700)])
    assert mask.sum() == 2700
    both = ld.trimp_integrated(hr, mask, REST, MAX, "male").value
    one = ld.trimp_integrated(hr[:2700], _all(hr[:2700]), REST, MAX, "male").value
    assert both == pytest.approx(one)


def test_trimp_edwards() -> None:  # trimp_edwards
    hr = np.concatenate([np.full(600, v) for v in (110.0, 130.0, 150.0, 170.0, 190.0)])
    assert ld.trimp_edwards(hr, _all(hr), 200.0).value == pytest.approx(150.0)
    low = np.full(600, 98.0)  # 49% of 200
    assert ld.trimp_edwards(low, _all(low), 200.0).value == 0.0


def test_trimp_lucia() -> None:  # trimp_lucia
    hr = np.concatenate([np.full(600, v) for v in (120.0, 140.0, 170.0)])
    res = ld.trimp_lucia(hr, _all(hr), 200.0, 130.0, 160.0)
    assert res.value == pytest.approx(60.0)
    assert ld.trimp_lucia(hr, _all(hr), 200.0, None, None).quality == "unsupported"
    assert ld.trimp_lucia(hr, _all(hr), 200.0, 160.0, 130.0).value is None


def test_load_gates_coverage_gap_reference() -> None:  # §8.1
    hr = _hr_at(0.5)
    sparse = hr.copy()
    sparse[:400] = np.nan  # <90% coverage
    assert ld.trimp_integrated(sparse, _all(sparse), REST, MAX, "male").value is None
    gap = hr.copy()
    gap[100:200] = np.nan  # >60 s gap, coverage still ≥90%
    res = ld.trimp_integrated(gap, _all(gap), REST, MAX, "male")
    assert res.value is not None and res.quality == "low"
    assert res.details["observed_minutes"] == pytest.approx((1800 - 100) / 60)
    over = hr.copy()
    over[:60] = 200.0  # 3.3% above reference → withheld
    assert ld.trimp_integrated(over, _all(over), REST, MAX, "male").value is None
    few = hr.copy()
    few[:10] = 200.0  # <1% above → excluded seconds only
    ok = ld.trimp_integrated(few, _all(few), REST, MAX, "male")
    assert ok.value is not None and "seconds_above_reference_excluded" in ok.reasons
    assert ld.trimp_integrated(hr, np.zeros(hr.size, dtype=bool), REST, MAX, "male").value is None
    assert ld.trimp_integrated(hr, _all(hr), 200.0, 100.0, "male").value is None
    assert ld.trimp_integrated(np.empty(0), np.empty(0, bool), REST, MAX, "male").value is None


def test_reserve_below_zero_set_to_zero() -> None:
    hr = np.full(600, 50.0)
    res = ld.trimp_integrated(hr, _all(hr), REST, MAX, "male")
    assert res.value == 0.0
    assert "reserve_below_zero_set_to_zero" in res.reasons


def test_daily_strain() -> None:  # daily_strain
    ok = (100.0, 22.0, True)
    assert ld.daily_strain(0.0, *ok).value == 0.0
    assert ld.daily_strain(20.0, *ok).value == pytest.approx(21 * math.log(2) / math.log(26))
    assert ld.daily_strain(20.0, *ok).value == pytest.approx(4.4676, abs=1e-4)
    assert ld.daily_strain(500.0, *ok).value == pytest.approx(21.0)
    big = ld.daily_strain(1000.0, *ok)
    assert big.value == 21.0 and "saturated" in big.reasons
    assert ld.daily_strain(100.0, 80.0, 22.0, True).value is None
    assert ld.daily_strain(100.0, 95.0, 15.0, True).value is None
    assert ld.daily_strain(0.0, 95.0, 22.0, False).value is None  # zero is not established
    assert ld.daily_strain(None, 95.0, 22.0, True).value is None


def test_acwr() -> None:  # acute_chronic_workload_ratio
    assert ld.acute_chronic_workload_ratio(np.full(35, 100.0)).value == pytest.approx(1.0)
    spike = np.concatenate([np.full(28, 100.0), np.full(7, 200.0)])
    res = ld.acute_chronic_workload_ratio(spike)
    assert res.value == pytest.approx(2.0)
    assert res.details == {"acute": 200.0, "chronic": 100.0}
    missing = np.full(35, 100.0)
    missing[10] = np.nan
    assert ld.acute_chronic_workload_ratio(missing).value is None
    zero_chronic = np.concatenate([np.zeros(28), np.full(7, 50.0)])
    zc = ld.acute_chronic_workload_ratio(zero_chronic)
    assert zc.value is None and "zero_chronic_load" in zc.reasons
    assert ld.acute_chronic_workload_ratio(np.zeros(35)).value is None
    assert ld.acute_chronic_workload_ratio(np.full(20, 1.0)).value is None
    assert ld.acute_chronic_workload_ratio(np.empty(0)).value is None
