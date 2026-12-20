"""Synthetic missing-block and sufficiency tests; no participant fixtures."""

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from numpy.typing import NDArray

from tools.dreamt.degrade import block_mask, error_stats, measure, minimum_coverage


@pytest.mark.parametrize("coverage", [100, 90, 80, 70, 60, 50, 40, 30, 0])
def test_mask_exact_support_and_original_gaps(coverage: int) -> None:
    support = np.ones(3703, dtype=bool)
    support[500:700] = False
    keep = block_mask(support, coverage, np.random.default_rng(42))
    assert keep.sum() == round(support.sum() * coverage / 100)
    assert not keep[~support].any()
    assert np.array_equal(keep, block_mask(support, coverage, np.random.default_rng(42)))
    if 0 < coverage < 100:
        assert not np.array_equal(keep, block_mask(support, coverage, np.random.default_rng(43)))


def test_missingness_is_contiguous_and_time_is_preserved() -> None:
    support = np.ones(6000, dtype=bool)
    keep = block_mask(support, 50, np.random.default_rng(23))
    transitions = np.count_nonzero(np.diff(keep))
    assert transitions <= 20
    assert keep.shape == support.shape
    assert not block_mask(np.zeros(5, dtype=bool), 30, np.random.default_rng()).any()
    assert block_mask(np.array([], dtype=bool), 90, np.random.default_rng()).size == 0
    with pytest.raises(ValueError):
        block_mask(support, 101, np.random.default_rng())


def test_abstention_is_failure_even_with_zero_conditional_error() -> None:
    stats = error_stats(np.array([[0.0, 0.0, np.inf, np.inf]]))
    assert stats["median"] == stats["p90"] == 0
    assert stats["availability"] == 0.5
    assert stats["p90_including_abstention"] is None


def test_threshold_requires_all_higher_levels_and_enough_subjects() -> None:
    points = [
        {"coverage": level, "subjects": 10, "availability": 1.0, "p90_including_abstention": error}
        for level, error in [(100, 0), (90, 2), (80, 8), (70, 1)]
    ]
    assert minimum_coverage(points, 3) == 90
    points[0]["subjects"] = 9
    assert minimum_coverage(points, 3) is None


def test_shipped_functions_abstain_on_absent_signals() -> None:
    result = measure(np.full(8 * 3600, np.nan), np.full((8 * 3600, 3), np.nan), 0, 8 * 3600)
    assert all(value is None for value in result["values"].values())
    assert all(result["reasons"].values())


def test_shipped_nightly_outputs_and_dropout_abstention() -> None:
    hr = np.full(8 * 3600, 60.0)
    xyz = np.tile([0.0, 0.0, 1.0], (len(hr), 1))
    original = measure(hr, xyz, 0, len(hr))
    assert original["values"]["resting_hr_bpm"] == 60.0
    assert original["values"]["tst_min"] > 400
    keep = block_mask(np.ones(len(hr), dtype=bool), 30, np.random.default_rng(7))
    hr[~keep], xyz[~keep] = np.nan, np.nan
    degraded = measure(hr, xyz, 0, len(hr))
    assert all(value is None for value in degraded["values"].values())


def test_evaluation_preserves_native_single_channel_observations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: added paired losses must not erase pre-existing HR-only seconds."""
    import json

    from tools.dreamt import degrade

    hr = np.full(1000, 60.0)
    xyz = np.tile([0.0, 0.0, 1.0], (1000, 1))
    xyz[0] = np.nan
    np.savez(
        tmp_path / "synthetic.npz",
        hr_bpm=hr,
        acc_g=xyz,
        epoch_start_s=np.array([0, 30]),
        ibi_is_beat_events=False,
    )
    manifest = {
        "subjects": {
            "synthetic": {
                "excluded": False,
                "cache_file": "synthetic.npz",
                "ahi_group": "<5",
            }
        }
    }
    (tmp_path / "subjects.json").write_text(json.dumps(manifest))
    spec = {"discovery": ["synthetic"], "confirmation": []}
    (tmp_path / "degradation-preregistered.json").write_text(json.dumps({"protocol": spec}))
    monkeypatch.setattr(degrade, "protocol", lambda root: spec)
    calls: list[bool] = []

    def verify_measure(
        raw_hr: NDArray[np.float64], raw_xyz: NDArray[np.float64], bed: int, rise: int
    ) -> dict[str, Any]:
        assert raw_hr[0] == 60.0
        assert np.isnan(raw_xyz[0]).all()
        assert raw_hr.shape == (1000,)
        calls.append(True)
        return {"values": dict.fromkeys(degrade.TOLERANCES), "reasons": {}}

    monkeypatch.setattr(degrade, "measure", verify_measure)
    result = degrade.evaluate(tmp_path)
    assert result["eligible"] == 1
    assert len(calls) == 1 + 7 * degrade.DRAWS
    assert all(p["confirmed_proposal"] is None for p in result["proposals"].values())
