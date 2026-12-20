"""Synthetic sleep-window evaluation arithmetic and frozen-function integration."""

from pathlib import Path

import numpy as np
import pytest

from tools.dreamt.validate_window import (
    binary_counts,
    binary_rates,
    difference_stats,
    evaluate_subject,
    project_minutes,
    reference_metrics,
    summarize,
)


def test_psg_accounting_excludes_terminal_wake_and_preserves_missing() -> None:
    stages = np.array([0, 0, 1, 2, 0, 3, 4, 0])
    starts = np.arange(120, 360, 30)
    assert reference_metrics(stages, starts) == {
        "tst_min": 2.0,
        "sol_proxy_min": 1.0,
        "waso_min": 0.5,
        "efficiency_proxy_pct": 50.0,
        "start_min": 3.0,
        "end_min": 5.5,
    }
    stages[4] = -1
    assert reference_metrics(stages, starts) is None
    assert reference_metrics(np.zeros(8), starts) is None


def test_bias_mae_and_sample_sd_limits() -> None:
    stats = difference_stats(np.array([-2.0, 0.0, 2.0]))
    assert stats["bias"] == 0
    assert stats["mae"] == pytest.approx(4 / 3)
    assert stats["loa_low"] == pytest.approx(-3.92)
    assert stats["loa_high"] == pytest.approx(3.92)
    assert difference_stats(np.array([2.0]))["loa_low"] is None
    assert difference_stats(np.array([]))["bias"] is None


def test_epoch_midpoint_alignment_and_abstention_denominators() -> None:
    labels = np.array([0, 1, -1], dtype=np.int8)
    starts = np.array([16, 46, 76, 106, 136, 166])
    pred = project_minutes(labels, starts)
    np.testing.assert_array_equal(pred, [0, 1, 1, -1, -1, -1])
    counts = binary_counts(np.array([0, 0, 2, 1, -1, 4]), pred)
    np.testing.assert_array_equal(counts, [[1, 1, 0], [0, 1, 2]])
    rates = binary_rates(counts)
    assert rates["sleep_sensitivity"] == 1
    assert rates["sleep_specificity"] == 0.5
    assert rates["coverage"] == 0.6
    assert rates["sleep_class_coverage"] == pytest.approx(1 / 3)
    assert (project_minutes(None, starts) == -1).all()
    assert binary_rates(np.zeros((2, 3)))["sleep_sensitivity"] is None


def test_shared_functions_abstain_on_short_recording() -> None:
    n = 5 * 3600
    data = {
        "schema_version": np.array(1),
        "second_time_s": np.arange(n),
        "hr_bpm": np.full(n, 60.0),
        "acc_g": np.tile([0.0, 0.0, 1.0], (n, 1)),
        "epoch_start_s": np.arange(0, n, 30),
        "psg_stage": np.ones(n // 30),
        "psg_origin_s": np.array(0),
    }
    row = evaluate_subject(data)
    assert not row["window_available"]
    assert all(value is None for value in row["differences"].values())
    assert row["confusion"][1][2] == n // 30
    data["schema_version"] = np.array(2)
    with pytest.raises(ValueError, match="invalid_window_cache"):
        evaluate_subject(data)


def test_aggregate_bootstrap_is_subject_based_reproducible_and_empty_safe() -> None:
    rows = [
        {
            "differences": {"tst_min": d},
            "confusion": [[1, 1, 0], [0, 2, 1]],
            "window_available": True,
            "partial": True,
            "reasons": [],
            "metric_reasons": {},
        }
        for d in [-2.0, 0.0, 2.0]
    ]
    result = summarize(rows)
    assert result == summarize(rows)
    assert result["metrics"]["tst_min"]["n"] == 3
    assert result["metrics"]["tst_min"]["ci95"]["bias"]["valid_replicates"] == 2000
    assert result["metrics"]["sol_proxy_min"]["n"] == 0
    assert summarize([])["binary"]["coverage"] is None
    assert summarize(rows[:1])["metrics"]["tst_min"]["ci95"]["bias"] is None


def test_report_regeneration_preserves_later_sections(tmp_path: Path) -> None:
    from tools.dreamt.report_window import replace_section

    report = tmp_path / "report.md"
    report.write_text("# Doc\n\n## A\nold\n\n## B\nkeep\n")
    replace_section(report, "## A", "## A\nnew\n")
    assert report.read_text() == "# Doc\n\n## A\nnew\n\n## B\nkeep\n"
    replace_section(report, "## C", "## C\nadded\n")
    assert report.read_text().endswith("## B\nkeep\n\n## C\nadded\n")
