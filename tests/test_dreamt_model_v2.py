"""Synthetic checks for subject isolation, paired release rules and LR loss choice."""

from dataclasses import replace

import numpy as np
import pytest

from pulso.analytics.sleep_stage_features import StageFeatures
from tools.dreamt.model_v2 import assign_folds, score, ship_rule, summarize
from tools.sleep_stages.features import Subject
from tools.sleep_stages.train import fit


def test_subject_folds_are_deterministic_and_stratified() -> None:
    groups = {f"cohort-{g}/subject-{i}": g for g in ("walch", "<5", "≥30") for i in range(23)}
    first = assign_folds(groups)
    assert first == assign_folds(dict(reversed(list(groups.items()))))
    assert set(first) == set(groups)
    for group in set(groups.values()):
        counts = np.bincount([first[k] for k, g in groups.items() if g == group], minlength=5)
        assert counts.max() - counts.min() <= 1


def delta(value: float, lower: float) -> dict:
    return {"kappa_difference": {"value": value, "ci95": {"low": lower, "high": 0.2}}}


@pytest.mark.parametrize(
    "gain,low,walch,expected",
    [
        (0.05, 0.001, -0.02, True),
        (0.049, 0.01, 0.1, False),
        (0.1, 0, 0.1, False),
        (0.1, -0.01, 0.1, False),
        (0.1, 0.01, -0.021, False),
    ],
)
def test_release_requires_every_condition(
    gain: float, low: float, walch: float, expected: bool
) -> None:
    assert ship_rule(delta(gain, low), delta(walch, -0.1)) == expected
    assert not ship_rule({}, delta(walch, -0.1))


def test_paired_bootstrap_zero_difference_and_masked_duration() -> None:
    matrix = np.diag([10, 20, 5, 5]).tolist()
    result = {
        "confusion": matrix,
        "displayed_confusion": np.c_[matrix, np.zeros(4)].tolist(),
        "bias": {"rem": 0.5, "deep": -1.0},
    }
    summary = summarize([{"v1": result, "v2": result} for _ in range(3)])
    assert summary["kappa_difference"] == {
        "value": 0.0,
        "ci95": {"low": 0.0, "high": 0.0, "valid_replicates": 2000},
    }
    assert summary["v2"]["bias_min"]["rem"]["value"] == 0.5


def test_loss_choice_and_scoring_never_use_reference_as_inference_mask() -> None:
    # Constant features isolate class priors: natural loss fits prevalence, balanced loss uniform.
    target = np.repeat(np.arange(4), [40, 20, 10, 10]).astype(np.int64)
    x = np.zeros((len(target), 32))
    empty = np.empty(0)
    features = StageFeatures(
        x, np.ones(len(target), dtype=bool), empty, empty, np.empty(0, dtype=bool), (), 0
    )
    subject = Subject("synthetic", features, target, 1, {}, empty, empty, 0)
    balanced, _ = fit([subject])
    natural, info = fit([subject], class_balance=False)
    assert info["solver_success"]
    assert np.ptp(balanced.intercept) < 1e-6
    assert natural.intercept[0] > natural.intercept[1] > natural.intercept[2]
    # Unknown reference epochs affect scoring only; decoding remains defined across them.
    changed = replace(subject, labels=np.where(np.arange(len(target)) % 3 == 0, -1, target))
    result = score(changed, natural)
    assert np.sum(result["confusion"]) == np.sum(changed.labels >= 0)


def test_report_never_renders_restricted_subject_rows() -> None:
    from tools.dreamt.report_model_v2 import render

    empty = {"n_subjects": 0}
    data = {
        "dreamt": empty,
        "walch": empty,
        "by_ahi": {},
        "ship": False,
        "preregistration_sha256": "synthetic-hash",
        "exclusions": 0,
        "subjects": [{"restricted_sentinel": "must-stay-external"}],
    }
    report = render(data)
    assert "must-stay-external" not in report
    assert "no runtime model shipped" in report


def test_walch_stream_filter_retains_only_recording_interval(tmp_path) -> None:
    from tools.sleep_stages.features import numeric_file

    path = tmp_path / "synthetic.txt"
    path.write_text("-100,1,2,3\n-1,4,5,6\n0,7,8,9\n1,10,11,12\n100,13,14,15\n")
    all_rows = numeric_file(path)
    selected = numeric_file(path, interval=(-1, 2))
    np.testing.assert_array_equal(selected, all_rows[1:4])
