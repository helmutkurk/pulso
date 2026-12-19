"""Synthetic recipes for science.md §7 (activity)."""

from __future__ import annotations

import numpy as np
import pytest

from pulso.analytics import activity as ac
from pulso.analytics._signal import epoch_angle_changes


def _vec(z: float, n: int = 60) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return np.zeros(n), np.zeros(n), np.full(n, z)


@pytest.mark.parametrize(("g", "expected"), [(1.0, 0.0), (1.1, 100.0), (0.9, 0.0)])
def test_enmo_raw_vectors(g: float, expected: float) -> None:
    out = ac.enmo_minutes(*_vec(g), "raw")
    assert out.values is not None
    assert out.values[0] == pytest.approx(expected)
    assert out.quality == "low"


def test_enmo_gravity_only_is_unsupported_even_at_1_1_g() -> None:
    out = ac.enmo_minutes(*_vec(1.1), "gravity")
    assert out.values is None
    assert out.quality == "unsupported"


def test_enmo_minute_needs_48_known_samples() -> None:
    x, y, z = _vec(1.1)
    z[:13] = np.nan
    assert np.isnan(ac.enmo_minutes(x, y, z, "raw").values[0])  # type: ignore[index]
    z2 = _vec(1.1)[2]
    z2[:12] = np.nan
    assert ac.enmo_minutes(*_vec(1.1)[:2], z2, "raw").values[0] == pytest.approx(100.0)  # type: ignore[index]


def test_enmo_daily_mean_gates() -> None:
    minutes = np.full(1300, 100.0)
    full = ac.enmo_daily_mean(minutes, 1300)
    assert full.value == pytest.approx(100.0) and not full.reasons
    assert ac.enmo_daily_mean(minutes, 600).reasons == ("observed_portion",)
    assert ac.enmo_daily_mean(np.full(5, np.nan), 1300).value is None


def _directions(angles_deg: np.ndarray) -> np.ndarray:
    """Per-second unit vectors tilted by ``angles_deg`` in the x-z plane, 5 s per angle."""
    a = np.radians(np.repeat(angles_deg, 5))
    return np.column_stack((np.cos(a), np.zeros(a.size), np.sin(a)))


def test_orientation_activity_alternating_constant_and_gap() -> None:
    alt = epoch_angle_changes(_directions(np.tile([0.0, 10.0], 18)))
    out = ac.orientation_minutes(alt).values
    assert out is not None
    assert out[1] == pytest.approx(10.0) and out[2] == pytest.approx(10.0)
    const = ac.orientation_minutes(epoch_angle_changes(_directions(np.full(36, 30.0)))).values
    assert const is not None and const[1] == pytest.approx(0.0, abs=1e-6)
    # Two angles separated by a gap produce no difference: with 5 of 12 slots missing
    # the minute has fewer than 10 differences and is rejected.
    angles = np.zeros(24)
    angles[10:] = 90.0
    vectors = _directions(angles)
    vectors[25:50] = np.nan
    g = ac.orientation_minutes(epoch_angle_changes(vectors)).values
    assert g is not None and np.isnan(g[0])


def test_hr_activity_moderate_vigorous_mvpa() -> None:
    hr = np.concatenate([np.full(1200, 120.0), np.full(600, 150.0)])
    res = ac.hr_activity_minutes(hr, np.ones(hr.size, bool), 60, 180)
    assert res.moderate.value == pytest.approx(20.0)
    assert res.vigorous.value == pytest.approx(10.0)
    assert res.mvpa.value == pytest.approx(30.0)


def test_hr_activity_no_intervals_null_if_day_incomplete_zero_if_complete() -> None:
    hr = np.full(600, 60.0)
    none = np.zeros(600, bool)
    assert ac.hr_activity_minutes(hr, none, 60, 180, day_complete=False).mvpa.value is None
    assert ac.hr_activity_minutes(hr, none, 60, 180).mvpa.value == 0.0


def test_hr_activity_flags_partial_coverage_and_over_reserve() -> None:
    hr = np.full(600, 120.0)
    hr[:100] = np.nan
    hr[-10:] = 200.0
    res = ac.hr_activity_minutes(hr, np.ones(600, bool), 60, 180)
    assert "partial_hr_coverage" in res.flags and "reserve_above_1_withheld" in res.flags
    assert res.vigorous.value == 0.0


def test_weekly_moderate_equivalent() -> None:
    days = [ac.ActivityDay(0, 0, 95, 22) for _ in range(7)]
    days[0] = ac.ActivityDay(100, 25, 95, 22)
    assert ac.weekly_moderate_equivalent_minutes(days).value == 150.0
    days[3] = ac.ActivityDay(0, 0, 50, 22)
    assert ac.weekly_moderate_equivalent_minutes(days).value is None
    days[3] = ac.ActivityDay(0, 0, 50, 22, complete_log=True)
    assert ac.weekly_moderate_equivalent_minutes(days).value == 150.0
    assert ac.weekly_moderate_equivalent_minutes(days[:6]).value is None


def test_sedentary_proxy_and_excluded_time() -> None:
    labels = np.zeros(60, np.int8)
    angle, reserve = np.zeros(60), np.full(60, 0.05)
    res = ac.sedentary_proxy_minutes(labels, angle, reserve, wear_hours=24)
    assert res.result.value == 60.0 and not res.result.reasons
    sleeping = ac.sedentary_proxy_minutes(np.ones(60, np.int8), angle, reserve)
    assert sleeping.result.value == 0.0 and sleeping.excluded_minutes == 60


def test_steps_always_unsupported_null() -> None:
    r = ac.steps()
    assert r.value is None and r.quality == "unsupported"
    assert r.reasons == ("steps_counter_unvalidated",)
