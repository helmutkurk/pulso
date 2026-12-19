"""Day boundaries, timezones, sleep assignment and incremental recompute (synthetic only)."""

import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from pulso import pipeline
from pulso.store import connect
from tests import synth_db
from tests.synth_db import add_seconds, at, set_profile

NOW = at("2024-03-07", "12:00")
VERIFIED = pipeline.Capabilities(axes_verified=True, rr_order_verified=True)


@pytest.fixture(scope="module")
def two_days(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("db") / "two.db"
    synth_db.build(path)
    return path


@pytest.fixture
def db(two_days: Path, tmp_path: Path) -> Iterator[Path]:
    copy = Path(shutil.copy(two_days, tmp_path / "copy.db"))
    yield copy
    for leftover in tmp_path.glob("copy.db*"):  # ~80 MB per copy; /tmp is often a tmpfs
        leftover.unlink()


@pytest.mark.parametrize(
    ("day", "hours"), [("2024-03-30", 24), ("2024-03-31", 23), ("2024-10-27", 25)]
)
def test_day_length_follows_dst(day: str, hours: int) -> None:
    start, end = pipeline.day_bounds(date.fromisoformat(day), ZoneInfo("Europe/Berlin"))
    assert end - start == hours * 3600


@pytest.mark.parametrize(
    ("zone", "expected"),
    [("UTC", ["2024-03-04"]), ("Asia/Tokyo", ["2024-03-05"]), ("America/Lima", ["2024-03-04"])],
)
def test_days_are_split_in_the_profile_zone(tmp_path: Path, zone: str, expected: list[str]) -> None:
    conn = connect(tmp_path / "tz.db")
    set_profile(conn, zone)
    start = 1_709_568_000  # 2024-03-04T16:00Z
    add_seconds(conn, start, start + 120)
    assert pipeline.recompute(conn, now=NOW) == expected


def test_samples_on_both_sides_of_midnight_land_on_their_own_day(tmp_path: Path) -> None:
    conn = connect(tmp_path / "edge.db")
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "23:58"), at("2024-03-05", "00:03"))
    assert pipeline.recompute(conn, now=NOW) == ["2024-03-04", "2024-03-05"]
    minutes = [
        pipeline.compute_day(conn, date(2024, 3, d), now=NOW).summary["metrics"]["wear_minutes"]
        for d in (4, 5)
    ]
    assert [m["value"] for m in minutes] == [2.0, 3.0]


def test_profile_zone_defaults_to_the_system_zone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    assert pipeline.load_profile(connect(tmp_path / "new.db")).timezone == "Asia/Tokyo"


def test_sleep_belongs_to_the_wake_up_day(db: Path) -> None:
    conn = connect(db)
    pipeline.recompute(conn, capabilities=VERIFIED, now=NOW)
    wake_day = pipeline.compute_day(conn, date(2024, 3, 5), capabilities=VERIFIED, now=NOW).summary
    assert wake_day["sleep"]["sleep_date"] == "2024-03-05"
    assert abs(wake_day["sleep"]["onset_ts"] - at("2024-03-04", "23:00")) <= 600
    assert abs(wake_day["sleep"]["final_awakening_ts"] - at("2024-03-05", "07:00")) <= 600
    metrics = wake_day["metrics"]
    assert 450 <= metrics["total_sleep_time"]["value"] <= 490
    assert metrics["resting_hr_sleep"]["value"] == pytest.approx(53, abs=1.5)
    assert metrics["rmssd"]["value"] == pytest.approx(48)  # alternating 1000/1048 ms history
    assert metrics["rmssd"]["evidence"] == "validated_elsewhere"
    assert metrics["sleep_midpoint"]["value"] == pytest.approx(180, abs=10)
    assert len(wake_day["workouts"]) == 1
    before = pipeline.compute_day(conn, date(2024, 3, 4), capabilities=VERIFIED, now=NOW).summary
    assert before["sleep"] is None


def test_unverified_signals_are_unsupported_not_guessed(db: Path) -> None:
    conn = connect(db)
    caps = pipeline.Capabilities(gravity_verified=False)
    summary = pipeline.compute_day(conn, date(2024, 3, 5), capabilities=caps, now=NOW).summary
    for metric_id in ("rmssd", "total_sleep_time", "mvpa_minutes", "interdaily_stability"):
        metric = summary["metrics"][metric_id]
        assert (metric["value"], metric["quality"]) == (None, "unsupported"), metric_id
        assert metric["reasons"]
    assert summary["sleep"] is None and summary["workouts"] == []
    assert summary["metrics"]["hr_avg"]["value"] is not None


def test_default_capabilities_follow_the_evidence(db: Path) -> None:
    """Gravity vectors are verified (axis-free sleep works); RR continuity is not (§1.3)."""
    conn = connect(db)
    summary = pipeline.compute_day(conn, date(2024, 3, 5), now=NOW).summary
    metrics = summary["metrics"]
    assert 450 <= metrics["total_sleep_time"]["value"] <= 490
    assert metrics["resting_hr_sleep"]["value"] == pytest.approx(53, abs=1.5)
    for metric_id in ("rmssd", "ln_rmssd", "respiratory_rate_sleep"):
        metric = metrics[metric_id]
        assert metric["quality"] == "low" and metric["evidence"] == "validated_elsewhere"
        assert metric["reasons"][0]["code"] == "validated_external_5_0"
    assert metrics["rmssd"]["value"] == pytest.approx(48)
    assert metrics["ln_rmssd"]["value"] == pytest.approx(np.log(48))
    assert metrics["rr_coverage_pct"]["value"] is not None
    assert metrics["readiness_score"]["value"] is None  # fewer than 5 prior nights


def test_recompute_is_incremental(db: Path) -> None:
    conn = connect(db)
    assert pipeline.recompute(conn, now=NOW) == ["2024-03-04", "2024-03-05"]
    assert pipeline.recompute(conn, now=NOW) == []
    add_seconds(conn, at("2024-03-06", "09:00"), at("2024-03-06", "09:02"))
    assert pipeline.recompute(conn, now=NOW) == ["2024-03-05", "2024-03-06"]
    assert pipeline.recompute(conn, "all", now=NOW) == ["2024-03-04", "2024-03-05", "2024-03-06"]


def test_partial_day_statistics_are_labelled_as_observed_portion(tmp_path: Path) -> None:
    conn = connect(tmp_path / "part.db")
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "10:00"), at("2024-03-04", "10:02"))
    metric = pipeline.compute_day(conn, date(2024, 3, 4), now=NOW).summary["metrics"]["hr_avg"]
    assert metric["quality"] == "low"
    assert [r["code"] for r in metric["reasons"]] == ["observed_portion"]


def test_quiet_night_hours_are_not_waking_rest_when_sleep_detection_cannot_run(
    tmp_path: Path,
) -> None:
    """§3.1: 'outside all sleep candidates' is unknown where the detector could not run."""
    conn = connect(tmp_path / "night.db")
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "00:30"), at("2024-03-04", "03:30"), hr=55, moving=False)
    summary = pipeline.compute_day(conn, date(2024, 3, 4), now=NOW).summary
    metric = summary["metrics"]["resting_hr_daytime"]
    assert metric["value"] is None and metric["quality"] == "insufficient"


def test_night_only_wear_gets_a_partial_day_window_and_stage_estimate(tmp_path: Path) -> None:
    """§6.1 partial-day mode plus §6.6: a first night worn ~10 h still yields a window."""
    conn = connect(tmp_path / "first-night.db")
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "21:00"), at("2024-03-04", "22:30"))
    add_seconds(conn, at("2024-03-04", "22:30"), at("2024-03-05", "06:30"), hr=52, moving=False)
    add_seconds(conn, at("2024-03-05", "06:30"), at("2024-03-05", "07:30"))
    night = pipeline.compute_day(conn, date(2024, 3, 5), now=NOW).night
    window = night["window"]
    assert window is not None
    assert abs(window["onset_ts"] - at("2024-03-04", "22:30")) <= 600
    assert abs(window["final_awakening_ts"] - at("2024-03-05", "06:30")) <= 600
    assert "partial_day_interval" in night["flags"]
    assert any(text.startswith("Partial-day mode") for text in night["limitations"])
    assert night["experimental"] is True and night["validation"] is not None
    assert night["stages_supported"]
    assert night["epochs"]["step_s"] == 30
    assert "No sleep stages are computed (no validated staging model)." not in night["limitations"]
    assert not any(
        text.startswith("No sleep stages are estimated") for text in night["limitations"]
    )
    conn.close()


def test_partial_night_stages_wait_for_the_interval_to_end(tmp_path: Path) -> None:
    conn = connect(tmp_path / "pending.db")
    set_profile(conn)
    add_seconds(conn, at("2024-03-04", "21:00"), at("2024-03-04", "22:30"))
    add_seconds(conn, at("2024-03-04", "22:30"), at("2024-03-05", "06:30"), hr=52, moving=False)
    add_seconds(conn, at("2024-03-05", "06:30"), at("2024-03-05", "07:30"))
    night = pipeline.compute_day(conn, date(2024, 3, 5), now=at("2024-03-05", "08:00")).night
    assert night["window"] is not None and not night["stages_supported"]
    assert any(
        text.startswith("No sleep stages are estimated yet") for text in night["limitations"]
    )
    conn.close()
