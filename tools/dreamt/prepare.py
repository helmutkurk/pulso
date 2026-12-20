"""Stream the released 64-Hz tables into small, externally stored subject caches."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import os
import resource
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
from numpy.typing import NDArray

from pulso.analytics.sleep_stage_features import hr_adapter, orientation_change
from tools.sleep_stages.download import sha256

ROOT = Path.home() / ".cache/pulso/datasets/dreamt-2.2.0"
OUTPUT = ROOT.parent / "dreamt-derived"
STAGES = ("W", "N1", "N2", "N3", "R")
SCHEMA = 1


def map_stage(value: str) -> int:
    """Keep five PSG classes; preparation is distinct from unscored PSG."""
    value = value.strip()
    if value in STAGES:
        return STAGES.index(value)
    if value == "P":
        return -2
    if value in ("", "Missing", "missing", "nan", "NaN"):
        return -1
    raise ValueError("unrecognized_stage_code")


def ahi_group(value: float) -> str:
    if not np.isfinite(value) or value < 0:
        return "missing"
    return "<5" if value < 5 else "5-15" if value < 15 else "15-30" if value < 30 else "≥30"


def acc_to_g(values: NDArray[np.float64]) -> NDArray[np.float64]:
    return values / 64.0


def align_epochs(
    stages: NDArray[np.int8], origin_tick: int, rate: int = 64
) -> tuple[NDArray[np.int8], NDArray[np.int64], int]:
    """Keep complete PSG epochs; any missing, mixed or absent row makes an epoch missing."""
    width = 30 * rate
    count, trailing = divmod(len(stages) - origin_tick, width)
    blocks = stages[origin_tick : origin_tick + count * width].reshape(count, width)
    labels = np.full(count, -1, dtype=np.int8)
    if count:
        good = (blocks[:, 0] >= 0) & np.all(blocks == blocks[:, :1], axis=1)
        labels[good] = blocks[good, 0]
    starts = origin_tick / rate + 30 * np.arange(count, dtype=np.float64)
    # An integer-second PSG origin is required by the one-second signal adapter.
    if origin_tick % rate:
        raise ValueError("psg_origin_not_integer_second")
    return labels, starts.astype(np.int64), trailing


def number(value: str) -> float:
    return float(value) if value.strip() else float("nan")


def last_timestamp(path: Path) -> float:
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - 8192))
        lines = stream.read().splitlines()
    return float(lines[-1].split(b",", 1)[0])


def prepare_subject(path: Path, output: Path) -> dict[str, Any]:
    """Memory bounded by one chunk and compact arrays for one recording, never a cohort."""
    final_tick = round(last_timestamp(path) * 64)
    if not 0 <= final_tick <= 48 * 3600 * 64:
        raise ValueError("recording_outside_0_48h")
    n = final_tick // 64 + 1
    stages = np.full(final_tick + 1, -1, dtype=np.int8)
    sums = np.zeros((n, 6))  # XYZ, temperature, EDA, BVP (coverage only)
    counts = np.zeros((n, 6), dtype=np.int64)
    row_counts = np.zeros(n, dtype=np.int64)
    hr = np.full(n, np.nan)
    raw_counts = np.zeros(8, dtype=np.int64)
    ibi_grid = np.full(final_tick + 1, np.nan)
    previous_tick = -1
    rows = 0
    first_psg: int | None = None
    label_changes: list[int] = []
    previous_stage = -2
    with path.open() as stream:
        header = next(csv.reader(stream))
        names = (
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
        )
        columns = tuple(header.index(name) for name in names)
        converters: dict[int | str, Callable[[str], float]] = {
            index: number for index in columns[:-1]
        }
        converters[columns[-1]] = lambda value: float(map_stage(value))
        while True:
            # Avoid loadtxt's empty-input warning on the final chunk.
            first_line = next(stream, None)
            if first_line is None:
                break
            lines = itertools.chain((first_line,), itertools.islice(stream, 65535))
            chunk = np.loadtxt(
                lines,
                delimiter=",",
                usecols=columns,
                converters=converters,
                max_rows=65536,
                ndmin=2,
                encoding="utf-8",
            )
            ticks = np.rint(chunk[:, 0] * 64).astype(np.int64)
            if (
                not np.allclose(chunk[:, 0] * 64, ticks, atol=1e-6, rtol=0)
                or ticks[0] <= previous_tick
                or np.any(np.diff(ticks) <= 0)
                or ticks[-1] > final_tick
                or ticks[0] < 0
            ):
                raise ValueError("nonmonotonic_or_off_grid_timestamps")
            previous_tick = int(ticks[-1])
            bins = ticks // 64
            raw_counts += np.isfinite(chunk[:, 1:9]).sum(axis=0)
            row_counts += np.bincount(bins, minlength=n)
            for j in range(6):
                valid = np.isfinite(chunk[:, j + 1])
                sums[:, j] += np.bincount(bins[valid], weights=chunk[valid, j + 1], minlength=n)
                counts[:, j] += np.bincount(bins[valid], minlength=n)
            on_second = ticks % 64 == 0
            hr[bins[on_second]] = chunk[on_second, 7]
            codes = chunk[:, 9].astype(np.int8)
            stages[ticks] = codes
            scored = np.flatnonzero(codes != -2)
            if first_psg is None and len(scored):
                first_psg = int(ticks[scored[0]])
            changed = np.flatnonzero(codes != np.r_[previous_stage, codes[:-1]])
            label_changes.extend(ticks[changed].tolist())
            previous_stage = int(codes[-1])
            ibi_grid[ticks] = chunk[:, 8]
            rows += len(chunk)
    if first_psg is None:
        raise ValueError("no_psg_annotation")
    labels, epoch_times, trailing = align_epochs(stages, first_psg)
    averages = np.full_like(sums, np.nan)
    np.divide(sums, counts, out=averages, where=counts > 0)
    xyz = acc_to_g(averages[:, :3])
    # 64-Hz table repeats the native 32-Hz ACC. Each second needs >=80%
    # support and no absent table rows; no interpolation across a table gap.
    valid_acc = (counts[:, :3].min(axis=1) >= 0.8 * 64) & (row_counts == 64)
    xyz[~valid_acc] = np.nan
    supported_hr, observed_hr = hr_adapter(np.column_stack((np.arange(n), hr)), 0, n)
    motion = orientation_change(xyz)
    reasons = []
    if np.count_nonzero(labels >= 0) < 480:
        reasons.append("less_than_4h_valid_psg")
    off_grid = sum((tick - first_psg) % 1920 != 0 for tick in label_changes if tick >= first_psg)
    # Mixed-label epochs remain unknown, rather than rounding annotation changes.
    if off_grid:
        reasons.append("stage_changes_off_psg_grid")
    before = np.r_[np.nan, ibi_grid[:-1]]
    changed_ibi = ~((ibi_grid == before) | (np.isnan(ibi_grid) & np.isnan(before)))
    changed_ibi[0] = True
    ibi_t = np.flatnonzero(changed_ibi).astype(np.float64) / 64
    ibi_v = ibi_grid[changed_ibi]
    if np.any(np.isfinite(ibi_v) & ((ibi_v <= 0) | (ibi_v > 10))):
        raise ValueError("ibi_outside_verified_seconds_scale")
    info: dict[str, Any] = {
        "source": path.name,
        "source_bytes": path.stat().st_size,
        "source_rows": rows,
        "expected_grid_rows": len(stages),
        "absent_grid_rows": len(stages) - rows,
        "epochs": len(labels),
        "valid_psg_epochs": int(np.count_nonzero(labels >= 0)),
        "missing_psg_epochs": int(np.count_nonzero(labels < 0)),
        "trailing_psg_samples": trailing,
        "stage_changes_off_grid": off_grid,
        "stage_counts": {name: int(np.count_nonzero(labels == j)) for j, name in enumerate(STAGES)},
        "source_missing_fraction": dict(
            zip(names[1:9], (1 - raw_counts / rows).tolist(), strict=True)
        ),
        "second_missing_fraction": {
            "hr_raw": float(np.mean(~np.isfinite(hr))),
            "hr_supported": float(np.mean(~np.isfinite(supported_hr))),
            "acc": float(np.mean(~np.isfinite(xyz).all(axis=1))),
            "orientation": float(np.mean(~np.isfinite(motion))),
        },
        "ibi_status": "resampled_held_series_not_beat_events_rmssd_unavailable",
        "excluded": bool(reasons),
        "reasons": reasons,
    }
    destination = output / f"{path.name.split('_')[0]}.npz"
    temporary = destination.with_suffix(".tmp")
    with temporary.open("wb") as stream:
        np.savez_compressed(
            stream,
            schema_version=SCHEMA,
            epoch_start_s=epoch_times,
            psg_stage=labels,
            second_time_s=np.arange(n, dtype=np.int64),
            hr_bpm=hr,
            hr_supported_bpm=supported_hr,
            hr_observed=observed_hr,
            acc_g=xyz,
            acc_valid_rows=counts[:, :3],
            orientation_deg=motion,
            temperature_c=averages[:, 3],
            eda_us=averages[:, 4],
            ibi_time_s=ibi_t,
            ibi_value_s=ibi_v,
            ibi_end_s=np.r_[ibi_t[1:], (final_tick + 1) / 64],
            ibi_is_beat_events=False,
            psg_origin_s=first_psg / 64,
            trailing_psg_samples=trailing,
        )
    temporary.replace(destination)
    info["cache_bytes"] = destination.stat().st_size
    info["cache_file"] = destination.name
    return info


def external_directory(path: Path) -> Path:
    path = path.expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    if path == repo or repo in path.parents:
        raise ValueError("restricted_data_output_must_be_outside_repository")
    return path


def write_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def verify_release(root: Path) -> dict[str, str]:
    """Check the released checksums before interpreting any restricted signals."""
    entries = {}
    for line in (root / "SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        if name.startswith("data_64Hz/") or name in ("Metadata.txt", "participant_info.csv"):
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("unsafe_checksum_path")
            if sha256(root / name) != digest:
                raise ValueError("release_checksum_mismatch")
            entries[name] = digest
    discovered = {str(p.relative_to(root)) for p in (root / "data_64Hz").glob("*.csv")}
    if not discovered or not discovered.issubset(entries):
        raise ValueError("subject_missing_from_release_checksums")
    if not {"Metadata.txt", "participant_info.csv"}.issubset(entries):
        raise ValueError("metadata_missing_from_release_checksums")
    return entries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    root, output = args.root.resolve(), external_directory(args.output)
    if not root.is_dir():
        raise SystemExit("DREAMT dataset path missing")
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    write_json(output / "source-checksums.json", verify_release(root))
    protocol = Path(__file__).with_name("README.md").read_bytes()
    prereg = {
        "schema_version": SCHEMA,
        "protocol_sha256": hashlib.sha256(protocol).hexdigest(),
        "seed": 20261220,
        "minimum_valid_psg_epochs": 480,
        "purpose": "ingestion_only_indirect_validation_no_fitting",
        "ibi_policy": "preserve_resampled_series_never_invent_beats",
    }
    write_json(output / "prepare-preregistered.json", prereg)
    with (root / "participant_info.csv").open() as stream:
        participants = {row["SID"]: row for row in csv.DictReader(stream)}
    paths = sorted((root / "data_64Hz").glob("*_whole_df.csv"))
    if not paths:
        raise SystemExit("No 64-Hz subject tables found")
    results = {}
    started = time.monotonic()
    for index, path in enumerate(paths):
        sid = path.name.split("_")[0]
        try:
            info = prepare_subject(path, output)
        except (ValueError, KeyError) as exc:
            info = {"excluded": True, "reasons": [str(exc)]}
        row = participants.get(sid, {})
        group = ahi_group(number(row.get("AHI", "")))
        info["ahi_group"] = group
        results[sid] = info
        write_json(output / "subjects.json", {"schema_version": SCHEMA, "subjects": results})
        print(
            f"processed {index + 1}/{len(paths)}; excluded_so_far="
            f"{sum(item['excluded'] for item in results.values())}",
            flush=True,
        )
    summary = {
        "subjects_prepared": sum("cache_file" in item for item in results.values()),
        "subjects_eligible": sum(not item["excluded"] for item in results.values()),
        "subjects_excluded": sum(item["excluded"] for item in results.values()),
        "total_epochs": sum(item.get("epochs", 0) for item in results.values()),
        "valid_psg_epochs": sum(item.get("valid_psg_epochs", 0) for item in results.values()),
        "cache_bytes": sum(item.get("cache_bytes", 0) for item in results.values()),
        "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        "elapsed_seconds": time.monotonic() - started,
    }
    write_json(output / "prepare-summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
