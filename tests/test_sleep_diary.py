"""Sleep diary migration, HTTP validation and a synthetic pipeline worked night."""

import sqlite3
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from pulso import pipeline
from pulso.analytics import sleep
from pulso.api.queries import Context, bedtime_plan
from pulso.api.sleep_diary import save
from pulso.store import connect, journal
from pulso.store.db import migrate
from pulso.store.migrations import MIGRATIONS
from tests.synth_db import at, set_profile
from tests.test_api import make_client


def test_upgrade_preserves_journal(tmp_path: Path) -> None:
    conn = sqlite3.connect(tmp_path / "upgrade.db", isolation_level=None)
    for migration in MIGRATIONS[:10]:
        conn.executescript(migration)
    conn.execute("PRAGMA user_version=10")
    journal.add(conn, "Walk")
    migrate(conn)
    assert journal.habits(conn, "2024-03-05")[0]["name"] == "Walk"
    journal.save_sleep_diary(conn, "2024-03-05", 100, 200)
    assert journal.sleep_diary(conn, "2024-03-05") == (100, 200)
    with pytest.raises(sqlite3.IntegrityError):
        journal.save_sleep_diary(conn, "2024-03-05", 200, 100)
    conn.close()


def test_api_validation_and_persistence(tmp_path: Path) -> None:
    path = tmp_path / "diary.db"
    conn = connect(path)
    set_profile(conn)
    conn.close()
    url = "/api/journal/2024-03-05/sleep-diary"
    bed, rise = at("2024-03-04", "23:00"), at("2024-03-05", "07:00")
    with make_client(path) as client:
        assert client.get(url).json()["bed_ts"] is None
        for body in (
            {"bed_ts": bed, "rise_ts": bed},
            {"bed_ts": rise, "rise_ts": bed},
            {"bed_ts": bed - 13 * 3600, "rise_ts": rise},
            {"bed_ts": True, "rise_ts": rise},
            {"bed_ts": "23:00", "rise_ts": rise},
            {"bed_ts": bed, "rise_ts": rise + 86400},
            {"bed_ts": bed, "rise_ts": rise, "extra": 1},
        ):
            assert client.put(url, json=body).status_code == 422
        response = client.put(url, json={"bed_ts": bed, "rise_ts": rise})
        assert response.status_code == 200, response.text
        assert response.json()["time_in_bed_min"] == 480
        assert response.json()["warnings"][0]["code"] == "no_main_candidate"
        assert response.json()["sleep_efficiency"]["value"] is None
    with make_client(path) as client:
        assert client.get(url).json()["bed_ts"] == bed
        assert client.put(url, json={"bed_ts": bed, "rise_ts": None}).status_code == 200
        assert client.put(url, json={"bed_ts": None, "rise_ts": None}).status_code == 200
        assert client.get(url).json()["bed_ts"] is None
        client.put(url, json={"bed_ts": bed, "rise_ts": rise})
        client.request("DELETE", "/api/data", json={"confirm": "DELETE"})
        assert client.get(url).json()["bed_ts"] is None


def test_pipeline_worked_night_and_plan(tmp_path: Path) -> None:
    from tests import synth_db

    path = tmp_path / "worked.db"
    synth_db.build(path)
    conn = connect(path)
    caps = pipeline.Capabilities(axes_verified=True, rr_order_verified=True)
    ctx = Context(conn, caps, at("2024-03-07", "12:00"))
    day = date(2024, 3, 5)
    baseline = pipeline.compute_day(conn, day, capabilities=caps, now=ctx.now)
    onset = baseline.summary["sleep"]["onset_ts"]
    final = baseline.summary["sleep"]["final_awakening_ts"]
    bed, rise = onset - 20 * 60, final + 10 * 60
    result = save(ctx, day, bed, rise)
    assert result["sleep_onset_latency"]["value"] == 20
    assert result["sleep_efficiency"]["value"] == pytest.approx(
        100 * baseline.summary["metrics"]["total_sleep_time"]["value"] / ((rise - bed) / 60)
    )
    assert result["time_in_bed_min"] == (rise - bed) / 60
    assert result["warnings"] == []
    assert bedtime_plan(ctx, day)["latency_nights"] == 1
    conflict = save(ctx, day, onset + 3600, rise)
    assert conflict["sleep_onset_latency"]["value"] is None
    assert conflict["sleep_efficiency"]["value"] is None
    assert conflict["warnings"][0]["code"] == "diary_does_not_enclose_sleep"
    outside = save(ctx, day, final + 3600, final + 7200)
    assert outside["warnings"][0]["code"] == "diary_no_overlap"
    cleared = save(ctx, day, None, None)
    assert cleared["sleep_onset_latency"]["reasons"][0]["code"] == "bed_time_not_supplied"
    conn.close()


def test_clipped_observations_do_not_inflate_efficiency() -> None:
    labels = np.full(420, sleep.SLEEP, dtype=np.int8)
    result = sleep.account_sleep(labels, 3600, (3600, 28800), bed_s=0, rise_s=28800)
    assert result.sleep_efficiency.value is None
    assert result.sleep_onset_latency.value is None


def test_efficiency_uses_main_night_tst_with_second_precision_boundaries() -> None:
    # Other sleep in the wider diary interval must not change main-night TST.
    labels = np.array(
        [sleep.SLEEP] * 30 + [sleep.WAKE] * 30 + [sleep.SLEEP] * 420 + [sleep.WAKE] * 60,
        dtype=np.int8,
    )
    result = sleep.account_sleep(labels, 0, (3600, 28800), bed_s=30, rise_s=30030)
    assert result.total_sleep_time.value == 420
    assert result.sleep_onset_latency.value == 59.5
    assert result.sleep_efficiency.value == pytest.approx(84)
    assert result.sleep_efficiency.extra["time_in_bed_min"] == 500
