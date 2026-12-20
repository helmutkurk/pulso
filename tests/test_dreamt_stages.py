"""Synthetic adapter and evaluation-accounting tests; no participant fixtures."""

import numpy as np
import pytest

from tools.dreamt.validate_stages import cached_inputs, map_stages, summarize
from tools.sleep_stages.features import from_signals
from tools.sleep_stages.validate import confusion


def signals() -> dict[str, np.ndarray]:
    n = 124
    return {
        "schema_version": np.array(1),
        "epoch_start_s": np.arange(4, 124, 30),
        "psg_origin_s": np.array(4),
        "psg_stage": np.array([0, 1, 3, 4]),
        "second_time_s": np.arange(n),
        "hr_bpm": np.full(n, 60.0),
        "acc_g": np.tile([0.0, 0.0, 1.0], (n, 1)),
    }


def test_four_class_mapping_and_unscored() -> None:
    np.testing.assert_array_equal(map_stages(np.arange(-2, 5)), [-1, -1, 0, 1, 1, 2, 3])
    with pytest.raises(ValueError, match="unexpected_cached_stage"):
        map_stages(np.array([5]))


def test_inputs_use_shared_adapter_on_interval_and_ignore_preparation() -> None:
    data = signals()
    data["hr_bpm"][:4] = 200
    data["acc_g"][:4] = 0
    features, labels = cached_inputs(data)
    expected = from_signals(
        np.column_stack((np.arange(4, 124), np.full(120, 60.0))), data["acc_g"][4:], 4
    )
    np.testing.assert_allclose(features.values, expected.values, equal_nan=True)
    np.testing.assert_array_equal(labels, [0, 1, 2, 3])
    np.testing.assert_allclose(features.hr, 60)
    assert np.isnan(features.motion[0])
    np.testing.assert_allclose(features.motion[1:], 0)
    assert "stage_interval_outside_180_840_min" in features.reasons


def test_missing_and_invalid_inputs_remain_unavailable() -> None:
    data = signals()
    data["hr_bpm"][40:70] = np.nan
    data["hr_bpm"][80] = 250
    data["acc_g"][40:70] = np.nan
    features, _ = cached_inputs(data)
    assert np.isnan(features.hr[36:66]).all()
    assert np.isnan(features.hr[76])
    assert not features.eligible[1:3].any()
    data["acc_g"][:] = [0, 0, 64]  # Counts must never masquerade as g.
    features, _ = cached_inputs(data)
    assert np.isnan(features.motion).all()
    assert "insufficient_stage_motion_coverage" in features.reasons


@pytest.mark.parametrize("field", ["schema_version", "epoch_start_s", "second_time_s"])
def test_invalid_cache_rejected(field: str) -> None:
    data = signals()
    data[field] = data[field] + 1
    with pytest.raises(ValueError):
        cached_inputs(data)


def test_binary_metrics_pool_cells_and_keep_abstention_separate() -> None:
    y = np.array([0, 0, 1, 2, 3])
    pred = np.array([0, 1, 2, 3, -1])
    c = confusion(y, pred)
    result = summarize([{"confusion": c.tolist()}], "confusion")
    binary = result["pooled"]["binary"]
    assert binary["sleep_sensitivity"] == 1.0
    assert binary["sleep_specificity"] == 0.5
    assert result["n_epochs"] == 4
    assert confusion(y, pred, unknown=True).sum() == 5
    assert result["pooled"]["accuracy"] == 0.25
    assert summarize([], "confusion")["n_subjects"] == 0


def test_stage_f1_uses_confusion_cells_and_subject_bootstrap() -> None:
    from tools.dreamt.stage_f1 import add_f1, f1

    c = np.array([[2, 1, 0, 0], [0, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    np.testing.assert_allclose(f1(c)[:2], [0.8, 2 / 3])
    assert np.isnan(f1(c)[2:]).all()
    result = summarize([{"confusion": c.tolist()}], "confusion")
    add_f1(result, [{"confusion": c.tolist()}], "confusion")
    assert result["pooled"]["stages"]["wake"]["f1"] == 0.8
    assert result["pooled"]["stages"]["deep"]["f1"] is None
    assert result["pooled"]["stages"]["deep"]["ci95"]["f1"] is None
    assert result["subject_mean"]["stages"]["light"]["f1"] == pytest.approx(2 / 3)
