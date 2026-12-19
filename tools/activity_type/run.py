"""CLI: `uv run python -I tools/activity_type/run.py extract|train`.

-I drops the script dir and PYTHON* env from sys.path, so the sibling module is added
explicitly (our own code only; the data directory is never on sys.path).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from dalia import load_pickle, safe_extract, second_series, windows  # noqa: E402
from scipy.optimize import minimize  # type: ignore[import-untyped]  # noqa: E402

from pulso.analytics.activity_type import (  # noqa: E402
    CLASSES,
    FEATURE_ORDER,
    HR_FEATURES,
    MOTION_FEATURES,
    softmax,
)

ROOT = HERE.parent.parent
DATA = ROOT / ".cache" / "datasets" / "ppg_dalia"
RAW = DATA / "raw"
FEATS = DATA / "features.npz"
MODEL_OUT = ROOT / "src" / "pulso" / "analytics" / "models" / "activity_type_v1.json"


def extract() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    safe_extract(DATA / "data.zip", RAW, (".pkl", ".zip", "readme.pdf"))
    done: set[Path] = set()
    for _ in range(3):  # data.zip -> PPG_FieldStudy.zip -> S*/S*.pkl
        for inner in sorted(RAW.rglob("*.zip")):
            if inner not in done and not inner.name.startswith(("S1_", "S2_")):
                done.add(inner)
                safe_extract(inner, inner.parent / "x", (".pkl", ".zip"))
    print(sorted(p.name for p in RAW.rglob("*.pkl")))


def build() -> None:
    X, y, g = [], [], []
    for p in sorted(RAW.rglob("S*.pkl"), key=lambda q: int(q.stem[1:])):
        grav, hr, act = second_series(load_pickle(p))
        x, ys = windows(grav, hr, act)
        X.append(x)
        y += ys
        g.append(np.full(len(ys), int(p.stem[1:])))
        print(p.stem, len(ys), {c: ys.count(c) for c in CLASSES})
    np.savez(FEATS, X=np.vstack(X), y=np.array(y), g=np.concatenate(g))


def fit(X: np.ndarray, yi: np.ndarray, k: int, l2: float = 1.0) -> tuple:
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    cnt = np.bincount(yi, minlength=k).astype(float)
    w = (len(yi) / (k * np.maximum(cnt, 1)))[yi]
    Y = np.eye(k)[yi]
    d = X.shape[1]

    def loss(theta: np.ndarray) -> tuple[float, np.ndarray]:
        W, b = theta[: k * d].reshape(k, d), theta[k * d :]
        P = softmax(Z @ W.T + b)
        ll = -(w * np.log(P[np.arange(len(yi)), yi] + 1e-12)).sum() / w.sum()
        R = (P - Y) * w[:, None] / w.sum()
        gW = R.T @ Z + l2 * W / len(yi)
        return ll + 0.5 * l2 * (W**2).sum() / len(yi), np.concatenate([gW.ravel(), R.sum(0)])

    r = minimize(loss, np.zeros(k * d + k), jac=True, method="L-BFGS-B", options={"maxiter": 500})
    return mu, sd, r.x[: k * d].reshape(k, d), r.x[k * d :]


def f1s(yt: np.ndarray, yp: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    cm = np.zeros((k, k), int)
    np.add.at(cm, (yt, yp), 1)
    tp = np.diag(cm).astype(float)
    f1 = 2 * tp / np.maximum(cm.sum(0) + cm.sum(1), 1)
    return f1, cm


def loso(X: np.ndarray, yi: np.ndarray, g: np.ndarray, cols: list[int], l2: float) -> dict:
    k = len(CLASSES)
    pred = np.zeros_like(yi)
    per_sub = []
    for s in np.unique(g):
        te = g == s
        mu, sd, W, b = fit(X[~te][:, cols], yi[~te], k, l2)
        pred[te] = ((X[te][:, cols] - mu) / sd @ W.T + b).argmax(1)
        f, _ = f1s(yi[te], pred[te], k)
        present = np.bincount(yi[te], minlength=k) > 0
        per_sub.append(float(f[present].mean()))
    f1, cm = f1s(yi, pred, k)
    return {
        "f1": f1,
        "macro_f1": float(f1.mean()),
        "cm": cm,
        "subject_macro_f1_mean": float(np.mean(per_sub)),
        "subject_macro_f1_sd": float(np.std(per_sub)),
        "acc": float((pred == yi).mean()),
    }


def train() -> None:
    d = np.load(FEATS)
    X, y, g = d["X"], d["y"], d["g"]
    yi = np.array([CLASSES.index(c) for c in y])
    idx = {n: i for i, n in enumerate(FEATURE_ORDER)}
    sets = {
        "motion_only": [idx[n] for n in MOTION_FEATURES],
        "hr_only": [idx[n] for n in HR_FEATURES],
        "full": list(range(len(FEATURE_ORDER))),
    }
    l2 = 1.0
    res = {}
    maj = np.full_like(yi, np.bincount(yi).argmax())
    f, cm = f1s(yi, maj, len(CLASSES))
    res["majority"] = {
        "f1": f,
        "macro_f1": float(f.mean()),
        "cm": cm,
        "acc": float((maj == yi).mean()),
    }
    for name, cols in sets.items():
        res[name] = loso(X, yi, g, cols, l2)
    print(
        "windows",
        len(yi),
        "subjects",
        len(np.unique(g)),
        "class counts",
        dict(zip(CLASSES, np.bincount(yi, minlength=len(CLASSES)).tolist(), strict=True)),
    )
    for name, r in res.items():
        print(
            f"\n== {name}: macro-F1 {r['macro_f1']:.3f} acc {r['acc']:.3f}",
            f"per-subject {r.get('subject_macro_f1_mean', float('nan')):.3f}"
            f"±{r.get('subject_macro_f1_sd', float('nan')):.3f}",
        )
        print("F1", {c: round(float(v), 3) for c, v in zip(CLASSES, r["f1"], strict=True)})
        print("CM rows=true cols=pred", CLASSES)
        print(r["cm"])
    out = {
        n: {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in r.items()}
        for n, r in res.items()
    }
    (DATA / "loso_results.json").write_text(json.dumps(out, indent=1))
    if "--save" in sys.argv:
        mu, sd, W, b = fit(X, yi, len(CLASSES), l2)
        model = {
            "classes": list(CLASSES),
            "feature_names": list(FEATURE_ORDER),
            "mean": mu.tolist(),
            "scale": sd.tolist(),
            "coef": W.tolist(),
            "intercept": b.tolist(),
            "meta": {
                "method": "activity_type_lr_v1",
                "dataset": "PPG-DaLiA (CC BY 4.0)",
                "doi": "10.24432/C53890",
                "loso_macro_f1": res["full"]["macro_f1"],
                "experimental": True,
                "windows": len(yi),
            },
        }
        MODEL_OUT.write_text(json.dumps(model, indent=1))
        print("saved", MODEL_OUT)


if __name__ == "__main__":
    {"extract": extract, "build": build, "train": train}[sys.argv[1]]()
