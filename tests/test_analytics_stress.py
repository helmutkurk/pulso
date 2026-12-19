"""Synthetic recipes of science.md §11.3 (autonomic load while still, Pulso convention)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from pulso.analytics import hrv, stress
from tests.rr_synth import quiet_signals

AGE = 45
RHR = 55.0
BASE = math.log(60.0)


@pytest.mark.parametrize(
    ("hr", "rmssd", "score", "level"),
    [
        (55.0, 60.0, 0.0, 0),
        (70.0, 60.0, 0.25, 1),
        (85.0, 60.0, 0.50, 2),
        (100.0, 15.0, 1.0, 3),
        (50.0, 90.0, 0.0, 0),
    ],
)
def test_window_load_worked_examples(hr: float, rmssd: float, score: float, level: int) -> None:
    load = stress.window_load(hr, rmssd, RHR, BASE)
    assert load.score == pytest.approx(score)
    assert load.level == level
    assert stress.LEVEL_LABELS[level] in ("Low", "Moderate", "Elevated", "High")


def test_window_load_rejects_zero_variability() -> None:
    with pytest.raises(ValueError):
        stress.window_load(60.0, 0.0, RHR, BASE)


def _rr_by_window(amplitudes: list[float], t0: float = -3.0) -> hrv.RRSeries:
    """One continuous run alternating 1000 +/- a/2 ms (RMSSD a) per 300-s window."""
    rr: list[float] = []
    ends: list[float] = []
    t, i = t0, 0
    limit = len(amplitudes) * 300 + 3
    while t < limit:
        a = amplitudes[min(max(int(t // 300), 0), len(amplitudes) - 1)]
        value = 1000.0 + (a / 2 if i % 2 else -a / 2)
        t += value / 1000.0
        rr.append(value)
        ends.append(t)
        i += 1
    return hrv.RRSeries(np.asarray(rr), np.asarray(ends), np.zeros(len(rr), dtype=np.int64))


def _day(
    hr_per_window: list[float], moving: tuple[int, ...] = (), excluded_w: tuple[int, ...] = ()
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n = len(hr_per_window) * 300
    _, angle, worn = quiet_signals(n)
    hr = np.repeat(np.asarray(hr_per_window, dtype=np.float64), 300)
    excluded = np.zeros(n, dtype=bool)
    for w in moving:
        theta = np.radians(5.0 * np.arange(300))
        angle[w * 300 : (w + 1) * 300] = np.column_stack(
            [np.zeros(300), np.sin(theta), np.cos(theta)]
        )
    for w in excluded_w:
        excluded[w * 300 : (w + 1) * 300] = True
    return hr, angle, worn, excluded


def _run(series, hr, angle, worn, excluded, rhr=RHR, base=BASE, age=AGE):
    mask = hrv.rr_artifact_mask(series, age) if age is not None else None
    return stress.autonomic_load_still(series, mask, hr, angle, worn, excluded, hr.size, rhr, base)


def test_daily_mean_of_scored_still_windows_and_window_states() -> None:
    # Windows 0-3 still and scored, 4 moving (active), 5 inside a sleep candidate.
    series = _rr_by_window([60.0, 60.0, 60.0, 15.0, 60.0, 60.0])
    hr, angle, worn, excluded = _day([55, 70, 85, 100, 70, 70], moving=(4,), excluded_w=(5,))
    day = _run(series, hr, angle, worn, excluded)
    assert [w.state for w in day.windows] == [
        "scored",
        "scored",
        "scored",
        "scored",
        "not_still",
        "excluded",
    ]
    assert [w.load.level for w in day.windows[:4] if w.load] == [0, 1, 2, 3]
    assert day.result.value == pytest.approx(43.8)  # 100 * mean(0, .25, .5, 1) = 43.75
    assert day.result.quality == "low" and day.result.evidence == "convention"
    details = day.result.details
    assert details["still_windows"] == 4 and details["scored_windows"] == 4
    assert details["level_3_minutes"] == 5.0 and details["rr_coverage_still_pct"] == 100.0


def test_active_windows_are_never_scored() -> None:
    series = _rr_by_window([60.0] * 4)
    hr, angle, worn, excluded = _day([90] * 4, moving=(0, 1, 2, 3))
    day = _run(series, hr, angle, worn, excluded)
    assert day.result.value is None
    assert day.result.reasons == ("no_still_waking_windows",)
    assert all(w.state == "not_still" and w.load is None for w in day.windows)


def test_null_without_motion_data() -> None:
    series = _rr_by_window([60.0] * 4)
    hr, angle, worn, excluded = _day([70] * 4)
    angle[:] = np.nan
    day = _run(series, hr, angle, worn, excluded)
    assert day.result.value is None and day.result.quality == "insufficient"
    assert day.result.reasons == ("no_still_waking_windows",)


def test_null_when_all_windows_are_sleep() -> None:
    series = _rr_by_window([60.0] * 4)
    hr, angle, worn, excluded = _day([70] * 4, excluded_w=(0, 1, 2, 3))
    assert _run(series, hr, angle, worn, excluded).result.reasons == ("no_still_waking_windows",)


def test_low_rr_coverage_hides_the_value() -> None:
    # RR only covers the first of four still windows.
    series = _rr_by_window([60.0])
    hr, angle, worn, excluded = _day([70] * 4)
    day = _run(series, hr, angle, worn, excluded)
    assert day.result.value is None
    assert day.result.reasons == ("rr_coverage_still_low",)
    assert day.result.details["scored_windows"] == 1
    assert day.result.details["rr_coverage_still_pct"] == pytest.approx(25.0)
    assert [w.state for w in day.windows] == ["scored", "unscored", "unscored", "unscored"]


@pytest.mark.parametrize(
    ("kwargs", "reason", "quality"),
    [
        ({"rhr": None}, "resting_hr_sleep_missing", "insufficient"),
        ({"base": None}, "fewer_than_5_prior_nights", "insufficient"),
        ({"age": None}, "birth_date_missing", "unsupported"),
    ],
)
def test_missing_references_give_null(kwargs: dict, reason: str, quality: str) -> None:
    series = _rr_by_window([60.0] * 4)
    hr, angle, worn, excluded = _day([70] * 4)
    day = _run(series, hr, angle, worn, excluded, **kwargs)
    assert day.result.value is None
    assert day.result.reasons == (reason,) and day.result.quality == quality
    assert all(w.load is None for w in day.windows)


def test_unverified_rr_is_unsupported() -> None:
    good = _rr_by_window([60.0] * 4)
    series = hrv.RRSeries(good.rr_ms, good.beat_end_s, good.run_id, order_verified=False)
    hr, angle, worn, excluded = _day([70] * 4)
    day = stress.autonomic_load_still(series, None, hr, angle, worn, excluded, hr.size, RHR, BASE)
    assert day.result.reasons == (hrv.UNVERIFIED,) and day.result.quality == "unsupported"
