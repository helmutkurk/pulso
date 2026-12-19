"""Synthetic recipes for science.md §11 (baselines and flags)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pulso.analytics import baseline as bl


def test_personal_baseline_constant_and_deviation() -> None:
    b = bl.personal_baseline([60.0] * 28)
    assert (b.median, b.mad) == (60.0, 0.0)
    d = bl.personal_deviation(66, b, "rhr_sleep")
    assert d.delta == 6 and d.z == pytest.approx(3.0)


def test_personal_baseline_alternating_mad() -> None:
    b = bl.personal_baseline([59.0, 61.0] * 14)
    assert (b.median, b.mad) == (60.0, 1.0)
    d = bl.personal_deviation(62, b, "rhr_sleep")
    assert d.z == pytest.approx(2 / 2.0)  # scale = max(1.4826, 2) = 2


def test_personal_baseline_insufficient_days() -> None:
    b = bl.personal_baseline([60.0] * 13)
    assert b.median is None and b.quality == "insufficient"
    assert bl.personal_deviation(60, b, "rhr_sleep").z is None
    recent_gap = [60.0] * 21 + [None] * 3 + [60.0] * 4
    assert bl.personal_baseline(recent_gap).median is None


def test_personal_deviation_hrv_floor() -> None:
    b = bl.personal_baseline([math.log(50)] * 28)
    d = bl.personal_deviation(math.log(40), b, "ln_rmssd")
    assert d.z == pytest.approx(math.log(0.8) / 0.05)
    assert d.z == pytest.approx(-4.46287, abs=1e-4)


def test_rolling_baselines_exclude_today_and_gate() -> None:
    s = np.arange(100, dtype=float)
    med, _, cnt = bl.rolling_median_mad(s, 7)
    assert np.isnan(med[3]) and cnt[10] == 7
    assert med[10] == np.median(s[3:10])
    assert set(bl.rolling_baselines(s)) == {7, 28, 60}


def _dev(rhr: tuple[float, float], hrv: tuple[float, float], resp: tuple[float, float]):  # type: ignore[no-untyped-def]
    def pd(v: tuple[float, float]) -> bl.PersonalDeviation:
        return bl.PersonalDeviation(v[0], v[1], "low")

    return bl.DailyDeviations(pd(rhr), pd(hrv), pd(resp))


BAD = _dev((6, 3), (math.log(0.8), -4.5), (3, 3))
OK = _dev((0, 0), (0, 0), (0, 0))


def test_unusual_pattern_two_consecutive_days_true() -> None:
    assert bl.unusual_pattern_flag(BAD, BAD) == ("true", None)


def test_unusual_pattern_one_day_unknown_and_normal_false() -> None:
    assert bl.unusual_pattern_flag(BAD, None) == ("unknown", "awaiting_second_day")
    assert bl.unusual_pattern_flag(BAD, OK) == ("false", None)
    assert bl.unusual_pattern_flag(OK, BAD) == ("false", None)


def test_unusual_pattern_missing_component_unknown() -> None:
    partial = bl.DailyDeviations(BAD.rhr, BAD.ln_rmssd, None)
    assert bl.unusual_pattern_flag(partial, BAD)[0] == "unknown"
