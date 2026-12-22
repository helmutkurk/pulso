"""Synthetic implementation checks from science.md §6.6.7, not clinical validation."""

from __future__ import annotations

import itertools
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from pulso.analytics.sleep import SleepWindow
from pulso.analytics.sleep_stage_features import (
    FEATURE_ORDER,
    StageFeatures,
    canonical_rows,
    extract_features,
    hr_adapter,
    motion_bins,
    orientation_change,
)
from pulso.analytics.sleep_stages import (
    METHOD,
    MODEL_PATH,
    artifact_hash,
    decode_run,
    displayed_labels,
    estimate_sleep_stages,
    load_model,
    predict,
    stage_accounting,
)
from tools.sleep_stages.features import Subject, map_labels
from tools.sleep_stages.train import fit
from tools.sleep_stages.validate import ba_values, bland_altman, collapse, scalar_metrics


def test_canonicalization_and_unscored_codes() -> None:
    np.testing.assert_array_equal(
        map_labels(np.array([0, 1, 2, 3, 5, 4, -1.0])), [0, 1, 1, 2, 3, -1, -1]
    )
    a = np.array([[2, 60], [0, 60], [2, 60], [1, 60], [1, 61.0]])
    clean = canonical_rows(a)
    np.testing.assert_equal(clean, canonical_rows(a[::-1]))
    np.testing.assert_equal(clean, [[0, 60], [1, np.nan], [2, 60]])
    features = extract_features(np.full(61, 60.0), np.zeros(61), np.ones(61, dtype=bool))
    assert len(features.values) == 2
    assert features.trailing_seconds == 1
    assert len(FEATURE_ORDER) == 32


def test_hr_bounded_interpolation_and_invalid_observation() -> None:
    # Adapter includes median smoothing: symmetric linear ramp retains its center.
    h, _ = hr_adapter(np.array([[0, 60], [10, 70.0]]), 0, 11)
    assert h[5] == 65
    h, _ = hr_adapter(np.array([[0, 60], [16, 70.0]]), 0, 17)
    assert np.isnan(h[1:16]).all()
    h, _ = hr_adapter(np.array([[0, 60], [5, 300], [10, 60.0]]), 0, 11)
    assert np.isnan(h).all()  # Invalid observation blocks both interpolation intervals.
    constant, _ = hr_adapter(np.column_stack((np.arange(100), np.full(100, 60.0))), 0, 100)
    np.testing.assert_array_equal(constant, 60.0)


def test_hr_spike_is_simultaneous_and_sustained_steps_survive() -> None:
    h = np.full(100, 60.0)
    h[50] = 150
    adapted, _ = hr_adapter(np.column_stack((np.arange(100), h)), 0, 100)
    assert np.isnan(adapted[50])
    h[40:60] = 100
    adapted, _ = hr_adapter(np.column_stack((np.arange(100), h)), 0, 100)
    assert adapted[50] == 100


def test_raw_and_per_second_vectors_rotation_and_missing_support() -> None:
    n = 120
    times = np.arange(n * 50) / 50
    raw = np.column_stack((times, np.zeros((len(times), 2)), np.ones(len(times))))
    vectors, rate = motion_bins(raw, 0, n, raw=True)
    one, _ = motion_bins(
        np.column_stack((np.arange(n), np.tile([0.0, 0, 1], (n, 1)))), 0, n, raw=False
    )
    assert rate == 50
    np.testing.assert_equal(vectors, one)
    np.testing.assert_equal(orientation_change(vectors), np.r_[np.nan, np.zeros(n - 1)])
    xyz = np.column_stack((np.cos(np.arange(n) / 10), np.sin(np.arange(n) / 10), np.zeros(n)))
    rot = np.array([[0, -1.0, 0], [1, 0, 0], [0, 0, 1]])
    np.testing.assert_allclose(orientation_change(xyz), orientation_change(xyz @ rot.T), atol=1e-6)
    vectors[50] = np.nan
    assert np.isnan(orientation_change(vectors)[48:54]).all()
    with pytest.raises(ValueError, match="sampling_rate"):
        motion_bins(raw[::10], 0, n, raw=True)


def test_features_constant_trend_fraction_and_exact_coverage() -> None:
    n = 10800
    observed = np.ones(n, dtype=bool)
    constant = extract_features(np.full(n, 60.0), np.zeros(n), observed)
    assert not constant.reasons
    assert constant.eligible.all()
    np.testing.assert_array_equal(constant.values[:, :4], 0.0)
    h = np.arange(n) / 60 + 60
    a = np.tile([0.0, 10.0], n // 2)
    f = extract_features(h, a, observed)
    scale = max(1.4826 * np.median(np.abs(h - np.median(h))), 1.0)
    assert f.values[100, 3] == pytest.approx(1 / scale)
    assert f.values[100, 6] == 0.5
    assert f.values[0, 3] == pytest.approx(1 / scale)
    assert f.values[-1, 24] == pytest.approx(1 / scale)
    hr = np.full(n, 60.0)
    hr[::10] = np.nan
    exact = extract_features(hr, np.zeros(n), observed)
    assert exact.eligible[20]
    hr[601] = np.nan
    insufficient = extract_features(hr, np.zeros(n), observed)
    assert not insufficient.eligible[20]


def test_uniform_hmm_ties_and_abstention() -> None:
    labels, q = decode_run(np.full((3, 4), 0.25), np.full((4, 4), 0.25), np.full(4, 0.25))
    np.testing.assert_array_equal(labels, 0)
    np.testing.assert_allclose(q, 0.25, atol=1e-15)
    np.testing.assert_array_equal(displayed_labels(labels, q), -1)


def test_hmm_matches_independent_enumeration() -> None:
    emissions = np.array([[0.6, 0.2, 0.1, 0.1], [0.1, 0.7, 0.1, 0.1], [0.2, 0.5, 0.2, 0.1]])
    transition = np.array(
        [[0.7, 0.1, 0.1, 0.1], [0.1, 0.6, 0.2, 0.1], [0.2, 0.2, 0.4, 0.2], [0.1, 0.3, 0.1, 0.5]]
    )
    initial = np.array([0.4, 0.3, 0.2, 0.1])
    paths = list(itertools.product(range(4), repeat=3))
    weights = np.array(
        [
            initial[p[0]]
            * emissions[0, p[0]]
            * transition[p[0], p[1]]
            * emissions[1, p[1]]
            * transition[p[1], p[2]]
            * emissions[2, p[2]]
            for p in paths
        ]
    )
    expected = np.zeros((3, 4))
    for path, weight in zip(paths, weights, strict=True):
        for t, stage in enumerate(path):
            expected[t, stage] += weight / weights.sum()
    labels, q = decode_run(emissions, transition, initial)
    np.testing.assert_array_equal(labels, paths[int(np.argmax(weights))])
    np.testing.assert_allclose(q, expected, atol=1e-14)


def synthetic_subject(key: str, shift: float = 0.0) -> Subject:
    rng = np.random.Generator(np.random.PCG64(42))
    labels = np.tile(np.arange(4, dtype=np.int64), 6)
    values = rng.normal(size=(24, 32)) + shift
    values[:, 0] += labels
    features = StageFeatures(
        values,
        np.ones(24, dtype=bool),
        np.full(720, 60.0),
        np.zeros(720),
        np.ones(720, dtype=bool),
        (),
        0,
    )
    return Subject(
        key, features, labels, 50, {}, np.array([[0.0, 60.0]]), np.tile([0.0, 0, 1], (720, 1)), 0.0
    )


def test_training_determinism_no_fold_leakage_and_no_cross_gap_transitions() -> None:
    train = [synthetic_subject("a"), synthetic_subject("b", 0.1)]
    test = synthetic_subject("test", 0.3)
    first, _ = fit(train)
    second, _ = fit(train)
    for key in ("weights", "intercept", "mean", "scale", "initial", "transition"):
        np.testing.assert_array_equal(getattr(first, key), getattr(second, key))
    prediction = predict(first, test.features)
    changed_test = replace(test, labels=3 - test.labels)
    repeated = predict(first, changed_test.features)
    for one, two in zip(prediction, repeated, strict=True):
        np.testing.assert_equal(one, two)
    masked = train[0].features.eligible.copy()
    masked[1::2] = False
    gapped = replace(train[0], features=replace(train[0].features, eligible=masked))
    # Keep all classes in one-epoch fragments; no adjacent transition contributes.
    labels = np.arange(24, dtype=np.int64) % 8 // 2
    model, _ = fit([replace(gapped, labels=labels)])
    np.testing.assert_allclose(model.transition, 0.25)


def test_metrics_and_bland_altman_recipes() -> None:
    perfect = scalar_metrics(np.eye(4, dtype=int) * 10)
    assert perfect["accuracy"] == 1
    assert perfect["kappa_4class"] == 1
    for name in ("wake", "light", "deep", "rem"):
        for metric in ("sensitivity", "specificity", "ppv"):
            assert perfect[f"{name}.{metric}"] == 1
    all_cells = scalar_metrics(np.full((4, 4), 10))
    assert all_cells["accuracy"] == 0.25
    assert all_cells["kappa_4class"] == 0
    missing = np.eye(4) * 10
    missing[3] = 0
    assert np.isnan(scalar_metrics(missing)["rem.sensitivity"])
    np.testing.assert_array_equal(collapse(np.eye(4) * 10), np.diag([10, 20, 10]))
    values = ba_values(np.array([[100.0, 90], [100, 100], [100, 110]]))
    assert values["bias"] == 0
    assert values["sd"] == 10
    assert values["loa_low"] == -19.6
    assert ba_values(np.array([[100.0, 105]]))["loa_low"] is None
    assert ba_values(np.array([[100.0, 105], [120, 125], [140, 145]]))["loa_high"] == 5
    assert bland_altman([[100.0, 90], [100, 100], [100, 110]]) == bland_altman(
        [[100.0, 90], [100, 100], [100, 110]]
    )


def test_accounting_abstention_latency_and_cycles() -> None:
    labels = np.array([0, 1, 2, 3, -1], dtype=np.int64)
    assert stage_accounting(labels) is None
    summary = stage_accounting(labels, 1, enforce_gate=False)
    assert summary is not None
    assert set(summary["minutes"].values()) == {0.5}
    assert set(summary["percent_of_interval"].values()) == {20.0}
    assert summary["estimated_tst_min"] == 1.5
    assert summary["deep_latency_min"] == 0.5
    assert summary["rem_latency_min"] == 1
    assert summary["descriptive_cycle_count"] is None
    complete = np.array([1] * 20 + [3] * 4, dtype=np.int64)
    assert stage_accounting(complete)["descriptive_cycle_count"] == 1
    assert stage_accounting(np.array([2] * 30, dtype=np.int64))["deep_latency_min"] == 0
    assert (
        stage_accounting(np.array([-1, 1, 2] + [1] * 100, dtype=np.int64))["deep_latency_min"]
        is None
    )


def test_production_artifact_schema_hash_and_evidence(tmp_path: Path) -> None:
    assert MODEL_PATH.stat().st_size < 200_000
    loaded = load_model()
    assert loaded is not None
    model, validation = loaded
    assert model.weights.shape == (4, 32)
    assert validation["status"] == "evaluated"
    assert validation["protocol"] == "leave_one_subject_out"
    artifact = json.loads(MODEL_PATH.read_text())
    assert artifact["method"] == METHOD
    assert artifact["model_sha256"] == artifact_hash(artifact)
    path = tmp_path / "model.json"
    artifact["weights"][0][0] += 0.1
    path.write_text(json.dumps(artifact))
    assert load_model(path) is None
    artifact = json.loads(MODEL_PATH.read_text())
    artifact["validation"]["status"] = "synthetic"
    artifact["model_sha256"] = artifact_hash(artifact)
    artifact["validation"]["model_sha256"] = artifact["model_sha256"]
    path.write_text(json.dumps(artifact))
    assert load_model(path) is None


def test_runtime_determinism_gates_and_no_rr_inputs(tmp_path: Path) -> None:
    n = 10801
    hr, xyz = np.full(n, 60.0), np.tile([0.0, 0, 1], (n, 1))
    worn = np.ones(n, dtype=bool)
    window = SleepWindow((100, 100 + n), n / 60, "2024-01-01", (), 0.1, "low", ())

    def infer(**kwargs: object) -> dict:
        return estimate_sleep_stages(hr, xyz, worn, 100, window, **kwargs)

    first = infer(completed=True, gravity_verified=True)
    assert first == infer(completed=True, gravity_verified=True)
    assert first["stages_supported"]
    assert len(first["epochs"]["states"]) == 360
    for scalar, dist, state in zip(
        first["epochs"]["probability"],
        first["epochs"]["probabilities"],
        first["epochs"]["states"],
        strict=True,
    ):
        if dist is not None:
            assert sum(dist.values()) == pytest.approx(1.0)
        if state != "unknown":
            assert scalar == dist[state]
        else:
            assert scalar is None
    assert not infer(completed=False, gravity_verified=True)["stages_supported"]
    assert not infer(completed=True, gravity_verified=False)["stages_supported"]
    assert (
        "no_validated_staging_model"
        in infer(completed=True, gravity_verified=True, model_path=tmp_path / "missing")["flags"]
    )
    worn[:2000] = False
    assert not infer(completed=True, gravity_verified=True)["stages_supported"]
    # No RR or offset-41 input exists in this model's API; changing them cannot affect it.
    assert "rr" not in __import__("inspect").signature(estimate_sleep_stages).parameters


def test_cached_hypnogram_rejects_stale_model(tmp_path: Path) -> None:
    from datetime import date

    from pulso import pipeline
    from pulso.api.queries import Context, sleep_night
    from pulso.store import connect
    from tests.synth_db import add_seconds, at, set_profile

    conn = connect(tmp_path / "cached.db")
    set_profile(conn)
    start = at("2024-03-05", "09:00")
    add_seconds(conn, start, start + 120, moving=False)
    pipeline.recompute(conn, now=start + 86400)
    payload = json.loads(
        conn.execute(
            "SELECT metrics FROM daily_metrics WHERE date = '2024-03-05' AND family = 'night'"
        ).fetchone()[0]
    )
    payload.update(
        stages_supported=True,
        validation={"model_sha256": "stale"},
        epochs={"states": ["deep"], "step_s": 30},
    )
    conn.execute(
        "UPDATE daily_metrics SET metrics = ? WHERE date = '2024-03-05' AND family = 'night'",
        (json.dumps(payload),),
    )
    result = sleep_night(Context(conn, pipeline.Capabilities(), start + 86400), date(2024, 3, 5))
    assert not result["stages_supported"]
    assert result["epochs"] is None or result["epochs"]["step_s"] == 60
    assert (result["validation"] or {}).get("model_sha256") != "stale"
    conn.close()


def test_cached_fallback_is_rechecked_after_capability_change(tmp_path: Path) -> None:
    from datetime import date

    from pulso import pipeline
    from pulso.api.queries import Context, sleep_night
    from pulso.store import connect
    from tests.synth_db import add_seconds, at, set_profile

    conn = connect(tmp_path / "capability.db")
    set_profile(conn)
    start = at("2024-03-05", "09:00")
    add_seconds(conn, start, start + 120, moving=False)
    unverified = pipeline.Capabilities(gravity_verified=False)
    pipeline.recompute(conn, now=start + 86400, capabilities=unverified)
    day = date(2024, 3, 5)
    before = sleep_night(Context(conn, unverified, start + 86400), day)
    assert "gravity_semantics_unknown" in before["flags"]
    assert any("not verified to be gravity" in text for text in before["limitations"])
    # The default (verified) capability must re-evaluate the night. This short synthetic
    # input still cannot stage, but the old capability-failure reason must disappear.
    after = sleep_night(Context(conn, pipeline.Capabilities(), start + 86400), day)
    assert not after["stages_supported"]
    assert "gravity_semantics_unknown" not in after["flags"]
    assert "completed_main_sleep_window_required" in after["flags"]
    assert "No sleep stages are computed (no validated staging model)." not in after["limitations"]
    assert any(
        text.startswith("No sleep stages are estimated for this night: there is no completed")
        for text in after["limitations"]
    )
    conn.close()


def test_api_bland_altman_reports_why_limits_are_missing() -> None:
    """§6.6.5: one complete held-out night gives a bias but no LoA and no bootstrap CI."""
    from pulso.analytics.sleep_stages import LOA_UNAVAILABLE, public_validation

    loaded = load_model()
    assert loaded is not None
    raw = loaded[1]["bland_altman"]
    public = public_validation(loaded[1])["bland_altman"]
    for endpoint, row in public.items():
        assert row["bias"] == raw[endpoint]["bias"]
        assert row["n_nights"] == raw[endpoint]["n_nights"]
        if row["n_nights"] < 2:
            assert row["loa_low"] is None and row["loa_high"] is None
            assert all(v is None for v in row["ci95"].values())
            assert row["loa_unavailable_reason"] == LOA_UNAVAILABLE
        else:
            assert row["loa_unavailable_reason"] is None
    two = {**loaded[1], "bland_altman": {"tst": {**raw["tst"], "n_nights": 2}}}
    assert public_validation(two)["bland_altman"]["tst"]["loa_unavailable_reason"] is None


def test_window_stored_before_interval_end_gets_stages_afterwards(tmp_path: Path) -> None:
    from datetime import date

    from pulso import pipeline
    from pulso.api.queries import Context, sleep_night
    from pulso.store import connect
    from tests.synth_db import add_seconds, at, set_profile

    conn = connect(tmp_path / "pending.db")
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "21:00"), at("2024-03-04", "22:30"))
    add_seconds(conn, at("2024-03-04", "22:30"), at("2024-03-05", "06:30"), hr=52, moving=False)
    add_seconds(conn, at("2024-03-05", "06:30"), at("2024-03-05", "07:30"))
    pipeline.recompute(conn, now=at("2024-03-05", "08:00"))
    day = date(2024, 3, 5)
    early = sleep_night(Context(conn, pipeline.Capabilities(), at("2024-03-05", "09:00")), day)
    assert early["window"] is not None and not early["stages_supported"]
    late = sleep_night(Context(conn, pipeline.Capabilities(), at("2024-03-05", "13:00")), day)
    assert late["stages_supported"] and "partial_day_interval" in late["flags"]
    conn.close()


def test_external_validation_discloses_frozen_dreamt_aggregates() -> None:
    from pulso.analytics.sleep_stages import load_model, public_validation

    loaded = load_model()
    assert loaded is not None
    original = loaded[1]
    public = public_validation(original)
    assert public["kappa_4class"] == original["kappa_4class"]
    external = public["external_validation"]
    assert external["dataset"] == "DREAMT"
    assert external["n_subjects"] == 97
    assert external["n_epochs"] == 77687
    assert external["kappa_4class"] == 0.18
    assert external["kappa_4class_ci95"] == {"low": 0.1582, "high": 0.2015}
    assert external["predicted_deep_pct_approx"] == 35.0
    assert external["psg_deep_pct_approx"] == 3.5
    assert "not WHOOP validation" in external["limitation"]
    assert "external_validation" not in original
    assert (
        public_validation({**original, "model_version": "another-model"})["external_validation"]
        is None
    )
