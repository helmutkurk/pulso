"""PPG-DaLiA loading and feature building. Run via run.py with `python -I`.

The official format is a Python pickle (S*.pkl, written by Python 2, hence latin1).
Pickles are untrusted: loading uses a restricted unpickler that only resolves numpy
array reconstruction helpers and plain builtins containers; any other global raises.
"""

from __future__ import annotations

import io
import pickle
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pulso.analytics.activity_type import CLASSES, WINDOW_S, window_features

FloatArray = NDArray[np.float64]

# DaLiA activity ids: 0 transient, 1 sitting, 2 stairs, 3 table soccer, 4 cycling,
# 5 driving, 6 lunch break, 7 walking, 8 working.
ACTIVITY_TO_CLASS = {
    1: "rest",
    5: "rest",
    6: "rest",
    8: "rest",
    7: "walking",
    4: "cycling",
    2: "stairs",
    3: "sport_other",
}
_ALLOWED = {
    ("numpy", "ndarray"),
    ("numpy", "dtype"),
    ("numpy.core.multiarray", "_reconstruct"),
    ("numpy.core.multiarray", "scalar"),
    ("numpy._core.multiarray", "_reconstruct"),
    ("numpy._core.multiarray", "scalar"),
    ("builtins", "dict"),
    ("builtins", "list"),
    ("builtins", "tuple"),
    ("builtins", "set"),
    ("builtins", "int"),
    ("builtins", "float"),
    ("builtins", "str"),
    ("builtins", "bytes"),
    ("_codecs", "encode"),
    ("collections", "OrderedDict"),
}


class _Restricted(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> Any:
        if (module, name) not in _ALLOWED:
            raise pickle.UnpicklingError(f"blocked global {module}.{name}")
        if module.startswith("numpy"):
            mod = __import__(
                "numpy._core.multiarray" if "multiarray" in module else "numpy", fromlist=["x"]
            )
            return getattr(mod, name)
        return super().find_class(module, name)


def load_pickle(path: Path) -> dict[str, Any]:
    with path.open("rb") as f:
        obj = _Restricted(io.BytesIO(f.read()), encoding="latin1").load()
    if not isinstance(obj, dict):
        raise ValueError("unexpected pickle root")
    return obj


def safe_extract(zpath: Path, dest: Path, want: tuple[str, ...]) -> list[Path]:
    """Extract only members whose name ends with one of `want`, rejecting path escapes."""
    out: list[Path] = []
    root = dest.resolve()
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            if info.is_dir() or not info.filename.endswith(want):
                continue
            target = (dest / info.filename).resolve()
            if root not in target.parents:
                raise ValueError(f"unsafe member {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, target.open("wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            out.append(target)
    return out


def second_series(sub: dict[str, Any]) -> tuple[FloatArray, FloatArray, NDArray[np.int64]]:
    """Per-second (gravity xyz in g, HR bpm, activity id) from one subject dict."""
    acc = np.asarray(sub["signal"]["wrist"]["ACC"], dtype=np.float64)  # 32 Hz
    # pickle ACC is already in g (norm ~1.04, range +-2 g); no rescale
    n = acc.shape[0] // 32
    grav = acc[: n * 32].reshape(n, 32, 3).mean(axis=1)  # 1 Hz mean vector ~ gravity
    # HR 1 Hz from ECG R peaks (RespiBAN 700 Hz): instantaneous rate, median-smoothed.
    rp = np.asarray(sub["rpeaks"], dtype=np.float64) / 700.0
    rr = np.diff(rp)
    ok = (rr > 0.3) & (rr < 2.0)
    mid, bpm = rp[1:][ok], 60.0 / rr[ok]
    t = np.arange(n, dtype=np.float64) + 0.5
    hr = np.full(n, np.nan)
    for i in range(n):  # median of beats in a +-4 s neighbourhood
        sel = bpm[(mid > t[i] - 4) & (mid < t[i] + 4)]
        if sel.size >= 3:
            hr[i] = np.median(sel)
    act = np.asarray(sub["activity"]).reshape(-1)  # 4 Hz
    a = np.array(
        [np.bincount(act[i * 4 : (i + 1) * 4].astype(int), minlength=9).argmax() for i in range(n)],
        dtype=np.int64,
    )
    return grav, hr, a


def windows(
    grav: FloatArray, hr: FloatArray, act: NDArray[np.int64], step: int = 30, purity: float = 0.9
) -> tuple[FloatArray, list[str]]:
    xs: list[FloatArray] = []
    ys: list[str] = []
    for s in range(0, grav.shape[0] - WINDOW_S + 1, step):
        a = act[s : s + WINDOW_S]
        top = np.bincount(a, minlength=9).argmax()
        if top not in ACTIVITY_TO_CLASS or (a == top).mean() < purity:
            continue
        f = window_features(grav[s : s + WINDOW_S], hr[s : s + WINDOW_S])
        if f is not None:
            xs.append(f)
            ys.append(ACTIVITY_TO_CLASS[int(top)])
    assert set(ys) <= set(CLASSES)
    return (np.vstack(xs) if xs else np.empty((0, 12))), ys
