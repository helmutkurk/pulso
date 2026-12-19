from __future__ import annotations

import json
from pathlib import Path

import pytest

from pulso.analytics import norms
from pulso.analytics.norms import loader


def _band(metric: str, age: float, sex: str, value: float) -> str | None:
    r = norms.percentile_band(metric, age, sex, value)
    return r.band if r else None


def test_vo2max_friend_male_30s() -> None:
    r = norms.percentile_band("vo2max_ml_kg_min", 35, "male", 42.4)
    assert r is not None
    assert r.band == "typical"
    assert r.percentile == 50.0
    assert r.source_id == "kaminsky2015_friend"


def test_vo2max_interpolation_and_bounds() -> None:
    r = norms.percentile_band(
        "vo2max_ml_kg_min", 24, "female", 34.05
    )  # between p25 30.5 and p50 37.6
    assert r is not None and r.percentile is not None
    assert r.band == "typical"
    assert 25.0 < r.percentile < 50.0
    low = norms.percentile_band("vo2max_ml_kg_min", 55, "male", 15.0)
    assert low is not None
    assert (low.band, low.percentile, low.percentile_bound) == ("below", 5.0, "at_most")
    high = norms.percentile_band("vo2max_ml_kg_min", 72, "female", 30.0)
    assert high is not None
    assert (high.band, high.percentile, high.percentile_bound) == ("above", 95.0, "at_least")


def test_age_band_edges() -> None:
    a = norms.percentile_band("vo2max_ml_kg_min", 29.9, "male", 48.0)
    b = norms.percentile_band("vo2max_ml_kg_min", 30, "male", 50.0)
    assert a is not None and a.percentile == 50.0
    assert b is not None and b.band == "above"


def test_resting_hr_sex_specific() -> None:
    assert _band("resting_heart_rate_bpm", 40, "male", 49) == "below"
    assert _band("resting_heart_rate_bpm", 40, "female", 52) == "below"
    assert _band("resting_heart_rate_bpm", 40, "male", 52) == "typical"
    assert _band("resting_heart_rate_bpm", 40, "female", 83) == "above"


def test_respiratory_rate_any_sex() -> None:
    assert (
        norms.percentile_band("nocturnal_respiratory_rate_per_min", 30, "female", 15.4).band
        == "typical"
    )  # type: ignore[union-attr]
    assert (
        norms.percentile_band("nocturnal_respiratory_rate_per_min", 30, "male", 11.5).band
        == "below"
    )  # type: ignore[union-attr]
    assert (
        norms.percentile_band("nocturnal_respiratory_rate_per_min", 30, "male", 19.5).band
        == "above"
    )  # type: ignore[union-attr]


def test_rmssd_mean_sd() -> None:
    assert _band("rmssd_short_term_ms", 45, "male", 42) == "typical"
    assert _band("rmssd_short_term_ms", 45, "male", 26.9) == "below"
    assert _band("rmssd_short_term_ms", 45, "male", 57.1) == "above"


@pytest.mark.parametrize(
    ("steps", "band"),
    [
        (4999, "sedentary"),
        (5000, "low_active"),
        (7499, "low_active"),
        (7500, "somewhat_active"),
        (9999, "somewhat_active"),
        (10000, "active"),
        (12499, "active"),
        (12500, "highly_active"),
    ],
)
def test_steps_index(steps: int, band: str) -> None:
    r = norms.percentile_band("steps_per_day", 30, "male", steps)
    assert r is not None and r.band == band


@pytest.mark.parametrize(
    ("minutes", "band"),
    [
        (149, "below_guideline"),
        (150, "within_guideline"),
        (300, "within_guideline"),
        (301, "above_guideline"),
    ],
)
def test_mvpa(minutes: int, band: str) -> None:
    r = norms.percentile_band("mvpa_moderate_equiv_min_per_week", 30, "female", minutes)
    assert r is not None and r.band == band


def test_none_with_reason() -> None:
    cases = [
        (("vo2max_ml_kg_min", 15, "male", 40), "outside published range"),
        (("vo2max_ml_kg_min", 85, "male", 40), "outside published range"),
        (("rmssd_short_term_ms", 25, "male", 40), "outside published range"),
        (("sleep_efficiency", 30, "male", 90), "no norm table"),
        (("steps_per_day", 30, "other", 8000), "sex must be"),
    ]
    for args, reason in cases:
        res, why = norms.lookup(*args)
        assert res is None and why is not None and reason in why
        assert norms.percentile_band(*args) is None


def test_every_table_has_known_source_and_doi() -> None:
    data = json.loads(Path(loader.__file__).with_name("tables.json").read_text(encoding="utf-8"))
    srcs = norms.sources()
    assert set(srcs) == set(data["sources"])
    for t in data["tables"]:
        assert t["source"] in srcs
    for s in srcs.values():
        assert s.doi and s.licence and s.caveats
    assert set(norms.list_metrics()) >= {"vo2max_ml_kg_min", "steps_per_day"}
