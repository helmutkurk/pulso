"""Experimental activity-type suggestion from 1 Hz gravity + 1 Hz HR windows.

Pure numpy, no I/O besides loading the JSON model. The API uses ``suggest_sport`` for
automatic sessions only (never over a user's label). Validation and limits:
docs/activity-type-validation.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

WINDOW_S = 60
CLASSES = ("rest", "walking", "cycling", "stairs", "sport_other")
FEATURE_ORDER = (
    "ang_mean",
    "ang_p90",
    "enmo",
    "absdev",
    "mag_std",
    "step_mean",
    "tot_std",
    "frac_active",
    "hr_mean",
    "hr_std",
    "hr_slope",
    "hr_range",
)
MOTION_FEATURES = FEATURE_ORDER[:8]
HR_FEATURES = FEATURE_ORDER[8:]
MODEL_PATH = Path(__file__).with_name("models") / "activity_type_v1.json"
MIN_HR_VALID = 0.8
ACTIVE_STEP_G = 0.1
MIN_PROBABILITY = 0.6
MIN_PROBABILITY_OTHER = 0.8  # sport_other is one DaLiA activity (table soccer): demand more
MIN_WINDOWS = 5
LABELS = {
    "walking": "walking",
    "cycling": "cycling",
    "stairs": "climbing stairs",
    "sport_other": "other sport",
}


@dataclass(frozen=True)
class ActivityModel:
    classes: tuple[str, ...]
    feature_names: tuple[str, ...]
    mean: FloatArray
    scale: FloatArray
    coef: FloatArray  # (n_classes, n_features)
    intercept: FloatArray  # (n_classes,)
    meta: dict[str, Any]


def window_features(gravity: FloatArray, hr: FloatArray) -> FloatArray | None:
    """Features of one window: gravity (n, 3) in g at 1 Hz, hr (n,) bpm (NaN = missing).

    Returns None when the window is too short or has too little valid HR.
    """
    g = np.asarray(gravity, dtype=np.float64)
    h = np.asarray(hr, dtype=np.float64)
    if g.ndim != 2 or g.shape[1] != 3 or g.shape[0] < 10 or h.shape[0] != g.shape[0]:
        return None
    if not np.all(np.isfinite(g)):
        return None
    ok = np.isfinite(h) & (h > 25) & (h < 230)
    if ok.mean() < MIN_HR_VALID:
        return None
    t = np.arange(h.shape[0], dtype=np.float64)
    h = np.interp(t, t[ok], h[ok])

    mag = np.linalg.norm(g, axis=1)
    unit = g / np.maximum(mag, 1e-9)[:, None]
    cosang = np.clip(np.einsum("ij,ij->i", unit[1:], unit[:-1]), -1.0, 1.0)
    ang = np.degrees(np.arccos(cosang))
    step = np.linalg.norm(np.diff(g, axis=0), axis=1)
    slope = float(np.polyfit(t, h, 1)[0] * 60.0)
    feats = np.array(
        [
            ang.mean(),
            np.percentile(ang, 90),
            np.maximum(mag - 1.0, 0.0).mean(),
            np.abs(mag - 1.0).mean(),
            mag.std(),
            step.mean(),
            float(np.sqrt(g.var(axis=0).sum())),
            (step > ACTIVE_STEP_G).mean(),
            h.mean(),
            h.std(),
            slope,
            h.max() - h.min(),
        ],
        dtype=np.float64,
    )
    return feats


def softmax(z: FloatArray) -> FloatArray:
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    out: FloatArray = e / e.sum(axis=-1, keepdims=True)
    return out


def predict_proba(model: ActivityModel, x: FloatArray) -> FloatArray:
    """x: (n, n_features) or (n_features,) in FEATURE_ORDER; returns class probabilities."""
    xs = (np.atleast_2d(x) - model.mean) / model.scale
    p = softmax(xs @ model.coef.T + model.intercept)
    return p if np.ndim(x) > 1 else p[0]


def load_model(path: Path | None = None) -> ActivityModel:
    raw = json.loads((path or MODEL_PATH).read_text(encoding="utf-8"))
    return model_from_dict(raw)


def model_from_dict(raw: dict[str, Any]) -> ActivityModel:
    classes = tuple(raw["classes"])
    names = tuple(raw["feature_names"])
    if names != FEATURE_ORDER:
        raise ValueError("feature_names do not match FEATURE_ORDER")
    coef = np.asarray(raw["coef"], dtype=np.float64)
    if coef.shape != (len(classes), len(names)):
        raise ValueError("coef shape mismatch")
    return ActivityModel(
        classes=classes,
        feature_names=names,
        mean=np.asarray(raw["mean"], dtype=np.float64),
        scale=np.asarray(raw["scale"], dtype=np.float64),
        coef=coef,
        intercept=np.asarray(raw["intercept"], dtype=np.float64),
        meta=dict(raw.get("meta", {})),
    )


def classify_window(
    gravity: FloatArray, hr: FloatArray, model: ActivityModel | None = None
) -> dict[str, float] | None:
    """Class probabilities for one 60 s window, or None if the window is unusable."""
    feats = window_features(gravity, hr)
    if feats is None:
        return None
    m = model or load_model()
    p = predict_proba(m, feats)
    return {c: float(v) for c, v in zip(m.classes, p, strict=True)}


@dataclass(frozen=True)
class SportSuggestion:
    label: str  # a class of CLASSES except "rest"
    probability: float  # mean over the session's usable windows
    windows: int
    model_version: str


def suggest_sport(
    gravity: FloatArray, hr: FloatArray, model: ActivityModel | None = None
) -> SportSuggestion | None:
    """Experimental sport suggestion for one session: 1 Hz gravity (n, 3) and HR (n,).

    Probabilities of the session's non-overlapping 60 s windows are averaged. ``None`` when
    fewer than ``MIN_WINDOWS`` windows are usable, the most likely class is rest, or its
    probability is below ``MIN_PROBABILITY`` (``MIN_PROBABILITY_OTHER`` for sport_other).
    """
    m = model or load_model()
    probabilities = []
    for start in range(0, min(len(gravity), len(hr)) - WINDOW_S + 1, WINDOW_S):
        feats = window_features(gravity[start : start + WINDOW_S], hr[start : start + WINDOW_S])
        if feats is not None:
            probabilities.append(predict_proba(m, feats))
    if len(probabilities) < MIN_WINDOWS:
        return None
    mean = np.mean(probabilities, axis=0)
    best = int(np.argmax(mean))
    label = m.classes[best]
    needed = MIN_PROBABILITY_OTHER if label == "sport_other" else MIN_PROBABILITY
    if label == "rest" or mean[best] < needed:
        return None
    return SportSuggestion(label, float(mean[best]), len(probabilities), str(m.meta["method"]))
