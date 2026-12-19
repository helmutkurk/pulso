"""WHOOP-comparable estimates through the daily pipeline (synthetic database only)."""

import math
import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from pulso import pipeline
from pulso.analytics import whoop_scores
from pulso.store import activity_labels, connect
from tests import synth_db
from tests.synth_db import at

NOW = at("2024-03-07", "12:00")
VERIFIED = pipeline.Capabilities(axes_verified=True, rr_order_verified=True)
DAY = date(2024, 3, 5)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("whoop") / "two.db"
    synth_db.build(path)
    return path


@pytest.fixture
def db(built: Path, tmp_path: Path) -> Iterator[Path]:
    copy = Path(shutil.copy(built, tmp_path / "copy.db"))
    yield copy
    for leftover in tmp_path.glob("copy.db*"):
        leftover.unlink()


def metrics(path: Path, now: int = NOW) -> dict[str, dict[str, object]]:
    conn = connect(path)
    pipeline.recompute(conn, capabilities=VERIFIED, now=now)
    return pipeline.compute_day(conn, DAY, capabilities=VERIFIED, now=now).summary["metrics"]


def test_day_strain_matches_the_model_and_a_finished_day_is_not_provisional(db: Path) -> None:
    m = metrics(db)["day_strain_estimate"]
    load = 30 * math.exp(0.065 * (151 - 100))  # 30 minutes at 151 bpm
    assert m["value"] == pytest.approx(0.78115 * load**0.40855, abs=0.01)
    assert m["quality"] == "low" and m["evidence"] == "experimental"
    codes = [r["code"] for r in m["reasons"]]  # type: ignore[attr-defined]
    assert codes[0] == "whoop_approx_strain" and "day_in_progress" not in codes


def test_strain_so_far_today_is_flagged_day_in_progress(db: Path) -> None:
    m = metrics(db, now=at("2024-03-05", "17:20"))["day_strain_estimate"]
    assert m["value"] is not None and m["value"] > 0
    assert "day_in_progress" in [r["code"] for r in m["reasons"]]  # type: ignore[attr-defined]
    assert metrics(db, now=at("2024-03-05", "17:20"))["daily_strain"]["value"] is None


def test_first_night_has_fallbacks_and_a_calibrating_recovery(db: Path) -> None:
    m = metrics(db)
    need = m["sleep_need_estimate"]
    assert need["value"] == pytest.approx(480.0)  # target, no debt chain, no strain need yet
    assert {"debt_chain_start", "baseline_is_sleep_target", "strain_need_unavailable"} <= {
        r["code"]
        for r in need["reasons"]  # type: ignore[attr-defined]
    }
    tst = m["total_sleep_time"]["value"]
    assert tst
    sp = m["sleep_performance_estimate"]["value"]
    assert sp == pytest.approx(94.81929 - 4.67893 * (tst / 480.0) ** -2.8839, abs=1e-6)  # type: ignore[operator]
    recovery = m["recovery_estimate"]
    assert recovery["value"] is None and recovery["value_text"] == "calibrating"
    assert "recovery_calibrating" in [r["code"] for r in recovery["reasons"]]  # type: ignore[attr-defined]


def test_user_session_absorbs_the_automatic_bout_once(db: Path) -> None:
    before = metrics(db)
    conn = connect(db)
    activity_labels.save(
        conn, DAY.isoformat(), "user-golf", at("2024-03-05", "16:50"), at("2024-03-05", "17:40"),
        "Golf", True, "user",
    )  # fmt: skip
    summary = pipeline.compute_day(conn, DAY, capabilities=VERIFIED, now=NOW).summary
    assert len(summary["workouts"]) == 1
    workout = summary["workouts"][0]
    assert workout["origin"] == "user" and workout["duration_min"] == pytest.approx(50)
    assert workout["zone_minutes"]["zone_3"] > 25  # 151 bpm is 70-80 % of reserve (rest 50)
    # The day's load is that one session's load: neither listed nor loaded twice.
    assert summary["metrics"]["trimp_integrated"]["value"] == pytest.approx(
        workout["trimp_integrated"], abs=0.1
    )
    assert before["trimp_integrated"]["value"] != summary["metrics"]["trimp_integrated"]["value"]
    assert summary["hr_zones"]["scheme"] == "hrr_40_60_70_80_90"
    assert summary["hr_zones"]["boundaries_bpm"][0] == pytest.approx(
        50 + 0.4 * (summary["hr_zones"]["hrmax"] - 50), abs=0.1
    )


def test_recovery_scores_after_three_calibration_nights() -> None:
    nights = [whoop_scores.EarlierNight(55.0 + i, 54.0, 85.0) for i in range(3)]
    value = whoop_scores.recovery_estimate(nights, 60.0, 54.0, 85.0).value
    assert value is not None and 0 < value < 100
