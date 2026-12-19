"""Synthetic recipes of science.md §8.5 (fitness)."""

from __future__ import annotations

import pytest

from pulso.analytics import fitness as fit


def test_vo2max_hr_ratio() -> None:  # vo2max_hr_ratio
    res = fit.vo2max_hr_ratio(180, 60, age=30, sex="male")
    assert res.value == pytest.approx(45.9) and res.quality == "ok"
    assert fit.vo2max_hr_ratio(180, 50, age=30).value == pytest.approx(55.08)
    assert fit.vo2max_hr_ratio(180, 0).value is None
    assert fit.vo2max_hr_ratio(float("nan"), 60).value is None


def test_vo2max_hr_ratio_quality_flags() -> None:
    assert "extrapolated_inputs" in fit.vo2max_hr_ratio(180, 60, 30, True).reasons
    assert fit.vo2max_hr_ratio(180, 60, 30, True).quality == "low"
    assert fit.vo2max_hr_ratio(180, 60, 60).quality == "low"
    assert fit.vo2max_hr_ratio(180, 60).quality == "low"
    assert fit.vo2max_hr_ratio(180, 60, 30, sex="female").quality == "low"
    assert fit.vo2max_hr_ratio(180, 60, 15).value is None
    out = fit.vo2max_hr_ratio(200, 25, 30)
    assert out.value == pytest.approx(122.4) and "outside_display_range" in out.reasons
