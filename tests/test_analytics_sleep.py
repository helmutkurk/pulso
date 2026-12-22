"""Synthetic recipes of science.md §6 (sleep)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.spatial.transform import Rotation  # type: ignore[import-untyped]

from pulso.analytics import sleep as sl

H = 3600
DAY = 24 * H


def build_day(
    quiet: tuple[int, int] = (10 * H, 18 * H),
    *,
    hr_in: float = 55,
    hr_out: float = 75,
    unknown: tuple[int, int] | None = None,
):
    """24 h grid: still wrist inside ``quiet`` (seconds), 10-degree jumps per epoch outside."""
    n_ep = DAY // 5
    ang = np.where(np.arange(n_ep) % 2 == 0, 0.0, 10.0)
    ep_quiet = np.zeros(n_ep, dtype=bool)
    ep_quiet[quiet[0] // 5 : quiet[1] // 5] = True
    ang[ep_quiet] = 20.0
    a = np.radians(np.repeat(ang, 5))
    x, y, z = np.cos(a), np.zeros(DAY), np.sin(a)
    hr = np.full(DAY, hr_out, dtype=float)
    hr[quiet[0] : quiet[1]] = hr_in
    wear = np.ones(DAY, dtype=bool)
    if unknown:
        x[unknown[0] : unknown[1]] = np.nan
        y[unknown[0] : unknown[1]] = np.nan
        z[unknown[0] : unknown[1]] = np.nan
        wear[unknown[0] : unknown[1]] = False
    return x, y, z, hr, wear


def test_sleep_window_eight_hour_run_threshold_floor() -> None:
    x, y, z, hr, wear = build_day()
    res = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert res.threshold_deg == 0.1
    assert res.window is not None
    s, e = res.window
    assert abs(s - 10 * H) <= 600 and abs(e - 18 * H) <= 600
    assert res.quality == "low" and res.evidence == "experimental"
    assert res.local_date == "1970-01-01"


def test_sleep_window_unknown_hour_does_not_merge() -> None:
    x, y, z, hr, wear = build_day(unknown=(13 * H, 14 * H))
    res = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert res.window is not None
    assert res.duration_min is not None and res.duration_min < 7 * 60


def test_sleep_window_constant_day_is_not_sleep() -> None:
    n = DAY
    x, y, z = np.zeros(n), np.zeros(n), np.ones(n)
    res = sl.find_sleep_window(x, y, z, np.full(n, 60.0), np.ones(n, dtype=bool), 0)
    assert res.window is None


def test_sleep_window_is_invariant_to_sensor_axis_rotation() -> None:
    """Adapted §6.1: an unknown fixed mounting rotation cannot change the window."""
    x, y, z, hr, wear = build_day()
    rot = Rotation.from_euler("xyz", [37.0, -112.0, 64.0], degrees=True).as_matrix()
    rx, ry, rz = (np.column_stack((x, y, z)) @ rot.T).T
    base = sl.find_sleep_window(x, y, z, hr, wear, 0)
    turned = sl.find_sleep_window(rx, ry, rz, hr, wear, 0)
    assert base.window is not None and turned.window == base.window
    assert turned.threshold_deg == base.threshold_deg


def test_sleep_window_sees_rotation_that_keeps_z_angle() -> None:
    """Turning about the vertical keeps the z-angle but is still movement for the adaptation."""
    x, y, z, hr, wear = build_day()
    flat = np.radians(np.repeat(np.where(np.arange(DAY // 5) % 2 == 0, 0.0, 30.0), 5))
    awake = np.ones(DAY, dtype=bool)
    awake[10 * H : 18 * H] = False
    x[awake], y[awake], z[awake] = np.cos(flat[awake]), np.sin(flat[awake]), 0.0
    res = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert res.window is not None
    assert abs(res.window[0] - 10 * H) <= 600 and abs(res.window[1] - 18 * H) <= 600


def build_partial(wake_before: float, still: float, wake_after: float, start: int = 12 * H):
    """24 h grid worn only for ``wake_before + still + wake_after`` hours from ``start``."""
    x, y, z, hr, wear = build_day(
        (start + int(wake_before * H), start + int((wake_before + still) * H))
    )
    end = start + int((wake_before + still + wake_after) * H)
    off = np.ones(DAY, dtype=bool)
    off[start:end] = False
    x[off] = y[off] = z[off] = hr[off] = np.nan
    wear[off] = False
    return x, y, z, hr, wear


def test_partial_day_mode_finds_the_night() -> None:
    """§6.1 partial-day mode: 1.5 h wake + 7.5 h still + 1 h wake, nothing else worn."""
    x, y, z, hr, wear = build_partial(1.5, 7.5, 1.0)
    res = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert res.window is not None and res.partial
    assert res.flags == (sl.PARTIAL_FLAG,)
    assert res.threshold_deg == sl.PARTIAL_THRESHOLD_DEG
    assert res.quality == "low"
    s, e = res.window
    assert abs(s - 13.5 * H) <= 600 and abs(e - 21 * H) <= 600
    labels = _labels_for(x, y, z, hr, wear, [res.window])
    assert labels.labels is None  # full-interval labelling still refuses
    changes = sl.epoch_orientation_changes(x, y, z, wear)
    partial = sl.sleep_wake_minutes(changes, hr, wear, [res.window], 0, allow_partial=True)
    assert partial.labels is not None and sl.PARTIAL_FLAG in partial.flags
    assert partial.labels[17 * 60] == sl.SLEEP and partial.labels[12 * 60 + 30] == sl.WAKE


def test_partial_day_mode_needs_six_hours() -> None:
    x, y, z, hr, wear = build_partial(1.0, 3.5, 0.5)
    res = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert res.window is None and res.quality == "insufficient"


def test_partial_day_mode_needs_span_coverage() -> None:
    x, y, z, hr, wear = build_partial(1.5, 7.5, 1.0)
    hr[13 * H : 15 * H + 1800] = np.nan  # 2.5 h of 10 h without HR -> 75% coverage
    res = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert res.window is None and res.quality == "insufficient"


def test_partial_day_mode_is_invariant_to_sensor_axis_rotation() -> None:
    x, y, z, hr, wear = build_partial(1.5, 7.5, 1.0)
    rot = Rotation.from_euler("zyx", [-71.0, 23.0, 148.0], degrees=True).as_matrix()
    rx, ry, rz = (np.column_stack((x, y, z)) @ rot.T).T
    base = sl.find_sleep_window(x, y, z, hr, wear, 0)
    turned = sl.find_sleep_window(rx, ry, rz, hr, wear, 0)
    assert base.window is not None and turned.window == base.window
    assert turned.threshold_deg == base.threshold_deg and turned.flags == base.flags


def _labels_for(x, y, z, hr, wear, windows):
    changes = sl.epoch_orientation_changes(x, y, z, wear)
    return sl.sleep_wake_minutes(changes, hr, wear, windows, 0)


def test_sleep_wake_epoch_sleep_wake_unknown() -> None:
    x, y, z, hr, wear = build_day()
    # 20 missing HR seconds at 11:00:00 -> that minute (and only it) unknown
    hr[11 * H : 11 * H + 20] = np.nan
    res = _labels_for(x, y, z, hr, wear, [(10 * H, 18 * H)])
    assert res.labels is not None
    lab = res.labels
    assert lab[12 * 60] == sl.SLEEP  # interior sleep minute
    assert lab[11 * 60] == sl.UNKNOWN
    assert lab[2 * 60] == sl.WAKE  # alternating angles outside window
    assert "naps_may_be_missed" in res.flags


def test_sleep_wake_jumping_angle_inside_window_is_wake() -> None:
    x, y, z, hr, wear = build_day()
    res = _labels_for(x, y, z, hr, wear, [(0, 24 * H)])
    assert res.labels is not None
    assert res.labels[2 * 60] == sl.WAKE  # 0/10 degree jumps, never inactive
    assert res.labels[12 * 60] == sl.SLEEP


def test_sleep_accounting_metrics() -> None:
    # origin is 23:00; window 23:00-07:00 (480 min)
    origin = 23 * H
    labels = np.zeros(600, dtype=np.int8)
    labels[20:450] = sl.SLEEP
    labels[200:230] = sl.WAKE
    window = (origin, origin + 480 * 60)
    acc = sl.account_sleep(labels, origin, window, bed_s=origin, rise_s=origin + 480 * 60)
    assert acc.total_sleep_time.value == 400  # 430 - 30
    # fixture adjust: onset 23:20 (20), final wake 06:50 (470)
    labels[:] = 0
    labels[20:470] = sl.SLEEP
    labels[200:230] = sl.WAKE
    acc = sl.account_sleep(labels, origin, window, bed_s=origin, rise_s=origin + 480 * 60)
    assert acc.total_sleep_time.value == 420
    assert acc.sleep_onset_latency.value == 20
    assert acc.wake_after_sleep_onset.value == 30
    assert acc.sleep_efficiency.value == 87.5
    assert abs(acc.sleep_maintenance_efficiency.value - 93.3333333) < 1e-4  # type: ignore[operator]
    assert abs(acc.sleep_midpoint.value - (3 + 5 / 60)) < 1e-9  # type: ignore[operator]

    nodiary = sl.account_sleep(labels, origin, window)
    assert nodiary.sleep_onset_latency.value is None
    assert nodiary.sleep_efficiency.value is None
    assert nodiary.total_sleep_time.value == 420


def test_sleep_accounting_unknown_gives_range_and_gate() -> None:
    origin = 0
    labels = np.zeros(480, dtype=np.int8)
    labels[20:470] = sl.SLEEP
    labels[300:304] = sl.UNKNOWN
    acc = sl.account_sleep(labels, origin, (0, 480 * 60))
    assert acc.total_sleep_time.extra["upper"] == acc.total_sleep_time.extra["lower"] + 4  # type: ignore[operator]
    labels[300:310] = sl.UNKNOWN  # run >5 min
    assert sl.account_sleep(labels, origin, (0, 480 * 60)).total_sleep_time.value is None
    assert sl.account_sleep(labels, origin, None).total_sleep_time.quality == "insufficient"


def test_sleep_duration_24h_counts_nap_once() -> None:
    labels = np.zeros(1440, dtype=np.int8)
    labels[100:520] = sl.SLEEP  # 420
    labels[800:830] = sl.SLEEP  # 30 nap
    res = sl.sleep_duration_24h(labels, 0, (0, 1440 * 60), has_candidate=True)
    assert res.value == 450
    assert sl.sleep_duration_24h(labels, 0, (0, 1440 * 60), has_candidate=False).value is None


def _week(pattern: np.ndarray) -> np.ndarray:
    return np.tile(pattern, 7).astype(np.int8)


def test_sleep_regularity_identical_days_is_100() -> None:
    day = np.zeros(1440, dtype=np.int8)
    day[:480] = 1
    assert sl.sleep_regularity_index(_week(day)).value == 100


def test_sleep_regularity_complement_is_minus_100() -> None:
    day = np.zeros(1440, dtype=np.int8)
    day[:480] = 1
    week = np.concatenate([day if i % 2 == 0 else 1 - day for i in range(7)])
    assert sl.sleep_regularity_index(week).value == -100


def test_sleep_regularity_75_percent_agreement_is_50() -> None:
    day = np.zeros(1440, dtype=np.int8)
    day[:480] = 1
    alt = day.copy()
    alt[:360] = 1 - alt[:360]
    week = np.concatenate([day if i % 2 == 0 else alt for i in range(7)])
    assert sl.sleep_regularity_index(week).value == 50


def test_sleep_regularity_missing_days_and_offset_change_null() -> None:
    day = np.zeros(1440, dtype=np.int8)
    week = _week(day)
    week[: 5 * 1440] = sl.UNKNOWN
    assert sl.sleep_regularity_index(week).value is None
    assert sl.sleep_regularity_index(_week(day), offset_changed=True).value is None


def test_sleep_target() -> None:
    assert sl.sleep_target(30).value == 480
    assert sl.sleep_target(30, 450).value == 450
    assert sl.sleep_target(None).quality == "unsupported"
    assert sl.sleep_target(15).quality == "unsupported"


def test_sleep_shortfall_7d() -> None:
    assert sl.sleep_shortfall_7d([420] * 7, 480).value == 420
    assert sl.sleep_shortfall_7d([600] + [420] * 6, 480).value == 360
    assert sl.sleep_shortfall_7d([420] * 6 + [None], 480).value is None


def test_decayed_debt_and_adjusted_target_worked_examples() -> None:
    debt = sl.sleep_debt([480, 480, 480, 480, 480, 420, 360], 480)
    assert debt.value == 150
    assert sl.sleep_debt([360, 480, 480, 480, 480, 480, 480], 480).value == 1.875
    assert sl.sleep_debt([600] * 7, 480).value == 0
    assert sl.sleep_debt([0] * 7, 540).value == 1071.5625
    assert sl.sleep_need(480, debt.value).value == 540
    assert sl.sleep_need(480, 30).value == 510
    performance = sl.sleep_performance(405, 540)
    assert performance.value == 75
    assert performance.quality == "low" and performance.evidence == "convention"
    assert performance.reasons == (sl.CONVENTION_REASON,)
    assert sl.sleep_performance(600, 540).value == 100
    assert sl.sleep_performance(0, 540).value == 0


def test_sleep_planning_rejects_missing_and_invalid_inputs() -> None:
    for target in (None, float("nan"), float("inf"), 0, 419, 541):
        assert sl.sleep_debt([480] * 7, target).value is None
        assert sl.sleep_need(target, 0).value is None
    for missing in range(7):
        nights: list[float | None] = [480] * 7
        nights[missing] = None
        result = sl.sleep_debt(nights, 480)
        assert result.value is None and result.reasons == ("seven_complete_nights_required",)
    for nights in ([], [480] * 6, [480] * 8, [float("nan")] * 7, [-1] * 7):
        assert sl.sleep_debt(nights, 480).value is None
    for debt in (-1, float("nan"), float("inf")):
        assert sl.sleep_need(480, debt).value is None
    for need in (None, 0, -1, 419, 601, float("nan"), float("inf")):
        assert sl.sleep_performance(405, need).value is None
    for tst in (None, -1, float("nan"), float("inf")):
        assert sl.sleep_performance(tst, 540).value is None


def test_window_efficiency_worked_example_and_unknown_bounds() -> None:
    labels = np.array([sl.WAKE] * 20 + [sl.SLEEP] * 420 + [sl.WAKE] * 40, dtype=np.int8)
    result = sl.sleep_window_efficiency(labels, 0, (0, 480 * 60))
    assert result.value == 87.5
    assert result.quality == "low" and result.evidence == "convention"
    assert result.reasons == ("window_based_estimate",)
    labels[:4] = sl.UNKNOWN
    result = sl.sleep_window_efficiency(labels, 0, (0, 480 * 60))
    assert result.value == 87.5
    assert np.isclose(result.extra["upper"], 88.3333333333)
    labels[:6] = sl.UNKNOWN
    assert sl.sleep_window_efficiency(labels, 0, (0, 480 * 60)).value is None


def test_window_efficiency_requires_observation_and_weights_boundary_minutes() -> None:
    labels = np.array([sl.WAKE, sl.SLEEP, sl.WAKE], dtype=np.int8)
    assert sl.sleep_window_efficiency(labels, 100, (130, 250)).value == 50
    for window in (None, (100, 100), (90, 180), (100, 300)):
        assert sl.sleep_window_efficiency(labels, 100, window).value is None
    assert sl.sleep_window_efficiency(np.zeros(480, dtype=np.int8), 0, (0, 28800)).value is None
    labels = np.ones(480, dtype=np.int8)
    labels[::2] = sl.UNKNOWN
    assert sl.sleep_window_efficiency(labels, 0, (0, 28800)).value is None


def test_sleep_target_fallback_before_seven_nights() -> None:
    need = sl.sleep_need(480, sl.sleep_debt([None] * 7, 480).value)
    assert need.value == 480
    assert need.quality == "low"
    assert "debt_not_yet_available" in need.reasons
    assert sl.sleep_performance(360, need.value).value == 75
    assert sl.sleep_performance(None, need.value).value is None


def test_window_efficiency_includes_wake_outside_the_sleep_period() -> None:
    # Synthetic 640-minute candidate with a 420-minute onset-to-final-wake period.
    labels = np.array(
        [sl.WAKE] * 100 + [sl.SLEEP] * 180 + [sl.WAKE] * 60 + [sl.SLEEP] * 180 + [sl.WAKE] * 120,
        dtype=np.int8,
    )
    full = sl.sleep_window_efficiency(labels, 0, (0, 640 * 60))
    period = sl.sleep_window_efficiency(labels, 0, (100 * 60, 520 * 60))
    assert full.value == 56.25
    assert full.extra["window_min"] == 640
    assert period.value is not None and np.isclose(period.value, 100 * 360 / 420)


@pytest.mark.parametrize("gap_s", [30, 300])
def test_short_missing_gap_preserves_window_and_unknown_accounting(gap_s: int) -> None:
    baseline = sl.find_sleep_window(*build_day(), 0)
    x, y, z, hr, wear = build_day(unknown=(14 * H, 14 * H + gap_s))
    result = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert result.window == baseline.window
    assert result.window is not None
    labels = _labels_for(x, y, z, hr, wear, [result.window]).labels
    assert labels is not None
    assert np.all(labels[14 * 60 : 14 * 60 + (gap_s + 59) // 60] == sl.UNKNOWN)
    a, b = (t // 60 for t in result.window)
    segment = labels[a:b]
    unknown = int((segment == sl.UNKNOWN).sum())
    sleep_min = int((segment == sl.SLEEP).sum())
    wake_min = int((segment == sl.WAKE).sum())
    assert unknown == (gap_s + 59) // 60
    accounting = sl.account_sleep(labels, 0, result.window)
    assert accounting.total_sleep_time.value == sleep_min
    inner = segment[
        np.flatnonzero(segment == sl.SLEEP)[0] : np.flatnonzero(segment == sl.SLEEP)[-1] + 1
    ]
    inner_wake = int((inner == sl.WAKE).sum())
    assert accounting.wake_after_sleep_onset.value == inner_wake
    assert sleep_min + wake_min + unknown == segment.size
    assert accounting.total_sleep_time.extra == {"lower": sleep_min, "upper": sleep_min + unknown}
    assert accounting.wake_after_sleep_onset.extra == {
        "lower": inner_wake,
        "upper": inner_wake + unknown,
    }
    daily = sl.sleep_duration_24h(labels, 0, (0, DAY), has_candidate=True)
    assert daily.value == int((labels == sl.SLEEP).sum())


@pytest.mark.parametrize("gap_s", [305, 1200])
def test_long_missing_gap_does_not_bridge(gap_s: int) -> None:
    result = sl.find_sleep_window(*build_day(unknown=(14 * H, 14 * H + gap_s)), 0)
    assert result.window is not None
    assert not (result.window[0] < 14 * H < 14 * H + gap_s < result.window[1])


def test_many_short_gaps_still_require_whole_window_coverage() -> None:
    x, y, z, hr, wear = build_day()
    for hour in range(11, 18):
        x[hour * H : hour * H + 300] = np.nan
        y[hour * H : hour * H + 300] = np.nan
        z[hour * H : hour * H + 300] = np.nan
    result = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert result.window is None  # filter-expanded missing coverage exceeds 10%


def test_short_gap_does_not_erase_four_hour_night() -> None:
    baseline = sl.find_sleep_window(*build_day((12 * H, 16 * H)), 0)
    result = sl.find_sleep_window(*build_day((12 * H, 16 * H), unknown=(14 * H, 14 * H + 30)), 0)
    assert baseline.window is not None and result.window == baseline.window


@pytest.mark.parametrize("gap_s, bridged", [(300, True), (1200, False)])
def test_invalid_gravity_counts_as_unknown_for_bridge_bound(gap_s: int, bridged: bool) -> None:
    x, y, z, hr, wear = build_day()
    x[14 * H : 14 * H + gap_s] = 0
    y[14 * H : 14 * H + gap_s] = 0
    z[14 * H : 14 * H + gap_s] = 0
    # A single NaN must not disguise a longer run of invalid finite vectors.
    x[14 * H] = np.nan
    result = sl.find_sleep_window(x, y, z, hr, wear, 0)
    assert result.window is not None
    spans_gap = result.window[0] < 14 * H < 14 * H + gap_s < result.window[1]
    assert spans_gap == bridged
