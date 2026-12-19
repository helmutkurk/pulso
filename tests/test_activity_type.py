"""Activity-type inference on synthetic windows only (no dataset needed)."""

from __future__ import annotations

import numpy as np
import pytest

from pulso.analytics.activity_type import (
    CLASSES,
    FEATURE_ORDER,
    classify_window,
    model_from_dict,
    predict_proba,
    window_features,
)

N = 60


def _window(kind: str, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    base = np.array([0.1, 0.2, 0.97])
    if kind == "rest":
        g = base + rng.normal(0, 0.005, (N, 3))
        hr = 62 + rng.normal(0, 1, N)
    else:
        g = base + rng.normal(0, 0.35, (N, 3))
        hr = 120 + rng.normal(0, 3, N)
    return g, hr


def _model() -> object:
    d = len(FEATURE_ORDER)
    coef = np.zeros((len(CLASSES), d))
    coef[CLASSES.index("rest"), FEATURE_ORDER.index("ang_mean")] = -2.0
    coef[CLASSES.index("walking"), FEATURE_ORDER.index("ang_mean")] = 2.0
    return model_from_dict(
        {
            "classes": list(CLASSES),
            "feature_names": list(FEATURE_ORDER),
            "mean": [5.0] + [0.0] * (d - 1),
            "scale": [5.0] + [1.0] * (d - 1),
            "coef": coef.tolist(),
            "intercept": [0.0] * len(CLASSES),
        }
    )


def test_features_shape_and_rest_vs_motion() -> None:
    rng = np.random.default_rng(0)
    fr = window_features(*_window("rest", rng))
    fm = window_features(*_window("move", rng))
    assert fr is not None and fm is not None
    assert fr.shape == (len(FEATURE_ORDER),)
    i = FEATURE_ORDER.index("ang_mean")
    assert fm[i] > 10 * fr[i]
    assert fm[FEATURE_ORDER.index("hr_mean")] > fr[FEATURE_ORDER.index("hr_mean")]


def test_classify_synthetic() -> None:
    rng = np.random.default_rng(1)
    m = _model()
    pr = classify_window(*_window("rest", rng), model=m)  # type: ignore[arg-type]
    pm = classify_window(*_window("move", rng), model=m)  # type: ignore[arg-type]
    assert pr is not None and pm is not None
    assert max(pr, key=pr.__getitem__) == "rest"
    assert max(pm, key=pm.__getitem__) == "walking"
    assert sum(pr.values()) == pytest.approx(1.0)


def test_rejects_bad_windows() -> None:
    rng = np.random.default_rng(2)
    g, hr = _window("rest", rng)
    assert window_features(g[:5], hr[:5]) is None
    hr_bad = hr.copy()
    hr_bad[:30] = np.nan
    assert window_features(g, hr_bad) is None
    g_nan = g.copy()
    g_nan[3, 0] = np.nan
    assert window_features(g_nan, hr) is None


def test_missing_hr_is_interpolated() -> None:
    rng = np.random.default_rng(3)
    g, hr = _window("rest", rng)
    hr[10:15] = np.nan
    f = window_features(g, hr)
    assert f is not None and np.all(np.isfinite(f))


def test_predict_proba_batch_and_bad_model() -> None:
    m = _model()
    x = np.zeros((3, len(FEATURE_ORDER)))
    p = predict_proba(m, x)  # type: ignore[arg-type]
    assert p.shape == (3, len(CLASSES))
    with pytest.raises(ValueError):
        model_from_dict({"classes": ["a"], "feature_names": ["x"], "coef": [[0]]})


def test_shipped_model_loads_and_is_consistent() -> None:
    from pulso.analytics.activity_type import load_model

    m = load_model()
    assert m.classes == CLASSES
    assert m.feature_names == FEATURE_ORDER
    assert m.meta["experimental"] is True
    p = predict_proba(m, np.zeros(len(FEATURE_ORDER)) + m.mean)
    assert p.sum() == pytest.approx(1.0)
