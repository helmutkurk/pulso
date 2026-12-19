"""Synthetic recipes for science.md §9 (recovery and readiness)."""

from __future__ import annotations

import math

import pytest

from pulso.analytics import recovery as rc


def test_ln_rmssd_baseline_7d() -> None:
    r = rc.ln_rmssd_baseline_7d([4.0] * 7)
    assert r.value == 4.0 and r.extra["sd"] == 0.0 and r.extra["count"] == 7.0
    assert rc.ln_rmssd_baseline_7d([4.0] * 4 + [None] * 3).value is None


def test_ln_rmssd_swc() -> None:
    raw = [-1.0, 1.0, -1.0, 1.0, -1.0, 1.0, 0.0]
    sd = rc.prior_stats(raw)
    assert sd is not None
    scaled = [4.0 + v * 0.10 / sd.sd for v in raw]
    assert rc.ln_rmssd_swc(scaled).value == pytest.approx(0.05)
    assert rc.ln_rmssd_swc([4.0] * 7).value == pytest.approx(0.03)


def test_ln_rmssd_deviation() -> None:
    prior = [math.log(50)] * 7
    r = rc.ln_rmssd_deviation(math.log(40), prior)
    assert r.value == pytest.approx(math.log(0.8))
    assert r.extra["percent"] == pytest.approx(-20.0)
    assert r.extra["band"] == "below"
    assert rc.ln_rmssd_deviation(None, prior).value is None


def test_resting_hr_deviation() -> None:
    r = rc.resting_hr_deviation(65, [58, 59, 60, 60, 60, 61, 62])
    assert r.value == pytest.approx(5.0)
    assert rc.resting_hr_deviation(65, [60, 60, 60, 60]).value is None


def test_sleep_component() -> None:
    assert rc.sleep_component(360, 480).value == pytest.approx(75)
    assert rc.sleep_component(540, 480).value == 100
    assert rc.sleep_component(None, 480).value is None


def _flat() -> list[float]:
    return [4.0] * 7


def test_readiness_at_baseline_goal_met() -> None:
    r = rc.readiness_score(4.0, 60, 100, _flat(), [60.0] * 7)
    assert r.value == 79.0
    assert r.extra["w_hrv"] == 0.50


def test_readiness_sleep_75() -> None:
    assert rc.readiness_score(4.0, 60, 75, _flat(), [60.0] * 7).value == 71.5


def test_readiness_z_cases_and_missing() -> None:
    # SD floors: HRV 0.05 -> z_h=-2 means today = mean - 0.10; RHR floor 2 -> z_r=+1 means +2.
    r = rc.readiness_score(3.9, 62, 50, _flat(), [60.0] * 7)
    assert r.value == 46.0
    assert rc.readiness_score(None, 62, 50, _flat(), [60.0] * 7).value is None
    assert rc.readiness_score(3.9, 62, None, _flat(), [60.0] * 7).value is None
    assert rc.readiness_score(3.9, 62, 50, [4.0] * 3, [60.0] * 7).value is None
