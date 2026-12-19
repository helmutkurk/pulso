"""Synthetic-only PU5 decoder, storage migration, aggregation and baseline tests."""

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from pulso import pipeline
from pulso.analytics import quality, sleep, temperature
from pulso.protocol import decode, parse_frame
from pulso.protocol.records import HistoricalV18
from pulso.store import connect, get_or_create_device, ingest_frame
from pulso.store.db import migrate
from pulso.store.migrations import MIGRATIONS
from tests import synth


@pytest.mark.parametrize("word, expected", [(3400, 34.0), (0, None), (0xEC78, None)])
def test_raw_word_roundtrip(tmp_path: Path, word: int, expected: float | None) -> None:
    conn = connect(tmp_path / "thermal.db")
    dev = get_or_create_device(conn, "synthetic")
    frame = parse_frame(synth.v18(skin_raw=word))
    rec = decode(frame)
    assert isinstance(rec, HistoricalV18)
    assert rec.skin_temp_raw == word
    assert rec.skin_temp_c == expected
    ingest_frame(conn, dev, frame, 0)
    row = conn.execute("SELECT skin_temp_raw, skin_temp_c FROM motion_1hz").fetchone()
    assert tuple(row) == (word, expected)
    conn.close()


def test_upgrade_backfills_original_words() -> None:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    for sql in MIGRATIONS[:4]:
        conn.executescript(sql)
    conn.execute("PRAGMA user_version = 4")
    conn.execute("INSERT INTO devices(id, label) VALUES (1, 'synthetic')")
    for i, word in enumerate([3400, 0, 0xEC78]):
        unix = synth.UNIX + i
        conn.execute(
            "INSERT INTO raw_frames(device_id,recv_ms,packet_type,unix,hex) VALUES(1,0,47,?,?)",
            (unix, synth.v18(unix=unix, skin_raw=word).hex()),
        )
        conn.execute("INSERT INTO motion_1hz(device_id,unix) VALUES(1,?)", (unix,))
    migrate(conn)
    assert conn.execute(
        "SELECT skin_temp_raw, skin_temp_c FROM motion_1hz ORDER BY unix"
    ).fetchall() == [(3400, 34.0), (0, None), (0xEC78, None)]
    migrate(conn)  # idempotent
    conn.close()


def test_migration_9_rewrites_rr_in_ms_and_backfills_spo2() -> None:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    for sql in MIGRATIONS[:8]:
        conn.executescript(sql)
    conn.execute("PRAGMA user_version = 8")
    conn.execute("INSERT INTO devices(id, label) VALUES (1, 'synthetic')")
    for i, byte in enumerate([0, 97, 160]):
        unix = synth.UNIX + i
        conn.execute(
            "INSERT INTO raw_frames(device_id,recv_ms,packet_type,unix,hex) VALUES(1,0,47,?,?)",
            (unix, synth.v18(unix=unix, spo2=byte, rr_ticks=(1024,)).hex()),
        )
        conn.execute("INSERT INTO motion_1hz(device_id,unix) VALUES(1,?)", (unix,))
        conn.execute("INSERT INTO rr VALUES(1,?,0,1024,1000.0,'history')", (unix,))
    migrate(conn)
    assert [r[0] for r in conn.execute("SELECT spo2_raw FROM motion_1hz ORDER BY unix")] == [
        0,
        97,
        160,
    ]
    assert {r[0] for r in conn.execute("SELECT rr_ms FROM rr")} == {1024.0}
    kinds = conn.execute("SELECT decoder_version, COUNT(*) FROM frame_diagnostics").fetchone()
    assert kinds == ("completeness_v2", 3)
    conn.close()


def test_nightly_worked_example_and_eligibility() -> None:
    raw = np.tile([3300.0, 3500.0], 900)
    worn = np.ones(1800, dtype=bool)
    result = temperature.nightly_index(raw, worn)
    assert result.value == 34.0
    assert result.quality == "low" and temperature.LIMIT in result.reasons
    assert temperature.EXTERNAL in result.reasons
    mean_not_median = np.concatenate([np.full(1200, 3300.0), np.full(600, 3600.0)])
    assert temperature.nightly_index(mean_not_median, worn).value == pytest.approx(34.0)
    for word in [0, 0xEC78, 499, 4501, np.nan]:
        assert temperature.nightly_index(np.full(1800, word), worn).value is None
    assert temperature.nightly_index(raw, np.zeros(1800, dtype=bool)).value is None
    assert temperature.nightly_index(raw[:1799], worn[:1799]).value is None
    sparse = np.full(3000, np.nan)
    sparse[:1800] = 3400
    assert temperature.nightly_index(sparse, np.ones(3000, dtype=bool)).value is None
    with pytest.raises(ValueError):
        temperature.nightly_index(raw, worn[:5])


def test_prior_calendar_nights_minimum_and_exclusion() -> None:
    assert temperature.nightly_deviation(34, [33, 33, 33, 34, 34, 34, 35]).value == 0
    assert temperature.nightly_deviation(35, [34] * 7).value == 1
    assert temperature.nightly_deviation(34, [33] * 6).value is None
    assert temperature.nightly_deviation(34, [33] * 7 + [None] * 14).value is None
    assert temperature.nightly_deviation(None, [33] * 14).value is None
    assert temperature.nightly_deviation(34, [np.nan] * 14).value is None


def test_pipeline_uses_sleep_window_and_stored_baseline(tmp_path: Path) -> None:
    conn = connect(tmp_path / "pipeline.db")
    dev = get_or_create_device(conn, "synthetic")
    day = date(2024, 1, 9)
    lo = pipeline.local_midnight(day, ZoneInfo("UTC"), 2)
    hi = lo + 1800
    conn.executemany(
        "INSERT INTO motion_1hz(device_id,unix,skin_temp_raw) VALUES(?,?,?)",
        [(dev, lo + i, 3500 if i % 2 else 3300) for i in range(1800)],
    )
    for back in range(1, 8):
        conn.execute(
            "INSERT INTO daily_metrics(date,family,metrics,quality,computed_at)"
            " VALUES(?,'day',?,'{}',0)",
            (
                (day - timedelta(days=back)).isoformat(),
                json.dumps({"metrics": {temperature.INDEX: {"value": 33.0}}}),
            ),
        )
    ctx = pipeline._Computer(conn, pipeline.Capabilities(True, True), hi + 1)
    signals = pipeline.Signals(
        lo,
        np.full(1800, 60.0),
        np.zeros((1800, 3)),
        np.full(1800, quality.WEAR_ON, dtype=np.int64),
        0,
    )
    ctx._nights[day] = pipeline.Night(
        signals,
        (lo, hi),
        sleep.SleepWindow((lo, hi), 30.0, day.isoformat(), (), None, "low", ()),
        None,
    )
    out = pipeline._Day(ctx, day)
    out.thermal()
    assert out.metrics[temperature.INDEX]["value"] == 34.0
    assert out.metrics[temperature.INDEX]["sample_count"] == 1800
    assert out.metrics[temperature.DEVIATION]["value"] == 1.0
    ctx.now = hi - 1
    out.thermal()
    assert out.metrics[temperature.INDEX]["value"] is None
    conn.close()
