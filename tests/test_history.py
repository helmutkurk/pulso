"""Long-term analysis: statistics, gates, ranges and the API on an invented multi-year DB."""

import csv
import io
import json
import random
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from pulso import pipeline
from pulso.analytics import longterm
from pulso.analytics.catalog import DAILY_IDS
from pulso.api import create_app, history, queries
from pulso.store import connect
from tests.test_api import SCHEMAS, check

TZ = ZoneInfo("Europe/Berlin")
TODAY = date(2024, 6, 14)
NOW = int(datetime(2024, 6, 14, 18, tzinfo=TZ).timestamp())
DAYS = 3 * 365


def day(i: int) -> date:
    return date(2024, 1, 1) + timedelta(days=i)


def series(values: list[float]) -> dict[date, float]:
    return {day(i): v for i, v in enumerate(values)}


def test_summary_quartiles_and_best() -> None:
    out = longterm.summarise(series([1, 2, 3, 4, 5, 6, 7, 8]), day(0), day(9), "lower")
    assert (out["n"], out["median"], out["q1"], out["q3"]) == (8, 4.5, 2.75, 6.25)
    assert out["coverage_pct"] == 80
    assert (out["best"], out["best_date"]) == (1, "2024-01-01")
    assert longterm.summarise({}, day(0), day(6), None)["median"] is None
    assert longterm.summarise(series([1, 2, 3]), day(0), day(2), None)["q1"] is None


def test_mann_whitney_and_gates() -> None:
    p, delta = longterm.mann_whitney(list(range(11, 21)), list(range(1, 11)))
    assert delta == 1 and p == pytest.approx(0.000183, abs=1e-6)
    assert longterm.mann_whitney([5.0] * 9, [5.0] * 9) == (1.0, 0.0)
    few = longterm.compare([1, 2], [1, 2, 3])
    assert few["delta_median"] is None and few["unavailable"]
    untested = longterm.compare([1, 2, 3], [4, 5, 6])
    assert untested["cliffs_delta"] == -1 and untested["p"] is None
    assert longterm.compare(list(range(8)), list(range(8)))["p"] == 1.0


def test_benjamini_hochberg() -> None:
    assert longterm.benjamini_hochberg([0.01, 0.04, 0.03, 0.005]) == pytest.approx(
        [0.02, 0.04, 0.04, 0.02]
    )
    assert longterm.benjamini_hochberg([]) == []


def test_trend_and_change_point() -> None:
    line = longterm.trend_block(series([2 + 0.5 * i for i in range(30)]))
    assert line["slope_per_30d"] == 15 and line["start_value"] == 2 and line["tau"] == 1
    assert line["text"].startswith("Rising")
    flat = longterm.trend_block(series([5.0] * 30))
    assert flat["p"] == 1.0 and flat["text"].startswith("No consistent")
    assert longterm.trend_block(series([1.0] * 13))["unavailable"]
    step = longterm.change_block(series([50.0] * 15 + [60.0] * 15))
    assert (step["date"], step["median_before"], step["median_after"]) == ("2024-01-16", 50, 60)
    assert longterm.change_block(series([50.0] * 19))["unavailable"]
    assert longterm.change_block(series([50.0] * 30))["date"] is None


def test_social_jetlag() -> None:
    mid = {day(i): 240.0 if day(i).weekday() >= 5 else 180.0 for i in range(14)}
    assert longterm.sleep_timing(mid, mid, mid)["social_jetlag_min"] == 60
    short = {d: v for d, v in mid.items() if d < day(7)}
    assert longterm.sleep_timing(short, short, short)["unavailable"]


def test_associations_lag_and_gate() -> None:
    x = series([float(i) for i in range(30)])
    y = {d + timedelta(days=1): v**2 for d, v in x.items()}
    names = {"a": "A", "b": "B"}
    (hit,) = longterm.associations({"a": x, "b": y}, [longterm.Pair("a", "b", 1)], names)
    assert hit["rho"] == 1 and hit["n"] == 30 and hit["significant"]
    (none,) = longterm.associations({"a": x}, [longterm.Pair("a", "b", 1)], names)
    assert none["rho"] is None and "20" in none["unavailable"]


def stored_day(current: date, rng: random.Random, age: int) -> dict[str, object]:
    """A stored summary of about the real size; resting HR drifts up, wear is sometimes short."""
    midnight = int(datetime(current.year, current.month, current.day, tzinfo=TZ).timestamp())
    free = current.weekday() >= 5
    start = midnight + (1800 if free else -1800) + rng.randrange(-600, 600)
    end = start + 7 * 3600
    filler = {"reasons": [], "quality": "ok", "explain": "x" * 300}
    metrics: dict[str, dict[str, object]] = {key: {**filler, "value": None} for key in DAILY_IDS}
    values = {
        "resting_hr_sleep": 50 + (DAYS - age) / 100 + rng.random(),
        "total_sleep_time": 400 + rng.random() * 60,
        "daily_strain": rng.random() * 18,
        "mvpa_minutes": rng.random() * 60,
        "wear_minutes": 300 if age % 10 == 1 else 1300,
        "hr_coverage_pct": 90,
    }
    for key, value in values.items():
        metrics[key]["value"] = value
    metrics["sleep_midpoint"] = {
        **filler,
        "value": ((start + end) / 2 - midnight) / 60 % 1440,
        "start_ts": start,
        "end_ts": end,
    }
    return {"has_data": True, "end_ts": midnight + 86400, "metrics": metrics}


@pytest.fixture(scope="module")
def database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("history") / "years.db"
    conn = connect(path)
    conn.execute("UPDATE profile SET timezone = 'Europe/Berlin' WHERE id = 1")
    rng = random.Random(1)
    conn.execute("BEGIN")
    for age in range(DAYS):
        current = TODAY - timedelta(days=age)
        conn.execute(
            "INSERT INTO daily_metrics (date, family, metrics, quality, computed_at)"
            " VALUES (?, 'day', ?, '{}', 0)",
            (current.isoformat(), json.dumps(stored_day(current, rng, age))),
        )
    conn.execute("COMMIT")
    conn.close()
    return path


@pytest.fixture
def client(database: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(queries.time, "time", lambda: NOW)
    return TestClient(create_app(database), base_url="http://127.0.0.1")


def get(client: TestClient, url: str, schema: str) -> dict:
    response = client.get(url)
    assert response.status_code == 200, response.text
    body = response.json()
    check(body, SCHEMAS[schema])
    return body


@pytest.mark.parametrize(
    ("period", "days", "last_year"),
    [("7d", 7, True), ("30d", 30, True), ("90d", 90, True), ("1y", 366, True)],
)
def test_periods(client: TestClient, period: str, days: int, last_year: bool) -> None:
    body = get(client, f"/api/history?period={period}", "HistoryOverview")
    assert body["days_total"] == days == body["days_with_data"]
    assert (body["last_year_range"] is not None) is last_year
    metrics = {m["id"]: m for m in body["metrics"]}
    assert metrics["rmssd"]["n"] == 0 and metrics["rmssd"]["previous"]["unavailable"]
    assert metrics["resting_hr_sleep"]["n"] == days
    # Short-wear and the unfinished day are dropped from totals only.
    assert metrics["mvpa_minutes"]["n"] + metrics["mvpa_minutes"]["excluded_days"] == days
    assert metrics["mvpa_minutes"]["excluded_days"] >= 1


def test_all_and_custom(client: TestClient) -> None:
    everything = get(client, "/api/history?period=all", "HistoryOverview")
    assert everything["days_total"] == DAYS and everything["previous_range"] is None
    custom = get(
        client, "/api/history?period=custom&from=2024-02-29&to=2024-03-09", "HistoryOverview"
    )
    assert custom["previous_range"] == {"from": "2024-02-19", "to": "2024-02-28"}
    assert custom["last_year_range"]["from"] == "2023-02-28"


@pytest.mark.parametrize(
    "query",
    [
        "period=5d",
        "period=custom",
        "period=custom&from=2024-03-02&to=2024-03-01",
        "period=7d&to=2030-01-01",
        "period=7d&to=junk",
        "period=7d&to=20240601",
        "period=custom&from=0001-01-01",
    ],
)
def test_bad_ranges(client: TestClient, query: str) -> None:
    assert client.get(f"/api/history?{query}").status_code == 422


def test_detail_patterns_reports(client: TestClient) -> None:
    detail = get(client, "/api/history/metrics/resting_hr_sleep?period=1y", "HistoryDetail")
    assert detail["trend"]["slope_per_30d"] == pytest.approx(0.3, abs=0.05)
    assert len(detail["points"]) == 366 and sum(b["count"] for b in detail["histogram"]) == 366
    patterns = get(client, "/api/history/patterns?period=all", "HistoryPatterns")
    assert patterns["sleep_timing"]["social_jetlag_min"] == pytest.approx(60, abs=10)
    assert {a["y_id"] for a in patterns["associations"] if a["q"] is not None}
    week = get(client, "/api/reports/week", "HistoryOverview")
    assert (week["from"], week["to"]) == ("2024-06-03", "2024-06-09")
    month = get(client, "/api/reports/month?date=2024-03-15", "HistoryOverview")
    assert (month["from"], month["to"]) == ("2024-03-01", "2024-03-31")
    assert month["previous_range"] == {"from": "2024-02-01", "to": "2024-02-29"}
    assert month["last_year_range"] == {"from": "2023-03-01", "to": "2023-03-31"}
    assert client.get("/api/reports/decade").status_code == 404
    assert client.get("/api/history/metrics/nope").status_code == 404
    assert client.get("/api/history/metrics/unusual_pattern_flag").status_code == 422


def test_export(client: TestClient) -> None:
    response = client.get("/api/history/export.csv?period=30d")
    assert "attachment" in response.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 30 and rows[0]["rmssd"] == "" and float(rows[0]["mvpa_minutes"]) >= 0
    assert all(row["mvpa_minutes"] for row in rows)  # stored values, no wear gate
    body = client.get("/api/history/export.json?period=30d").json()
    assert len(body["days"]) == 30 and body["days"][-1]["date"] == TODAY.isoformat()


def test_stale_rows_are_counted(tmp_path: Path) -> None:
    conn = connect(tmp_path / "stale.db")
    conn.execute(
        "INSERT INTO daily_metrics (date, family, metrics, quality, computed_at)"
        " VALUES ('2024-06-13', 'day', ?, '{}', 0)",
        (json.dumps({"has_data": True, "end_ts": 0, "metrics": {}}),),
    )
    ctx = queries.Context(conn, pipeline.Capabilities(), now=NOW)
    assert history.overview(ctx, history.resolve(ctx, "7d", None, None))["stale_days"] == 1
    conn.close()


@pytest.mark.parametrize(
    "url",
    [
        "/api/history?period=custom&from=2022-06-15",
        "/api/history/patterns?period=custom&from=2022-06-15",
        "/api/history/metrics/resting_hr_sleep?period=custom&from=2022-06-15",
    ],
)
def test_two_year_period_is_fast(database: Path, url: str) -> None:
    # Time the full query/read model, excluding ASGI thread and process startup.
    conn = connect(database)
    try:
        ctx = queries.Context(conn, pipeline.Capabilities(), now=NOW)
        rng = history.resolve(ctx, "custom", "2022-06-15", None)
        started = time.perf_counter()
        if "/patterns" in url:
            result = history.patterns(ctx, rng)
        elif "/metrics/" in url:
            result = history.metric_detail(ctx, "resting_hr_sleep", rng)
        else:
            result = history.overview(ctx, rng)
        elapsed = time.perf_counter() - started
        assert result["from"] == "2022-06-15"
        assert elapsed < 0.5
    finally:
        conn.close()


def test_clock_medians_cross_noon() -> None:
    unwrapped = longterm.unwrap_clock(series([719, -719, 718, -718]))
    summary = longterm.summarise(unwrapped, day(0), day(3), None)
    assert abs(summary["median"]) == pytest.approx(720)
    assert summary["max"] - summary["min"] == pytest.approx(4)
    midpoint = {day(i): (719.0 if i % 2 else -719.0) for i in range(28)}
    timing = longterm.sleep_timing(midpoint, midpoint, midpoint)
    assert abs(timing["weekday"]["midpoint_min"]) == pytest.approx(720)
    assert timing["social_jetlag_min"] == pytest.approx(0)
    midpoint = {day(i): (710.0 if day(i).weekday() < 5 else -710.0) for i in range(28)}
    assert longterm.sleep_timing(midpoint, midpoint, midpoint)["social_jetlag_min"] == 20


def test_rank_statistics_match_scipy_with_ties() -> None:
    from scipy import stats

    a = [1, 1, 2, 3, 5, 8, 8, 13]
    b = [2, 3, 3, 4, 6, 9, 9, 14]
    p, delta = longterm.mann_whitney(a, b)
    reference = stats.mannwhitneyu(a, b, alternative="two-sided", method="asymptotic")
    assert p == pytest.approx(reference.pvalue)
    assert delta == pytest.approx(2 * reference.statistic / (len(a) * len(b)) - 1)
    irregular = {day(i * 2): float(i // 3) for i in range(30)}
    fit = longterm.theil_sen_mann_kendall(irregular)
    expected = stats.theilslopes(list(irregular.values()), [i * 2 for i in range(30)])
    assert fit.slope_per_day == pytest.approx(expected.slope)
    assert fit.tau == pytest.approx(stats.kendalltau(range(30), list(irregular.values())).statistic)
    assert longterm.spearman([1.0] * 20, list(range(20))) is None
    assert longterm.histogram([5.0] * 20) == [{"lo": 5.0, "hi": 5.0, "count": 20}]


def test_detail_comparison_matches_overview(client: TestClient) -> None:
    overview = client.get("/api/history?period=90d").json()
    detail = client.get("/api/history/metrics/resting_hr_sleep?period=90d").json()
    expected = next(m for m in overview["metrics"] if m["id"] == "resting_hr_sleep")
    assert detail["metric"] == expected
    assert sum(expected["quality_counts"].values()) == expected["n"]


def test_missing_values_keep_reasons_and_bad_values_are_absent(tmp_path: Path) -> None:
    conn = connect(tmp_path / "reasons.db")
    body = stored_day(TODAY - timedelta(days=1), random.Random(1), 1)
    metrics = body["metrics"]
    assert isinstance(metrics, dict)
    metrics["rmssd"] = {
        "value": None,
        "quality": "unsupported",
        "reasons": [{"text": "Beat timing is unverified."}],
    }
    metrics["resting_hr_sleep"]["value"] = "invalid"
    conn.execute(
        "INSERT INTO daily_metrics(date, family, metrics, quality, computed_at)"
        " VALUES (?, 'day', ?, '{}', 0)",
        ((TODAY - timedelta(days=1)).isoformat(), json.dumps(body)),
    )
    ctx = queries.Context(conn, pipeline.Capabilities(), now=NOW)
    out = history.overview(ctx, history.resolve(ctx, "7d", None, None))
    entries = {m["id"]: m for m in out["metrics"]}
    assert entries["rmssd"]["unavailable_reasons"] == ["Beat timing is unverified."]
    assert entries["resting_hr_sleep"]["n"] == 0
    conn.close()


def test_history_never_reads_raw_samples(database: Path) -> None:
    import sqlite3

    conn = connect(database)
    ctx = queries.Context(conn, pipeline.Capabilities(), now=NOW)

    def authorise(action: int, table: str, _column: str, _db: str, _trigger: str) -> int:
        if action == sqlite3.SQLITE_READ and table in {"hr_1hz", "rr", "motion_1hz", "raw_frames"}:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    conn.set_authorizer(authorise)
    rng = history.resolve(ctx, "all", None, None)
    assert history.overview(ctx, rng)["days_with_data"] == DAYS
    assert history.metric_detail(ctx, "resting_hr_sleep", rng)["points"]
    assert history.patterns(ctx, rng)["associations"]
    conn.close()
