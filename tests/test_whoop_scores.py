"""WHOOP-comparable estimates: worked examples with synthetic input only (science.md §6.9)."""

import math

import numpy as np
import pytest

from pulso.analytics import heart
from pulso.analytics import whoop_scores as w
from pulso.store import activity_labels


def test_strain_worked_example() -> None:
    # 60 minutes at 100 bpm: L = 60 * exp(0) = 60; 0.78115 * 60**0.40855 = 4.1610.
    r = w.day_strain_estimate(np.full(3600, 100.0), 60, in_progress=False)
    assert r.value == pytest.approx(4.16100, abs=1e-4)
    assert r.details["load"] == pytest.approx(60.0)
    assert r.quality == "low" and "whoop_approx_strain" in r.reasons
    assert "day_in_progress" not in r.reasons


def test_strain_below_threshold_is_zero_and_minutes_need_half_coverage() -> None:
    assert w.day_strain_estimate(np.full(3600, 90.0), 60, in_progress=False).value == 0.0
    sparse = np.full(3600, np.nan)
    sparse[:29] = 120.0  # fewer than 30 valid seconds in the minute
    assert w.day_strain_estimate(sparse, 60, in_progress=False).value is None


def test_running_strain_of_an_unfinished_day_is_flagged() -> None:
    r = w.day_strain_estimate(np.full(1800, 110.0), 30, in_progress=True)
    load = 30 * math.exp(0.065 * 10)
    assert r.value == pytest.approx(0.78115 * load**0.40855)
    assert "day_in_progress" in r.reasons and "hr_coverage_below_80pct" not in r.reasons


def test_strain_saturates_at_21_and_flags_low_coverage() -> None:
    r = w.day_strain_estimate(np.full(3600 * 3, 190.0), 1440, in_progress=False)
    assert r.value == 21.0
    assert {"saturated", "hr_coverage_below_80pct"} <= set(r.reasons)


def test_session_strain_uses_the_same_model() -> None:
    hr = np.full(1800, 130.0)
    day = w.day_strain_estimate(hr, 30, in_progress=False)
    session = w.session_strain_estimate(hr)
    assert session.value == day.value and session.id == "session_strain_estimate"
    assert "session_strain_not_additive" in session.reasons


def test_strain_need_and_debt_rules() -> None:
    assert w.strain_need_min(0) == 0.0
    assert w.strain_need_min(10) == pytest.approx(12.3576, abs=1e-3)
    assert w.debt_min(500, 440) == pytest.approx(30.0)  # 1/2 of a 60 min shortfall
    assert w.debt_min(800, 100) == pytest.approx(127.8)  # capped at 7,668,000 ms
    assert w.debt_min(400, 480) == 0.0  # a surplus never repays or goes negative


def test_sleep_need_adds_parts_and_subtracts_naps() -> None:
    last = w.LastScoredSleep(520.0, 440.0, 1)
    r = w.sleep_need_estimate(480.0, last, 10.0, 20.0)
    assert r.value == pytest.approx(480 + 40 + 12.3576 - 20, abs=1e-3)
    assert r.details["debt_min"] == 40.0 and r.details["nap_credit_min"] == 20.0
    assert not {"debt_chain_start", "strain_need_unavailable"} & set(r.reasons)


def test_sleep_need_fallbacks_are_flagged_not_null() -> None:
    r = w.sleep_need_estimate(None, None, None, 0.0)
    assert r.value == 480.0
    assert {"debt_chain_start", "strain_need_unavailable", "baseline_default_no_adult_profile"} <= (
        set(r.reasons)
    )
    held = w.sleep_need_estimate(480.0, w.LastScoredSleep(500, 400, 3), 14.0, 0.0)
    assert "debt_from_earlier_night" in held.reasons and "strain_above_fit_range" in held.reasons


def test_sleep_performance_worked_examples() -> None:
    at_need = w.sleep_performance_estimate(500.0, 500.0)
    assert at_need.value == pytest.approx(90.14036, abs=1e-4)
    assert "consistency_assumed_80" in at_need.reasons
    assert w.sleep_performance_estimate(400.0, 500.0).value == pytest.approx(85.9145, abs=1e-3)
    assert w.sleep_performance_estimate(500.0, 500.0, 90.0).value == pytest.approx(92.499, abs=1e-3)
    assert w.sleep_performance_estimate(900.0, 500.0, 100.0).value == pytest.approx(
        98.678, abs=1e-3
    )
    assert w.sleep_performance_estimate(50.0, 500.0).value == 0.0
    assert w.sleep_performance_estimate(None, 500.0).value is None
    assert w.sleep_performance_estimate(400.0, None).value is None


def _nights(n: int) -> list[w.EarlierNight]:
    return [w.EarlierNight(50.0, 55.0, 80.0)] * n


def test_recovery_is_calibrating_for_the_first_three_nights() -> None:
    for earlier in (0, 1, 2):
        r = w.recovery_estimate(_nights(earlier), 50.0, 55.0, 80.0)
        assert r.value is None and "recovery_calibrating" in r.reasons
        assert r.details["calibration_nights_done"] == earlier + 1
        assert r.details["calibration_nights_required"] == 3


def test_recovery_at_baseline_is_the_intercept() -> None:
    r = w.recovery_estimate(_nights(3), 50.0, 55.0, 80.0)
    assert r.value == pytest.approx(100 / (1 + math.exp(-1.57883)), abs=1e-6)
    assert r.quality == "low" and r.evidence == "experimental"
    assert "whoop_approx_recovery" in r.reasons


def test_recovery_moves_with_hrv_resting_hr_and_sleep() -> None:
    base = w.recovery_estimate(_nights(3), 50.0, 55.0, 80.0).value
    assert base is not None
    higher_hrv = w.recovery_estimate(_nights(3), 50.0 * math.exp(0.2), 55.0, 80.0).value
    assert higher_hrv == pytest.approx(100 / (1 + math.exp(-(1.57883 + 2.45494 * 0.2))), abs=1e-6)
    assert w.recovery_estimate(_nights(3), 50.0, 60.0, 80.0).value < base  # type: ignore[operator]
    assert w.recovery_estimate(_nights(3), 50.0, 55.0, 60.0).value < base  # type: ignore[operator]


def test_recovery_without_sleep_leaves_the_term_out_and_needs_inputs() -> None:
    r = w.recovery_estimate(_nights(3), 50.0, 55.0, None)
    assert r.value is not None and "recovery_sleep_term_omitted" in r.reasons
    assert w.recovery_estimate(_nights(5), None, 55.0, 80.0).reasons[-1] == "recovery_hrv_missing"
    assert w.recovery_estimate(_nights(5), 50.0, None, 80.0).reasons[-1] == "recovery_rhr_missing"


def test_recovery_bands() -> None:
    assert [w.recovery_band(v) for v in (0, 33.9, 34, 66.9, 67, 100)] == [
        "red",
        "red",
        "yellow",
        "yellow",
        "green",
        "green",
    ]


def test_whoop_zone_edges_are_40_60_70_80_90_of_reserve() -> None:
    # rest 60, max 180: boundaries 108, 132, 144, 156, 168, 180.
    hr = np.array([107, 108, 132, 144, 156, 168, 181], dtype=float).repeat(60)
    z = heart.hr_zone_minutes(hr, 60, 180, edges=heart.WHOOP_ZONE_EDGES)
    assert z.boundaries_bpm == (108.0, 132.0, 144.0, 156.0, 168.0, 180.0)
    assert list(z.minutes.values()) == [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
    default = heart.hr_zone_minutes(hr, 60, 180)  # Pulso's own 50 % scheme is unchanged
    assert default.boundaries_bpm[0] == 120.0


def test_user_session_absorbs_automatic_bouts_and_keeps_the_label() -> None:
    labels = [
        {
            "session_id": "user-1",
            "start_ts": 1000,
            "end_ts": 5000,
            "sport": None,
            "confirmed": 1,
            "origin": "user",
        },
        {
            "session_id": "auto-1500-2500",
            "start_ts": 1500,
            "end_ts": 2500,
            "sport": "Golf",
            "confirmed": 1,
            "origin": "automatic",
        },
    ]
    merged = activity_labels.merge([(1200, 1800), (4500, 5200), (8000, 9000)], labels)
    assert [(m["id"], m["origin"]) for m in merged] == [
        ("user-1", "user"),
        ("auto-8000-9000", "automatic"),
    ]
    assert merged[0]["sport"] == "Golf" and merged[0]["confirmed"] is True


def test_user_sport_wins_over_an_absorbed_label() -> None:
    labels = [
        {
            "session_id": "u",
            "start_ts": 0,
            "end_ts": 100,
            "sport": "Run",
            "confirmed": 1,
            "origin": "user",
        },
        {
            "session_id": "auto-10-50",
            "start_ts": 10,
            "end_ts": 50,
            "sport": "Golf",
            "confirmed": 1,
            "origin": "automatic",
        },
    ]
    assert activity_labels.merge([], labels)[0]["sport"] == "Run"
