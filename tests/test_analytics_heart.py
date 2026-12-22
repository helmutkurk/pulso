"""Synthetic recipes of science.md §3 (heart rate)."""

from __future__ import annotations

import numpy as np

from pulso.analytics import heart as h
from pulso.analytics._signal import clean_hr


def _tilt(angle_deg: np.ndarray) -> np.ndarray:
    """Per-second unit gravity vectors tilted by ``angle_deg`` in the x-z plane."""
    a = np.radians(angle_deg)
    return np.column_stack((np.cos(a), np.zeros(a.size), np.sin(a)))


def _fixture() -> np.ndarray:
    return np.repeat([50.0, 70.0, 90.0], 60)


def test_preprocessing_spike_removed_and_sustained_kept() -> None:  # §1.2
    out = clean_hr(np.array([60, 60, 150, 60, 60.0]))
    assert np.isnan(out[2]) and np.isfinite(out[[0, 1, 3, 4]]).all()
    keep = clean_hr(np.array([60, 100, 100, 100, 60.0]))
    assert keep.tolist() == [60, 100, 100, 100, 60]


def test_hr_min_avg_max() -> None:  # hr_min, hr_avg, hr_max
    hr = _fixture()
    assert h.hr_min(hr).value == 50 and h.hr_max(hr).value == 90 and h.hr_avg(hr).value == 70
    assert h.hr_avg(hr[:120]).value == 60


def test_descriptive_insufficient_and_empty() -> None:
    assert h.hr_min(np.empty(0)).quality == "insufficient"
    assert h.hr_avg(np.full(59, 60.0)).value is None
    assert h.hr_max(np.full(100, np.nan)).value is None


def _night(window_hr: list[float], onset: int = 0):
    n = onset + 300 * len(window_hr)
    hr = np.repeat(np.asarray(window_hr, dtype=float), 300)
    return hr, _tilt(np.full(n, 30.0)), np.ones(n, dtype=bool)


def test_resting_hr_sleep_six_windows() -> None:
    hr, ang, sleep = _night([50, 52, 54, 56, 58, 60])
    res = h.resting_hr_sleep(hr, ang, sleep, 0, hr.size, True)
    assert res.value == 55 and res.n == 6


def test_resting_hr_sleep_five_windows_null_and_gates() -> None:
    hr, ang, sleep = _night([50, 52, 54, 56, 58])
    assert h.resting_hr_sleep(hr, ang, sleep, 0, hr.size, True).value is None
    hr, ang, sleep = _night([50, 52, 54, 56, 58, 60])
    assert h.resting_hr_sleep(hr, ang, sleep, 0, hr.size, False).value is None
    sleep[:300] = False  # a non-sleep window is dropped → five left
    assert h.resting_hr_sleep(hr, ang, sleep, 0, hr.size, True).value is None
    hr[600:700] = np.nan  # gap >10 s
    sleep[:] = True
    assert h.resting_hr_sleep(hr, ang, sleep, 0, hr.size, True).value is None


def test_resting_hr_daytime_percentile_and_null() -> None:
    hr = np.repeat([60.0, 65.0, 70.0, 75.0, 80.0], 300)
    ang = _tilt(np.full(hr.size, 30.0))
    none = np.zeros(hr.size, dtype=bool)
    assert h.resting_hr_daytime(hr, ang, none, none).value == 64
    assert h.resting_hr_daytime(hr[:600], ang[:600], none[:600], none[:600]).value is None


def test_resting_hr_daytime_excludes_post_exercise_and_motion() -> None:
    hr = np.repeat([60.0, 65.0, 70.0, 75.0, 80.0], 300)
    ang = _tilt(np.full(hr.size, 30.0))
    none = np.zeros(hr.size, dtype=bool)
    exercise = none.copy()
    exercise[0] = True  # blocks the first 30 min after → everything
    assert h.resting_hr_daytime(hr, ang, none, exercise).value is None
    moving = _tilt(30.0 + np.where(np.arange(hr.size) // 5 % 2 == 0, 0.0, 20.0))
    assert h.resting_hr_daytime(hr, moving, none, none).value is None


def test_hrmax_estimate() -> None:
    assert h.hrmax_estimate(40).value == 180
    assert abs(h.hrmax_estimate(40, "gulati").value - 170.8) < 1e-9
    over = h.hrmax_estimate(40, override=190)
    assert over.value == 190 and "user_supplied" in over.reasons
    assert h.hrmax_estimate(10).value is None
    assert h.hrmax_estimate(90).quality == "low"
    assert h.hrmax_estimate(40, override=60).value is None


def test_hr_zone_minutes_boundaries() -> None:
    hr = np.repeat([119.0, 120, 132, 144, 156, 168, 181], 60)
    z = h.hr_zone_minutes(hr, 60, 180)
    assert z.boundaries_bpm == (120, 132, 144, 156, 168, 180)
    assert z.minutes["below_zone"] == 1 and z.minutes["above_reference"] == 1
    assert all(z.minutes[k] == 1 for k in ("zone_1", "zone_2", "zone_3", "zone_4", "zone_5"))
    top = h.hr_zone_minutes(np.full(60, 180.0), 60, 180)
    assert top.minutes["zone_5"] == 1


def test_hr_zone_minutes_gates() -> None:
    assert h.hr_zone_minutes(np.full(30, 100.0), 60, 180).quality == "insufficient"
    assert h.hr_zone_minutes(np.full(100, 100.0), 180, 60).quality == "insufficient"
    hr = np.concatenate([np.full(60, 130.0), np.full(60, np.nan)])
    z = h.hr_zone_minutes(hr, 60, 180, session=True)
    assert z.quality == "low" and z.unknown_minutes == 1


def _exercise(stop: int = 600, post: float = 130.0, pre: float = 160.0):
    n = stop + 200
    hr = np.concatenate([np.full(stop, pre), np.full(200, 150.0)])
    hr[stop + 55 : stop + 65] = post
    return hr, _tilt(np.full(n, 30.0)), stop


def test_heart_rate_recovery_60s() -> None:
    hr, ang, t0 = _exercise()
    assert h.heart_rate_recovery_60s(hr, ang, t0, 60, 190, True).value == 30
    hr, ang, t0 = _exercise(post=165.0)
    res = h.heart_rate_recovery_60s(hr, ang, t0, 60, 190, True)
    assert res.value == -5 and "hr_did_not_fall" in res.reasons


def test_heart_rate_recovery_gates() -> None:
    hr, ang, t0 = _exercise()
    short = h.heart_rate_recovery_60s(hr[: t0 + 100], ang[: t0 + 100], t0, 60, 190, True)
    assert short.value is None
    hr2 = hr.copy()
    hr2[t0 + 55 : t0 + 65] = np.nan
    assert h.heart_rate_recovery_60s(hr2, ang, t0, 60, 190, True).value is None
    low = h.heart_rate_recovery_60s(np.full(hr.size, 100.0), ang, t0, 60, 190, True)
    assert low.value is None  # pre-stop reserve < 0.60
    deg = np.full(hr.size, 30.0)
    deg[t0:] += np.where(np.arange(hr.size - t0) // 5 % 2 == 0, 0.0, 15.0)
    moving = _tilt(deg)
    auto = h.heart_rate_recovery_60s(hr, moving, t0, 60, 190, False)
    assert auto.value is None
    assert (
        "possible_post_activity_hr_recovery"
        in h.heart_rate_recovery_60s(hr, ang, t0, 60, 190, False).reasons
    )


def test_exercise_candidates() -> None:  # §3.3 session helper
    n = 3600
    hr = np.full(n, 60.0)
    hr[600:1860] = 150.0
    deg = np.full(n, 30.0)
    deg[600:1860] += np.where(np.arange(1260) // 5 % 2 == 0, 0.0, 10.0)
    ang = _tilt(deg)
    assert h.exercise_candidates(hr, ang, 60, 190) == [(600, 1860)]
    assert h.exercise_candidates(hr[:1000], ang[:1000], 60, 190) == []  # run shorter than 10 min
    hr[1200:1260] = np.nan  # unknown minute breaks the run into two 10-min runs
    assert h.exercise_candidates(hr, ang, 60, 190) == [(600, 1200), (1260, 1860)]
    assert h.exercise_candidates(hr, ang, 190, 60) == []


def test_hr_rest_reference() -> None:  # §3.1 reference selection
    days = np.array([50.0, np.nan, 60.0, np.nan, 58.0])
    assert h.hr_rest_reference(days).value == 58
    assert h.hr_rest_reference(days, override=52).value == 52
    assert h.hr_rest_reference(days[:2]).value is None
    assert h.hr_rest_reference(np.empty(0)).value is None
    assert h.hr_rest_reference(days, override=10).value is None


def test_hr_rest_reference_sleep_fallback() -> None:  # §3.1 fallback chain
    nan = np.nan
    sleep = np.array([nan, 54.0, nan, 56.0, 58.0, nan, nan, 60.0])
    two_days = np.array([nan, nan, 58.0, 60.0])
    fallback = h.hr_rest_reference(two_days, sleep_resting=sleep)
    assert fallback.value == 57.0
    assert fallback.quality == "low"
    assert fallback.reasons == (h.REST_FROM_SLEEP,)
    assert fallback.n == 4
    # a single sleep value (new user, one night) is enough
    one = h.hr_rest_reference(np.full(7, nan), sleep_resting=np.array([nan] * 7 + [60.0]))
    assert one.value == 60.0 and one.reasons == (h.REST_FROM_SLEEP,)
    # override and >=3 daytime days win over sleep
    assert h.hr_rest_reference(two_days, override=52, sleep_resting=sleep).value == 52
    three = h.hr_rest_reference(np.array([58.0, 60.0, 62.0]), sleep_resting=sleep)
    assert three.value == 60.0 and three.reasons == ()
    # an invalid override is not rescued by sleep
    assert h.hr_rest_reference(two_days, override=10, sleep_resting=sleep).value is None
    # nothing available -> missing
    assert h.hr_rest_reference(two_days, sleep_resting=np.full(8, nan)).value is None
    assert h.hr_rest_reference(two_days, sleep_resting=None).value is None


def test_exercise_rounds_bridge_only_short_known_pauses() -> None:
    # Five three-minute rounds, one-minute recoveries: no ten-minute continuous run.
    hr = np.repeat(np.tile([145.0, 145.0, 145.0, 90.0], 5), 60)
    ang = _tilt(np.where(np.arange(hr.size) // 5 % 2, 30.0, 50.0))
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == [(0, 19 * 60)]
    assert h.exercise_candidates(np.full(hr.size, 90.0), ang, 66.75, 192.6) == []
    assert h.exercise_candidates(hr, _tilt(np.full(hr.size, 30.0)), 66.75, 192.6) == []
    hr[3 * 60 : 4 * 60] = np.nan
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == [(4 * 60, 19 * 60)]
    # Isolated effort separated by three-minute pauses cannot accumulate into a session.
    scattered = np.repeat(np.tile([145.0, 90.0, 90.0, 90.0], 5), 60)
    assert h.exercise_candidates(scattered, ang, 66.75, 192.6) == []


def test_rounds_tolerate_bounded_motion_loss_but_not_unknown_hr() -> None:
    hr = np.full(32 * 60, 145.0)
    ang = _tilt(np.where(np.arange(hr.size) // 5 % 2, 30.0, 50.0))
    ang[9 * 60 : 10 * 60] = np.nan
    ang[18 * 60 : 19 * 60] = np.nan
    ang[25 * 60 : 26 * 60] = np.nan
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == [(0, 32 * 60)]
    hr[9 * 60 : 10 * 60] = np.nan
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == [(10 * 60, 32 * 60)]


def test_intermittent_light_activity_needs_intensity_corroboration() -> None:
    hr = np.repeat(np.tile([120.0, 120.0, 120.0, 90.0], 5), 60)
    ang = _tilt(np.where(np.arange(hr.size) // 5 % 2, 30.0, 50.0))
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == []
    hr[:] = 120  # the original ten-minute continuous criterion still works
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == [(0, hr.size)]
    ang[8 * 60 : 12 * 60] = np.nan  # a long motion gap still splits candidates
    assert h.exercise_candidates(hr, ang, 66.75, 192.6) == []
