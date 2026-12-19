"""Synthetic recipes of science.md §2 (data quality)."""

from __future__ import annotations

import numpy as np
import pytest

from pulso.analytics import quality as q


def test_wear_state_no_events_and_explicit_off() -> None:  # wear_state
    hr = np.full(10, 60.0)
    state, conflicts = q.wear_state(hr)
    assert (state == q.WEAR_PROBABLE_ON).all() and conflicts == 0
    state, conflicts = q.wear_state(hr, events=[(3, False), (7, True)])
    assert (state[3:7] == q.WEAR_OFF).all() and conflicts == 4
    assert (state[7:] == q.WEAR_ON).all() and (state[:3] == q.WEAR_PROBABLE_ON).all()
    unknown, _ = q.wear_state(np.full(10, np.nan))
    assert (unknown == q.WEAR_UNKNOWN).all()


def test_wear_state_event_stops_at_record_gap() -> None:
    hr = np.full(1000, 60.0)
    present = np.ones(1000, dtype=bool)
    present[100:500] = False  # >300 s gap
    state, _ = q.wear_state(hr, events=[(0, True)], record_present=present)
    assert state[0] == q.WEAR_ON and state[-1] == q.WEAR_PROBABLE_ON


def test_wear_minutes() -> None:  # wear_minutes
    state = np.concatenate(
        [np.full(3600, q.WEAR_ON), np.full(1800, q.WEAR_PROBABLE_ON), np.full(600, q.WEAR_OFF)]
    )
    res = q.wear_minutes(state)
    assert res.value == 90 and res.quality == "low"
    assert res.details["confirmed_min"] == 60 and res.details["probable_min"] == 30
    assert q.wear_minutes(np.full(60, q.WEAR_ON)).quality == "ok"
    assert q.wear_minutes(np.empty(0, dtype=np.int64)).value is None
    assert q.wear_minutes(np.full(60, q.WEAR_UNKNOWN)).value is None
    assert q.wear_minutes(np.full(60, q.WEAR_OFF)).value == 0


def test_hr_coverage_pct() -> None:  # hr_coverage_pct
    hr = np.full(300, 60.0)
    hr[270:] = np.nan
    assert q.hr_coverage_pct(hr, np.ones(300, bool)).value == pytest.approx(90.0)
    assert q.hr_coverage_pct(hr, np.zeros(300, bool)).value == 0.0
    assert q.hr_coverage_pct(np.empty(0), np.empty(0, bool)).value is None


def test_accel_coverage_pct() -> None:  # accel_coverage_pct
    valid = np.zeros(300, bool)
    valid[:240] = True
    worn = np.ones(300, bool)
    assert q.accel_coverage_pct(valid, worn, True).value == pytest.approx(80.0)
    unk = q.accel_coverage_pct(valid, worn, False)
    assert unk.value is None and unk.quality == "unsupported"


def test_rr_coverage_pct_overlap_not_extra() -> None:  # rr_coverage_pct
    ends = np.array([100.0, 200.0, 290.0, 291.0])
    rr = np.array([100000.0, 100000.0, 85000.0, 85000.0])  # last two overlap each other
    acc = np.ones(4, bool)
    assert q.rr_coverage_pct(rr, ends, acc, 0.0, 300.0, True).value == pytest.approx(
        100 * 286 / 300
    )
    assert q.rr_coverage_pct(rr, ends, acc, 0.0, 300.0, False).quality == "unsupported"
    assert q.rr_coverage_pct(rr, ends, acc, 0.0, 0.0, True).value is None
    assert q.rr_coverage_pct(rr, ends, ~acc, 0.0, 300.0, True).value == 0.0


def test_rr_coverage_285_of_300() -> None:
    ends = np.array([285.0])
    assert q.rr_coverage_pct(
        np.array([285000.0]), ends, np.ones(1, bool), 0.0, 300.0, True
    ).value == pytest.approx(95.0)


def test_rr_density_and_retention() -> None:  # rr_density
    dens, ret = q.rr_density(300, 297, 300)
    assert dens.value == pytest.approx(1.0) and ret.value == pytest.approx(99.0)
    dens, ret = q.rr_density(0, 0, 300)
    assert dens.value == 0.0 and ret.value is None
    assert q.rr_density(10, 10, 0)[0].value is None


def test_rr_artifact_pct() -> None:  # rr_artifact_pct
    assert q.rr_artifact_pct(3, 300, True).value == pytest.approx(1.0)
    assert q.rr_artifact_pct(0, 0, True).value is None
    assert q.rr_artifact_pct(3, 300, False).quality == "unsupported"


def test_signal_quality_score() -> None:  # signal_quality_score
    hr = q.signal_quality_score("hr", 90.0)
    assert hr.value == 90.0 and hr.quality == "low"
    rr = q.signal_quality_score("rr", 95.0, 98, 100)
    assert rr.value == pytest.approx(93.1) and rr.quality == "low"
    assert q.signal_quality_score("motion", 96.0).quality == "ok"
    assert q.signal_quality_score("motion", 50.0).quality == "insufficient"
    assert q.signal_quality_score("rr", 95.0, 0, 0).value is None


def test_unsupported_metrics_are_always_null() -> None:  # §12
    for metric_id in q.UNSUPPORTED_METRICS:
        res = q.unsupported_metric(metric_id)
        assert res.value is None and res.quality == "unsupported" and res.reasons
