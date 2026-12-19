"""Axis-free orientation change (science.md §6.1 adapted method), synthetic only."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.spatial.transform import Rotation  # type: ignore[import-untyped]

from pulso.analytics._signal import (
    epoch_angle_changes,
    mean_angle_change,
    minute_orientation_activity,
    orientation_vectors,
)


def _hold(*vectors: tuple[float, float, float], seconds: int = 15) -> np.ndarray:
    return np.repeat(np.asarray(vectors, dtype=np.float64), seconds, axis=0)


def test_turn_about_vertical_is_detected_although_z_angle_is_unchanged() -> None:
    # (1,0,0) -> (0,1,0): both have z-angle 0 deg, yet the direction turned by 90 deg.
    d = epoch_angle_changes(orientation_vectors(_hold((1, 0, 0), (0, 1, 0))))
    finite = d[np.isfinite(d)]
    assert finite.max() == pytest.approx(90.0)
    assert np.count_nonzero(finite > 1e-9) == 1


def test_known_tilt_and_unit_independence() -> None:
    a = np.radians(30.0)
    still, tilted = (0.0, 0.0, 1.0), (np.sin(a) * 1.2, 0.0, np.cos(a) * 1.2)  # 1.2 g length
    d = epoch_angle_changes(orientation_vectors(_hold(still, tilted)))
    assert np.nanmax(d) == pytest.approx(30.0)


def test_any_fixed_rotation_of_the_axes_leaves_changes_identical() -> None:
    rng = np.random.default_rng(7)
    xyz = rng.normal(size=(600, 3))
    xyz /= np.linalg.norm(xyz, axis=1, keepdims=True)
    rot = Rotation.from_euler("zyx", [123.0, -41.0, 77.0], degrees=True).as_matrix()
    base = epoch_angle_changes(orientation_vectors(xyz))
    np.testing.assert_allclose(epoch_angle_changes(orientation_vectors(xyz @ rot.T)), base)


def test_norm_gate_and_epoch_support() -> None:
    xyz = _hold((0, 0, 1), seconds=30)
    xyz[11:13] = (0.0, 0.0, 0.4)  # outside 0.5-1.5 g -> invalid seconds
    vectors = orientation_vectors(xyz)
    assert np.isnan(vectors[11:13]).all() and np.isfinite(vectors[13:]).all()
    d = epoch_angle_changes(vectors)
    # Epoch 2 (seconds 10-14) has only 3 valid seconds: it and the next difference vanish.
    assert np.isnan(d[[0, 2, 3]]).all()
    assert d[1] == pytest.approx(0.0, abs=1e-6) and d[4] == pytest.approx(0.0, abs=1e-6)


def test_minute_activity_and_mean_change() -> None:
    a = np.radians(np.repeat(np.tile([0.0, 10.0], 12), 5))
    xyz = np.column_stack((np.sin(a), np.zeros(a.size), np.cos(a)))
    vectors = orientation_vectors(xyz)
    assert minute_orientation_activity(vectors)[1] == pytest.approx(10.0)
    still = orientation_vectors(_hold((0, 0, 1), seconds=120))
    assert mean_angle_change(still) == pytest.approx(0.0, abs=1e-6)
    assert np.isnan(minute_orientation_activity(np.full((60, 3), np.nan))[0])
