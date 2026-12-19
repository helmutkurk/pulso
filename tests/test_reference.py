"""Population bands on day summaries and trends, and the experimental session sport suggestion."""

from pathlib import Path

import numpy as np
import pytest

from pulso import pipeline
from pulso.analytics import activity_type
from pulso.analytics.activity_type import CLASSES, FEATURE_ORDER, model_from_dict, suggest_sport
from pulso.analytics.catalog import CATALOGUE, POPULATION_NORMS
from pulso.analytics.reference import reference_for, weekly_mvpa_equivalent
from pulso.store import connect
from tests import synth_db
from tests.test_api import SCHEMAS, check, make_client

DAY = "2024-03-05"


def test_bands_use_age_sex_and_cite_the_source() -> None:
    low = reference_for("resting_hr_sleep", 45.0, 33, "male")
    mid = reference_for("resting_hr_sleep", 62.0, 33, "male")
    assert low and mid and low["band"] == "below" and mid["band"] == "typical"
    assert mid["source_id"] == "quer2020_rhr" and "WHOOP" in mid["caveat"]
    resp = reference_for("respiratory_rate_sleep", 15.4, 33, None)  # pooled table: sex not needed
    assert resp and resp["band"] == "typical" and resp["source_id"] == "natarajan2021_rr"
    fit = reference_for("vo2max_hr_ratio", 60.0, 33, "male")
    assert fit and fit["band"] == "above" and fit["source_id"] == "kaminsky2015_friend"


def test_no_band_without_applicable_norm_and_with_reason() -> None:
    assert reference_for("rmssd", 60.0, 33, "male") is None  # nocturnal RMSSD: Nunan not applicable
    assert reference_for("sleep_need", 480.0, 33, "male") is None
    for age, sex, text in (
        (None, "male", "birth date"),
        (33, None, "sex"),
        (75, "male", "outside published range"),
    ):
        entry = reference_for(
            "respiratory_rate_sleep" if age == 75 else "resting_hr_sleep", 60.0, age, sex
        )
        assert entry and entry["band"] is None and text in entry["reason"]
    assert set(POPULATION_NORMS) <= set(CATALOGUE)
    assert CATALOGUE["resting_hr_sleep"]["population_norm"] == "resting_heart_rate_bpm"
    assert CATALOGUE["rmssd"]["population_norm"] is None


def test_weekly_mvpa_counts_vigorous_twice_and_needs_seven_days() -> None:
    day = {
        "moderate_activity_minutes": {"value": 20.0},
        "vigorous_activity_minutes": {"value": 5.0},
    }
    assert weekly_mvpa_equivalent([day] * 7) == 210.0
    assert weekly_mvpa_equivalent([day] * 6) is None
    gap = {
        "moderate_activity_minutes": {"value": None},
        "vigorous_activity_minutes": {"value": 1.0},
    }
    assert weekly_mvpa_equivalent([day] * 6 + [gap]) is None
    entry = reference_for("mvpa_minutes", 210.0, 33, "male", "7-day total 210 min")
    assert entry and entry["band"] == "within_guideline" and entry["basis"] == "7-day total 210 min"
    assert "twice" in entry["caveat"]


def test_day_summary_and_trend_carry_references(tmp_path: Path) -> None:
    path = tmp_path / "ref.db"
    synth_db.build(path)
    conn = connect(path)
    pipeline.recompute(conn)
    conn.close()
    client = make_client(path)
    body = client.get(f"/api/days/{DAY}").json()
    check(body, SCHEMAS["DaySummary"])
    metrics = body["metrics"]
    resting = metrics["resting_hr_sleep"]
    assert resting["value"] is not None
    assert resting["reference"]["band"] == "typical" and "age 33" in resting["reference"]["basis"]
    assert metrics["rmssd"]["reference"] is None
    mvpa = metrics["mvpa_minutes"]["reference"]  # only two days exist: no weekly total
    assert mvpa["band"] is None and "seven complete days" in mvpa["reason"]
    trend = client.get("/api/trends/resting_hr_sleep?days=7&to=" + DAY).json()
    check(trend, SCHEMAS["Trend"])
    assert trend["reference"]["band"] == "typical"
    conn = connect(path)
    conn.execute("UPDATE profile SET birth_date = NULL WHERE id = 1")
    conn.commit()
    conn.close()
    unset = client.get(f"/api/days/{DAY}").json()["metrics"]["resting_hr_sleep"]["reference"]
    assert unset["band"] is None and "birth date" in unset["reason"]


def _model() -> activity_type.ActivityModel:
    d = len(FEATURE_ORDER)
    coef = np.zeros((len(CLASSES), d))
    coef[CLASSES.index("rest"), FEATURE_ORDER.index("ang_mean")] = -6.0
    coef[CLASSES.index("walking"), FEATURE_ORDER.index("ang_mean")] = 6.0
    return model_from_dict(
        {
            "classes": list(CLASSES),
            "feature_names": list(FEATURE_ORDER),
            "mean": [5.0] + [0.0] * (d - 1),
            "scale": [5.0] + [1.0] * (d - 1),
            "coef": coef.tolist(),
            "intercept": [0.0] * len(CLASSES),
            "meta": {"method": "activity_type_test"},
        }
    )


def _session(seconds: int, moving: bool) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(4)
    g = np.array([0.1, 0.2, 0.97]) + rng.normal(0, 0.35 if moving else 0.005, (seconds, 3))
    return g, 120 + rng.normal(0, 3, seconds)


def test_suggestion_gates() -> None:
    model = _model()
    found = suggest_sport(*_session(600, True), model=model)
    assert found and found.label == "walking" and found.probability >= 0.6 and found.windows == 10
    assert found.model_version == "activity_type_test"
    assert suggest_sport(*_session(600, False), model=model) is None  # rest is never a sport
    assert suggest_sport(*_session(240, True), model=model) is None  # fewer than five windows
    weak = model_from_dict(
        {**_raw(model), "coef": np.zeros((len(CLASSES), len(FEATURE_ORDER))).tolist()}
    )
    assert suggest_sport(*_session(600, True), model=weak) is None  # uniform probabilities
    gravity, hr = _session(600, True)
    hr[:] = np.nan
    assert suggest_sport(gravity, hr, model=model) is None  # no usable window


def _raw(model: activity_type.ActivityModel) -> dict[str, object]:
    return {
        "classes": list(model.classes),
        "feature_names": list(model.feature_names),
        "mean": model.mean.tolist(),
        "scale": model.scale.tolist(),
        "coef": model.coef.tolist(),
        "intercept": model.intercept.tolist(),
        "meta": model.meta,
    }


def test_automatic_session_gets_a_suggestion_and_user_sport_never_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(activity_type, "load_model", _model)
    path = tmp_path / "suggest.db"
    synth_db.build(path)
    conn = connect(path)
    pipeline.recompute(conn)
    conn.close()
    client = make_client(path)
    url = f"/api/days/{DAY}/sessions"
    first = client.get(url).json()
    check(first, SCHEMAS["ActivitySessions"])
    (session,) = first["items"]
    suggestion = session["suggested_sport"]
    assert suggestion and suggestion["evidence"] == "experimental"
    assert suggestion["label"] == "walking" and suggestion["probability"] >= 0.6
    body = {"start_ts": session["start_ts"], "end_ts": session["end_ts"], "confirmed": True}
    confirmed = client.put(f"{url}/{session['id']}", json={**body, "sport": "walking"}).json()
    assert confirmed["items"][0]["sport"] == "walking"
    assert confirmed["items"][0]["suggested_sport"] is None
    manual = client.post(
        url,
        json={
            **body,
            "start_ts": body["start_ts"] + 7200,
            "end_ts": body["end_ts"] + 7200,
            "sport": None,
        },
    )
    assert manual.status_code == 201
    assert all(
        i["suggested_sport"] is None for i in manual.json()["items"] if i["origin"] == "user"
    )
