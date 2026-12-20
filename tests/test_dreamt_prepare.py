"""DREAMT adapter tests: generated signals only, no credentialed fixtures."""

import csv
from pathlib import Path

import numpy as np
import pytest

from tools.dreamt.prepare import (
    acc_to_g,
    ahi_group,
    align_epochs,
    external_directory,
    map_stage,
    prepare_subject,
)


def test_units_and_stage_mapping() -> None:
    np.testing.assert_array_equal(acc_to_g(np.array([[64.0, -32.0, 0.0]])), [[1, -0.5, 0]])
    assert [map_stage(s) for s in ["W", "N1", "N2", "N3", "R", "P", "Missing", ""]] == [
        0,
        1,
        2,
        3,
        4,
        -2,
        -1,
        -1,
    ]
    with pytest.raises(ValueError, match="unrecognized_stage"):
        map_stage("4")


def test_alignment_uses_psg_origin_and_preserves_unknown() -> None:
    origin = 24 * 64
    stages = np.r_[
        np.full(origin, -2), np.zeros(1920), np.ones(1920), np.full(1920, 4), np.ones(63)
    ].astype(np.int8)
    stages[origin + 1920 + 10] = -1
    labels, starts, trailing = align_epochs(stages, origin)
    np.testing.assert_array_equal(labels, [0, -1, 4])
    np.testing.assert_array_equal(starts, [24, 54, 84])
    assert trailing == 63
    with pytest.raises(ValueError, match="integer_second"):
        align_epochs(stages, origin + 1)


def test_ahi_boundaries() -> None:
    assert [ahi_group(v) for v in [-1, np.nan, 0, 4.9, 5, 15, 30]] == [
        "missing",
        "missing",
        "<5",
        "<5",
        "5-15",
        "15-30",
        "≥30",
    ]


def test_forbid_repository_output() -> None:
    with pytest.raises(ValueError, match="outside_repository"):
        external_directory(Path(__file__).parent)


def synthetic_csv(path: Path, *, gap: bool = False, seconds: int = 65) -> None:
    with path.open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "TIMESTAMP",
                "ACC_X",
                "ACC_Y",
                "ACC_Z",
                "TEMP",
                "EDA",
                "BVP",
                "HR",
                "IBI",
                "Sleep_Stage",
            ]
        )
        for tick in range(seconds * 64):
            if gap and tick == 20 * 64 + 1:
                continue
            stage = "P" if tick < 4 * 64 else "W" if tick < 34 * 64 else "R"
            writer.writerow([tick / 64, 0, 0, 64, 32, 1, 2, 60, 1, stage])


def test_streamed_cache_and_no_invented_beats(tmp_path: Path) -> None:
    source = tmp_path / "synthetic_whole_df.csv"
    synthetic_csv(source)
    info = prepare_subject(source, tmp_path)
    assert info["epochs"] == info["valid_psg_epochs"] == 2
    assert info["excluded"]
    assert info["reasons"] == ["less_than_4h_valid_psg"]
    assert all(v == 0 for v in info["source_missing_fraction"].values())
    with np.load(tmp_path / "synthetic.npz", allow_pickle=False) as data:
        np.testing.assert_array_equal(data["epoch_start_s"], [4, 34])
        np.testing.assert_array_equal(data["psg_stage"], [0, 4])
        np.testing.assert_array_equal(data["acc_g"], np.tile([0, 0, 1], (65, 1)))
        assert not data["ibi_is_beat_events"]
        np.testing.assert_array_equal(data["ibi_time_s"], [0])
        np.testing.assert_array_equal(data["ibi_end_s"], [65])
        np.testing.assert_array_equal(data["ibi_value_s"], [1])
        assert np.isnan(data["orientation_deg"][0])
        np.testing.assert_array_equal(data["orientation_deg"][1:], 0)


def test_missing_row_is_missing_psg_acc_and_ibi(tmp_path: Path) -> None:
    source = tmp_path / "synthetic_whole_df.csv"
    synthetic_csv(source, gap=True)
    info = prepare_subject(source, tmp_path)
    assert info["absent_grid_rows"] == 1
    with np.load(tmp_path / "synthetic.npz", allow_pickle=False) as data:
        assert data["psg_stage"][0] == -1
        assert np.isnan(data["acc_g"][20]).all()
        np.testing.assert_array_equal(data["ibi_time_s"], [0, 20 + 1 / 64, 20 + 2 / 64])
        assert np.isnan(data["ibi_value_s"][1])


def test_chunk_boundary_does_not_change_output(tmp_path: Path) -> None:
    source = tmp_path / "synthetic_whole_df.csv"
    synthetic_csv(source, seconds=1030)
    info = prepare_subject(source, tmp_path)
    assert info["source_rows"] == 1030 * 64
    with np.load(tmp_path / "synthetic.npz", allow_pickle=False) as data:
        assert len(data["ibi_time_s"]) == 1
        assert data["acc_g"][1024, 2] == 1
        assert info["stage_changes_off_grid"] == 0


def test_conflicting_stage_is_unknown_instead_of_majority_vote() -> None:
    stages = np.zeros(1920, dtype=np.int8)
    stages[100] = 4
    labels, _, _ = align_epochs(stages, 0)
    assert labels.tolist() == [-1]


def test_all_missing_signals_remain_missing(tmp_path: Path) -> None:
    source = tmp_path / "synthetic_whole_df.csv"
    with source.open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "TIMESTAMP",
                "ACC_X",
                "ACC_Y",
                "ACC_Z",
                "TEMP",
                "EDA",
                "BVP",
                "HR",
                "IBI",
                "Sleep_Stage",
            ]
        )
        for tick in range(1920):
            writer.writerow([tick / 64, "", "", "", "", "", "", "", "", "W"])
    info = prepare_subject(source, tmp_path)
    assert all(value == 1 for value in info["source_missing_fraction"].values())
    with np.load(tmp_path / "synthetic.npz", allow_pickle=False) as data:
        assert np.isnan(data["acc_g"]).all()
        assert np.isnan(data["hr_supported_bpm"]).all()
        assert np.isnan(data["ibi_value_s"]).all()
        assert not data["hr_observed"].any()


def test_nonmonotonic_timestamp_fails(tmp_path: Path) -> None:
    source = tmp_path / "synthetic_whole_df.csv"
    synthetic_csv(source)
    lines = source.read_text().splitlines()
    lines[10], lines[11] = lines[11], lines[10]
    source.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="nonmonotonic"):
        prepare_subject(source, tmp_path)


def test_released_checksums_detect_corruption(tmp_path: Path) -> None:
    import hashlib

    from tools.dreamt.prepare import verify_release

    (tmp_path / "data_64Hz").mkdir()
    names = ["Metadata.txt", "participant_info.csv", "data_64Hz/synthetic_whole_df.csv"]
    checksums = []
    for name in names:
        (tmp_path / name).write_text("synthetic\n")
        checksums.append(f"{hashlib.sha256(b'synthetic\n').hexdigest()} {name}")
    (tmp_path / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n")
    assert len(verify_release(tmp_path)) == 3
    (tmp_path / names[-1]).write_text("changed\n")
    with pytest.raises(ValueError, match="checksum_mismatch"):
        verify_release(tmp_path)
