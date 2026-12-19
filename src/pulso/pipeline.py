"""Daily recompute: decoded tables -> local days -> analytics -> ``daily_metrics``.

Each computed local day is stored as three rows: ``day`` (the API ``DaySummary``), ``night``
(the API ``SleepNight``) and ``context`` (minute series that later days need). Days are
computed in date order because baselines read the stored results of earlier days. Sleep is
assigned to the wake-up date (the noon-to-noon interval that ends on that date).
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from datetime import time as clock_time
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np
from numpy.typing import NDArray

from pulso.analytics import (
    activity,
    baseline,
    circadian,
    energy,
    fitness,
    heart,
    history_rr,
    hrv,
    load,
    quality,
    recovery,
    respiration,
    sleep,
    sleep_stages,
    stress,
    temperature,
    whoop_scores,
)
from pulso.analytics._signal import clean_hr, minute_orientation_activity, orientation_vectors
from pulso.analytics.catalog import CATALOGUE, DAILY_IDS, METHOD_VERSION
from pulso.store import activity_labels, journal

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
Json = dict[str, Any]

EARLIEST_UNIX = 1_420_070_400  # 2015-01-01; older timestamps are unset strap clocks
WRIST_ON, WRIST_OFF = 9, 10
PAD_S = 300
GRAVITY_UNVERIFIED = "gravity_semantics_unknown"

_REASON_TEXT = {
    "diary_no_overlap": "Saved times do not overlap detected sleep. Check the dates and times.",
    "diary_does_not_enclose_sleep": "The bed/rise interval does not contain detected sleep; "
    "review your diary times.",
    "bed_after_sleep_onset": "Bed time is after detected sleep onset; review your diary time.",
    "bed_time_not_supplied": "Enter lights-out time in Bed / rise to estimate onset latency.",
    "diary_bed_and_rise_time_not_supplied": "Enter both bed and rise times "
    "to estimate sleep efficiency.",
    "bed_interval_labels_incomplete": "The bed interval is not fully covered "
    "by sleep/wake observations.",
    "unknown_minutes_before_onset": "Missing observations between bed time and detected onset "
    "prevent a latency estimate.",
    GRAVITY_UNVERIFIED: "This strap's motion vector is not verified to be a gravity estimate "
    "in g, so sleep and movement cannot be estimated.",
    "rr_order_or_timing_unverified": "No beat-to-beat data with verified timing is available "
    "for this interval.",
    history_rr.EXTERNAL: "Method validated externally on one WHOOP 5.0 owner over 31 nights "
    "against WHOOP's own values (LeonardSEO wearable5.0): HRV 1.69 ms (r 0.91), respiratory "
    "rate 0.17/min (r 0.86), SpO2 0.72 % (r 0.81), skin temperature 0.10 °C (r 0.89). "
    "One person, not a clinical validation.",
    "pulso_extension_not_externally_validated": "Computed on the same windows as the validated "
    "RMSSD, but this statistic itself was not compared with a reference.",
    "fewer_than_6_hrv_windows": "Needs at least six 5-minute sleep windows with 10 or more "
    "clean successive beat differences.",
    "fewer_than_10_breathing_windows": "Needs at least ten 1-minute sleep windows with enough "
    "clean beats to find a breathing rhythm.",
    "no_spo2_window": "The strap reported no oxygen measurement window during this sleep.",
    "no_valid_spo2_window": "The strap's oxygen windows held only status codes, no reading.",
    "no_eligible_sleep_episode": "Needs a detected main sleep window.",
    "history_rr_filter": "Share of beat intervals kept by the 300-2000 ms range and 200 ms "
    "step filter; describes data completeness only.",
    "birth_date_missing": "Add your birth date in Settings to compute this.",
    "age_missing": "Add your birth date in Settings to compute this.",
    "sex_coefficients_missing": "Choose a coefficient set (sex) in Settings to compute this.",
    "body_size_missing": "Add your height and weight in Settings to compute this.",
    "hr_references_missing": "Needs a maximum and a resting heart rate; set them in Settings "
    "or wear the strap for more days.",
    heart.REST_FROM_SLEEP: "Resting heart rate taken from sleep because fewer than 3 daytime "
    "days exist yet; intensity may be slightly overstated.",
    temperature.LIMIT: "Skin-sensor reading at the wrist, not core temperature; room "
    "temperature, strap fit and sleep boundaries affect it. Not fever detection.",
    "thermal_coverage_insufficient": "Needs 30 min and 70% worn skin-sensor coverage "
    "(5-45 °C) inside the sleep window.",
    "thermal_baseline_calibrating": "Needs 7 valid indices in prior 14 nights, excluding today.",
    "thermal_index_unavailable": "No eligible nightly thermal index is available.",
    "thermal_sleep_window_required": "Needs a completed detected main sleep window.",
    "no_data": "No data was recorded for this day.",
    "resting_hr_sleep_missing": "Needs last night's sleep resting heart rate.",
    "fewer_than_5_prior_nights": "Building your baseline: needs HRV from 5 of the previous "
    "7 nights.",
    "no_still_waking_windows": "No 5-minute waking window was still enough, worn and covered "
    "by heart rate and motion data.",
    "rr_coverage_still_low": "Too few still waking windows have usable beat-to-beat data.",
    "pulso_convention_not_biological_need": "Pulso planning convention, not measured biological "
    "need or WHOOP-equivalent; sleep classification uncertainty propagates.",
    "window_based_estimate": "Detected window is not time in bed; quiet wake can inflate "
    "efficiency. Unknown duration remains in the denominator.",
    "experimental_sleep_labels": "Consistency uses experimental sleep labels; quiet wake "
    "and missed naps can bias it.",
    "debt_not_yet_available": "Seven prior nights are not yet available; the personal sleep "
    "target is used without a debt repayment adjustment.",
    "whoop_approx_strain": "Approximation of WHOOP's score, external single-subject validation "
    "(LeonardSEO wearable5.0, one owner): out of sample, 5 of 21 cardio-only cycles within 0.3 "
    "points (mean error 0.47); all 30 cycles 7 within 0.3, mean 0.74, worst 1.77 on a muscular "
    "day. Calendar day on the strap's own heart-rate scale; strength work reads low.",
    "whoop_approx_sleep_need": "Approximation of WHOOP's score, external single-subject "
    "validation (LeonardSEO wearable5.0, one owner): chained from WHOOP's own previous need the "
    "rule was 9.3 min off on average (28 nights, 18 within 15 min). Here the baseline is your "
    "sleep target and the chain is Pulso's own, so that accuracy does not carry over.",
    "whoop_approx_sleep_performance": "Approximation of WHOOP's score, external single-subject "
    "validation (LeonardSEO wearable5.0, one owner): on WHOOP's own need 25 of 31 nights within "
    "2 points (mean 1.60); 14 of 17 frozen nights within 2, the misses all high. Pulso's own "
    "need and asleep time add error.",
    "whoop_approx_recovery": "Approximation of WHOOP's score, external single-subject validation "
    "(LeonardSEO wearable5.0, one owner): it fails on new nights. Leave-one-out 5 of 27 within "
    "3 points (mean error 7.36); on 9 unseen nights 1 was within 3 and 8 ran high. A rough, "
    "usually optimistic estimate with quality low.",
    "whoop_zone_edges": "Zones are 40/60/70/80/90 % of heart-rate reserve, the edges fitted to "
    "WHOOP's workout zones on one owner (LeonardSEO wearable5.0: 86.7-100 % of seconds in "
    "WHOOP's zone on 21 later workouts, 3.6 % of time misplaced). Resting and maximum heart "
    "rate are Pulso's own estimates.",
    "day_in_progress": "The day is not over: this is the running value of the part observed "
    "so far and will change.",
    "hr_coverage_below_80pct": "Fewer than 80 % of the expected minutes have heart rate; the "
    "value counts observed minutes only and can read low.",
    "session_strain_not_additive": "Session scores cannot be added; the model was fitted on "
    "whole days.",
    "no_heart_rate_minutes": "No minute has enough valid heart-rate seconds.",
    "baseline_is_sleep_target": "WHOOP's learned baseline is unknown; your sleep target stands "
    "in for it.",
    "baseline_default_no_adult_profile": "No adult profile: the 480 min default is used as "
    "baseline.",
    "debt_chain_start": "No earlier scored night: debt starts at zero and builds from the "
    "next nights.",
    "debt_from_earlier_night": "The previous night was not scored; debt is held from the last "
    "scored sleep.",
    "strain_need_unavailable": "The previous day has no strain estimate: no strain need added.",
    "strain_above_fit_range": "The previous day's strain is above 13.1, beyond the range the "
    "strain need was fitted on; the need can read low.",
    "sleep_need_estimate_required": "Needs the sleep need estimate.",
    "main_night_sleep_required": "Needs a measured main sleep.",
    "consistency_assumed_80": "Sleep consistency is not measured; the neutral value 80 is used, "
    "as WHOOP does before it has history.",
    "recovery_calibrating": "Calibrating: the first three nights with HRV and resting heart "
    "rate only build your baseline; no score is given.",
    "recovery_hrv_missing": "Needs last night's HRV (RMSSD).",
    "recovery_rhr_missing": "Needs last night's sleep resting heart rate.",
    "recovery_sleep_term_omitted": "No sleep performance for this or earlier nights: the sleep "
    "term is left out.",
}


_PARTIAL_DAY_TEXT = (
    "Partial-day mode: the strap was worn for less than 16 h of this noon-to-noon interval, "
    "so a fixed 5-degree threshold replaced the self-scaling one and heart rate was compared "
    "only with the worn hours. With little awake data this check is weak; quiet wake is "
    "more likely to be counted as sleep. Not validated."
)
_NO_STAGE_REASONS = {
    "no_validated_staging_model": "the evaluated stage model is missing or failed its checks",
    GRAVITY_UNVERIFIED: "the motion vector is not verified to be gravity in g",
    "completed_main_sleep_window_required": "there is no completed main sleep window",
    "invalid_stage_input_bounds": "the sleep window lies outside the recorded signals",
}


def _no_stages_text(flags: list[str], *, window_pending: bool) -> str:
    if window_pending:
        return (
            "No sleep stages are estimated yet: they are computed once this noon-to-noon "
            "interval has ended, so the sleep window can no longer change."
        )
    for flag in flags:
        if flag in _NO_STAGE_REASONS:
            return f"No sleep stages are estimated for this night: {_NO_STAGE_REASONS[flag]}."
    return (
        "No sleep stages are estimated for this night: heart-rate or motion coverage inside "
        "the sleep window is below the stage model's gates."
    )


@dataclass(frozen=True)
class Capabilities:
    """What docs/protocol.md establishes about the strap's signals (science.md §1.2-1.3).

    ``gravity_verified``: the v18 per-second vector is a gravity-dominated estimate in g
    (owner-observed norm distribution, docs/protocol.md). It enables every method built on
    the axis-free orientation change (sleep window and sleep/wake, quiet-window gates,
    exercise candidates, orientation activity, sedentary proxy, IS/IV) and the experimental
    stage estimate inside a detected sleep window (§6.6.3 g/gravity gate).
    ``axes_verified``: the axis-to-body mapping, needed only by the original z-angle; no
    Pulso default method uses it and it stays unverified.
    ``rr_order_verified``: legacy history diagnostic capability. Production HRV ignores
    this override and uses only separate live runs that pass science.md §1.4.
    """

    axes_verified: bool = False
    rr_order_verified: bool = False
    gravity_verified: bool = True


@dataclass(frozen=True)
class Profile:
    birth_date: str | None
    sex: Literal["male", "female"] | None
    height_cm: float | None
    weight_kg: float | None
    hrmax_override: int | None
    hrrest_override: int | None
    hrmax_formula: Literal["tanaka", "gulati"]
    sleep_target_min: int
    timezone: str
    units: str
    theme: str
    updated_at: int | None

    def age_on(self, day: date) -> int | None:
        if self.birth_date is None:
            return None
        born = date.fromisoformat(self.birth_date)
        return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def system_timezone() -> str:
    """IANA name of the machine's zone ($TZ, /etc/localtime), else UTC."""
    candidates = [os.environ.get("TZ", ""), os.path.realpath(Path("/etc/localtime"))]
    for value in candidates:
        name = value.removeprefix(":").split("zoneinfo/")[-1]
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError):
            continue
        return name
    return "UTC"


def load_profile(conn: sqlite3.Connection) -> Profile:
    """The stored profile; until the user saves one, the zone is the system zone."""
    row = dict(conn.execute("SELECT * FROM profile WHERE id = 1").fetchone())
    row.pop("id")
    if row["updated_at"] is None:
        row["timezone"] = system_timezone()
    return Profile(**row)


def local_midnight(day: date, tz: ZoneInfo, hour: int = 0) -> int:
    return int(datetime.combine(day, clock_time(hour), tz).timestamp())


def day_bounds(day: date, tz: ZoneInfo) -> tuple[int, int]:
    """``[start, end)`` of a local day in unix seconds: 23, 24 or 25 hours."""
    return local_midnight(day, tz), local_midnight(day + timedelta(days=1), tz)


def local_date(unix: float, tz: ZoneInfo) -> date:
    return datetime.fromtimestamp(unix, tz).date()


# ---- signal loading -----------------------------------------------------------------------


@dataclass(frozen=True)
class Signals:
    """1 Hz arrays over ``[start, start + hr.size)``; missing seconds are NaN."""

    start: int
    hr: FloatArray
    xyz: FloatArray  # (n, 3)
    state: NDArray[np.int64]  # quality.WEAR_* per second
    off_conflicts: int

    @property
    def worn(self) -> BoolArray:
        on: BoolArray = (self.state == quality.WEAR_ON) | (self.state == quality.WEAR_PROBABLE_ON)
        return on


def load_signals(
    conn: sqlite3.Connection, start: int, end: int, *, preprocess_hr: bool = True
) -> Signals:
    """Merge all devices by second; conflicting HR values make the second invalid."""
    n = end - start
    hr = np.full(n, np.nan)
    xyz = np.full((n, 3), np.nan)
    present = np.zeros(n, dtype=bool)
    for unix, value, distinct in conn.execute(
        "SELECT unix, MIN(hr), COUNT(DISTINCT hr) FROM hr_1hz"
        " WHERE unix >= ? AND unix < ? GROUP BY unix",
        (start, end),
    ):
        present[unix - start] = True
        if distinct == 1:
            hr[unix - start] = value
    for unix, value, distinct in conn.execute(
        "SELECT CAST(utc AS INTEGER), MIN(hr), COUNT(DISTINCT hr) FROM live_notifications"
        " WHERE utc >= ? AND utc < ? AND hr IS NOT NULL"
        " AND (reason IS NULL OR reason = 'rr_missing_or_zero')"
        " GROUP BY CAST(utc AS INTEGER)",
        (start, end),
    ):
        if not present[unix - start] and distinct == 1:
            hr[unix - start] = value
            present[unix - start] = True
    stage_motion_seen = np.zeros(n, dtype=bool)
    stage_motion_conflict = np.zeros(n, dtype=bool)
    for unix, gx, gy, gz in conn.execute(
        "SELECT unix, gx, gy, gz FROM motion_1hz WHERE unix >= ? AND unix < ?", (start, end)
    ):
        index = unix - start
        present[index] = True
        vector = np.array([np.nan if value is None else value for value in (gx, gy, gz)])
        if not preprocess_hr:
            if stage_motion_seen[index] and not np.array_equal(xyz[index], vector, equal_nan=True):
                stage_motion_conflict[index] = True
            stage_motion_seen[index] = True
            xyz[index] = np.nan if stage_motion_conflict[index] else vector
        elif gx is not None and gy is not None and gz is not None:
            xyz[index] = vector
    events = [
        (int(unix) - start, number == WRIST_ON)
        for unix, number in conn.execute(
            "SELECT unix, event_number FROM events WHERE event_number IN (?, ?)"
            " AND unix >= ? AND unix < ? ORDER BY unix",
            (WRIST_ON, WRIST_OFF, start, end),
        )
    ]
    cleaned = clean_hr(hr)
    state, conflicts = quality.wear_state(cleaned, events, present)
    if preprocess_hr:
        hr = cleaned
    return Signals(start, hr, xyz, state, conflicts)


def load_rr(conn: sqlite3.Connection, start: int, end: int) -> list[tuple[int, list[float]]]:
    """Stored R-R words per record second, from one device per second."""
    records: dict[int, tuple[int, list[float]]] = {}
    for unix, device, rr_ms in conn.execute(
        "SELECT unix, device_id, rr_ms FROM rr WHERE unix >= ? AND unix < ?"
        " ORDER BY unix, device_id, idx",
        (start, end),
    ):
        owner, values = records.setdefault(unix, (device, []))
        if owner == device:
            values.append(rr_ms)
    return [(unix, values) for unix, (_, values) in records.items()]


def load_live_rr(conn: sqlite3.Connection, start: int, end: int) -> hrv.RRSeries:
    """Only gated live runs; preserve exact RR-derived times and run identities.

    Select one device (most eligible intervals, ID tie break) to avoid overlapping straps.
    Overlapping sessions on that device are omitted rather than synthesizing adjacency.
    """
    rows = conn.execute(
        "SELECT r.raw_ticks, r.beat_end, r.run_id, n.device_id FROM live_rr r"
        " JOIN live_runs g ON g.id=r.run_id"
        " JOIN live_notifications n ON n.id=r.notification_id"
        " WHERE g.passed=1 AND r.provenance='live' AND r.beat_end >= ?"
        " AND r.beat_end < ? ORDER BY r.beat_end, r.run_id, n.ordinal, r.idx",
        (start - 2, end + 2),
    ).fetchall()
    counts: dict[int, int] = {}
    for row in rows:
        counts[row[3]] = counts.get(row[3], 0) + 1
    device = min(counts, key=lambda d: (-counts[d], d)) if counts else None
    bounds: dict[int, tuple[float, float]] = {}
    for ticks, beat, run, owner in rows:
        if owner == device:
            lo, hi = bounds.get(run, (beat - ticks / 1000, beat))
            bounds[run] = (min(lo, beat - ticks / 1000), max(hi, beat))
    conflict = {
        a
        for a, (lo, hi) in bounds.items()
        if any(
            a != b and lo < other_hi and hi > other_lo for b, (other_lo, other_hi) in bounds.items()
        )
    }
    selected = [r for r in rows if r[3] == device and r[2] not in conflict]
    return hrv.RRSeries(
        np.asarray([r[0] for r in selected], dtype=np.float64),
        np.asarray([r[1] - start for r in selected], dtype=np.float64),
        np.asarray([r[2] for r in selected], dtype=np.int64),
        order_verified=bool(selected),
        require_complete_run=True,
    )


def build_rr_series(records: Sequence[tuple[int, list[float]]], origin: int) -> hrv.RRSeries:
    """Cumulative beat times over uninterrupted runs (only valid with verified ordering).

    A run ends when records are more than 3 s apart; its first beat ends at the record time.
    Times that would not increase across runs are pushed to the previous beat end.
    """
    rr: list[float] = []
    ends: list[float] = []
    runs: list[int] = []
    run, previous, clock = -1, None, 0.0
    for unix, values in records:
        if previous is None or unix - previous > 3:
            run += 1
            clock = max(clock, float(unix - origin) - values[0] / 1000.0)
        previous = unix
        for value in values:
            clock += value / 1000.0
            rr.append(value)
            ends.append(clock)
            runs.append(run)
    return hrv.RRSeries(
        np.asarray(rr, dtype=np.float64),
        np.asarray(ends, dtype=np.float64),
        np.asarray(runs, dtype=np.int64),
    )


# ---- MetricValue construction --------------------------------------------------------------


def _number(value: Any) -> float | None:
    if isinstance(value, int | float | np.floating | np.integer):
        out = float(value)
        return out if math.isfinite(out) else None
    return None


def reason(code_or_text: str) -> Json:
    code = re.sub(r"[^a-z0-9]+", "_", code_or_text.lower()).strip("_") or "not_available"
    text = _REASON_TEXT.get(code) or code_or_text.replace("_", " ").strip().capitalize() + "."
    return {"code": code, "text": text}


def metric_value(
    metric_id: str,
    value: float | None,
    quality_label: str,
    reasons: Iterable[str] = (),
    *,
    window: tuple[int, int] | None = None,
    details: Mapping[str, Any] | None = None,
    sample_count: int | None = None,
    value_text: str | None = None,
) -> Json:
    """A contract ``MetricValue``: catalogue unit/evidence, quality capped, nulls explained."""
    info = CATALOGUE[metric_id]
    number = _number(value)
    codes = list(reasons)
    if number is None and value_text in (None, "unknown"):
        if quality_label in ("ok", "low"):
            quality_label = "insufficient"
        codes = codes or ["not_available"]
    elif quality_label == "ok" and info["max_quality"] == "low":
        quality_label = "low"
    extra = {k: _number(v) for k, v in (details or {}).items()}
    extra = {k: v for k, v in extra.items() if v is not None}
    return {
        "id": metric_id,
        "value": number,
        "value_text": value_text,
        "unit": info["unit"],
        "quality": quality_label,
        "evidence": info["evidence"],
        "reasons": [reason(c) for c in codes],
        "coverage_pct": None,
        "sample_count": sample_count,
        "observed_s": None,
        "start_ts": window[0] if window else None,
        "end_ts": window[1] if window else None,
        "method_version": METHOD_VERSION,
        "explain_id": metric_id,
        "components": None,
        "deviation": None,
        "details": extra or None,
        "reference": None,
    }


def _from_signal(metric_id: str, result: Any, window: tuple[int, int] | None) -> Json:
    """Adapt either analytics ``MetricResult`` flavour."""
    details = getattr(result, "details", None) or getattr(result, "extra", None)
    count = getattr(result, "n", 0)
    return metric_value(
        metric_id,
        result.value,
        result.quality,
        result.reasons,
        window=window if result.value is not None else None,
        details=details,
        sample_count=count or None,
    )


def _missing(metric_id: str, code: str, label: str = "insufficient") -> Json:
    return metric_value(metric_id, None, label, (code,))


# ---- night ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Night:
    signals: Signals
    interval: tuple[int, int]
    window: sleep.SleepWindow
    labels: sleep.SleepWakeLabels | None

    @property
    def windows(self) -> list[tuple[int, int]]:
        main = [self.window.window] if self.window.window else []
        return main + list(self.window.naps)


class _Computer:
    def __init__(self, conn: sqlite3.Connection, capabilities: Capabilities, now: int) -> None:
        self.conn = conn
        self.caps = capabilities
        self.now = now
        self.profile = load_profile(conn)
        self.tz = ZoneInfo(self.profile.timezone)
        self._nights: dict[date, Night] = {}

    def night(self, day: date) -> Night:
        if day in self._nights:
            return self._nights[day]
        interval = (
            local_midnight(day - timedelta(days=1), self.tz, 12),
            local_midnight(day, self.tz, 12),
        )
        sig = load_signals(self.conn, interval[0] - PAD_S, interval[1] + PAD_S)
        x, y, z = sig.xyz[:, 0], sig.xyz[:, 1], sig.xyz[:, 2]
        window = (
            sleep.find_sleep_window(x, y, z, sig.hr, sig.worn, sig.start, tz=self.profile.timezone)
            if self.caps.gravity_verified
            else sleep.SleepWindow(None, None, None, (), None, "unsupported", (GRAVITY_UNVERIFIED,))
        )
        if window.window and window.local_date != day.isoformat():
            window = sleep.SleepWindow(
                None, None, None, window.naps, None, "insufficient", ("no_main_candidate",)
            )
        labels = None
        if self.caps.gravity_verified:
            spans = ([window.window] if window.window else []) + list(window.naps)
            changes = sleep.epoch_orientation_changes(x, y, z, sig.worn)
            labels = sleep.sleep_wake_minutes(
                changes, sig.hr, sig.worn, spans, sig.start, allow_partial=True
            )
        night = Night(sig, interval, window, labels)
        self._nights[day] = night
        return night

    # -- stored history ----------------------------------------------------------------

    def stored(self, day: date, family: str) -> Json | None:
        row = self.conn.execute(
            "SELECT metrics FROM daily_metrics WHERE date = ? AND family = ?",
            (day.isoformat(), family),
        ).fetchone()
        if row is None:
            return None
        out: Json = json.loads(row[0])
        return out

    def history(self, day: date, days: int, metric_id: str) -> list[float | None]:
        """Values of the ``days`` calendar days before ``day``, oldest first."""
        out: list[float | None] = []
        for back in range(days, 0, -1):
            row = self.stored(day - timedelta(days=back), "day")
            out.append(row["metrics"].get(metric_id, {}).get("value") if row else None)
        return out


# ---- day -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class DayResult:
    summary: Json
    night: Json
    context: Json


class _Day:
    def __init__(self, ctx: _Computer, day: date) -> None:
        self.ctx = ctx
        self.day = day
        self.profile = ctx.profile
        self.start, self.end = day_bounds(day, ctx.tz)
        self.elapsed = max(0, min(ctx.now, self.end) - self.start)
        self.complete = ctx.now >= self.end
        self.window = (self.start, self.end)
        self.sig = load_signals(ctx.conn, self.start, self.end)
        self.angle = (
            orientation_vectors(self.sig.xyz)
            if ctx.caps.gravity_verified
            else np.full((self.sig.hr.size, 3), np.nan)
        )
        self.age = self.profile.age_on(day)
        self.metrics: dict[str, Json] = {}
        self.has_data = bool(np.isfinite(self.sig.hr).any() or np.isfinite(self.sig.xyz).any())
        self.hr_cov = 0.0
        self.wear_h = 0.0
        self.rest_from_sleep = False
        self._sessions: list[tuple[int, int, str]] | None = None

    def put(self, metric_id: str, result: Any, window: tuple[int, int] | None = None) -> None:
        self.metrics[metric_id] = _from_signal(metric_id, result, window or self.window)

    def set(self, value: Json) -> None:
        self.metrics[value["id"]] = value

    # -- quality and heart rate ---------------------------------------------------------

    def quality_and_hr(self) -> Json:
        sig, elapsed = self.sig, self.elapsed
        state = sig.state[:elapsed]
        hr = sig.hr[:elapsed]
        worn = sig.worn[:elapsed]
        self.put("wear_minutes", quality.wear_minutes(state))
        coverage = quality.hr_coverage_pct(hr, worn)
        self.put("hr_coverage_pct", coverage)
        self.metrics["hr_coverage_pct"]["observed_s"] = coverage.n or None
        self.hr_cov = coverage.value or 0.0
        self.wear_h = float(np.count_nonzero(worn)) / 3600.0
        if self.metrics["wear_minutes"]["value"] is not None and elapsed:
            self.metrics["wear_minutes"]["coverage_pct"] = 100.0 * self.wear_h * 3600 / elapsed
        if coverage.value is None:
            self.set(_missing("signal_quality_score", "no_data"))
        else:
            self.put("signal_quality_score", quality.signal_quality_score("hr", coverage.value))
        for metric_id, function in (
            ("hr_min", heart.hr_min),
            ("hr_avg", heart.hr_avg),
            ("hr_max", heart.hr_max),
        ):
            self.put(metric_id, function(hr))
            metric = self.metrics[metric_id]
            if metric["value"] is not None and (self.wear_h < 20 or self.hr_cov < 80):
                metric["quality"] = "low"
                metric["reasons"] = [reason("observed_portion")]
        counts = {
            name: round(float(np.count_nonzero(state == code)) / 60.0, 1)
            for name, code in (
                ("on", quality.WEAR_ON),
                ("probable_on", quality.WEAR_PROBABLE_ON),
                ("off", quality.WEAR_OFF),
                ("unknown", quality.WEAR_UNKNOWN),
            )
        }
        return counts

    # -- HR references --------------------------------------------------------------------

    def hr_max_reference(self) -> tuple[float | None, str | None]:
        profile = self.profile
        if self.age is None and profile.hrmax_override is None:
            self.set(_missing("hrmax_estimate", "birth_date_missing", "unsupported"))
            hr_max, source = None, None
        else:
            result = heart.hrmax_estimate(
                float(self.age) if self.age is not None else math.nan,
                profile.hrmax_formula,
                profile.hrmax_override,
            )
            self.put("hrmax_estimate", result)
            hr_max = result.value
            source = "override" if profile.hrmax_override else profile.hrmax_formula
        return hr_max, source if hr_max is not None else None

    def hr_rest_reference(self) -> float | None:
        """Resting reference with the §3.1 fallback chain; needs this night's sleep metrics."""

        def series(values: list[float | None]) -> FloatArray:
            return np.array([np.nan if v is None else v for v in values], dtype=np.float64)

        tonight = self.metrics.get("resting_hr_sleep", {}).get("value")
        result = heart.hr_rest_reference(
            series(self.ctx.history(self.day, 7, "resting_hr_daytime")),
            self.profile.hrrest_override,
            series([*self.ctx.history(self.day, 7, "resting_hr_sleep"), tonight]),
        )
        self.rest_from_sleep = heart.REST_FROM_SLEEP in result.reasons
        return result.value

    def tag_rest_source(self, metric_ids: Iterable[str]) -> None:
        """Carry ``rest_reference_from_sleep`` (quality capped at low) onto derived metrics."""
        if not self.rest_from_sleep:
            return
        for metric_id in metric_ids:
            metric = self.metrics[metric_id]
            if metric["value"] is None:
                continue
            if metric["quality"] == "ok":
                metric["quality"] = "low"
            if all(r["code"] != heart.REST_FROM_SLEEP for r in metric["reasons"]):
                metric["reasons"].append(reason(heart.REST_FROM_SLEEP))

    # -- sleep ------------------------------------------------------------------------------

    def sleep_block(self) -> tuple[Json | None, Json, list[int] | None]:
        bed_ts, rise_ts = journal.sleep_diary(self.ctx.conn, self.day.isoformat())
        night = self.ctx.night(self.day)
        caps = self.ctx.caps
        labels = night.labels
        minute_labels = labels.labels if labels else None
        window = night.window.window
        ref: Json | None = None
        epochs: Json | None = None
        slept: list[int] | None = None
        self.put(
            "sleep_window_efficiency",
            sleep.sleep_window_efficiency(
                minute_labels if minute_labels is not None else np.array([], dtype=np.int8),
                labels.origin_s if labels else night.interval[0],
                window,
            ),
            window,
        )
        sleep_reason = night.window.reasons[0] if night.window.reasons else "no_main_candidate"
        ids = (
            "total_sleep_time",
            "sleep_onset_latency",
            "wake_after_sleep_onset",
            "sleep_efficiency",
            "sleep_maintenance_efficiency",
            "sleep_midpoint",
        )
        if labels is None or minute_labels is None:
            label = "insufficient" if caps.gravity_verified else "unsupported"
            code = sleep_reason if not caps.gravity_verified else "incomplete_analysis_interval"
            for metric_id in (*ids, "sleep_duration_24h"):
                self.set(_missing(metric_id, code, label))
        else:
            accounting = sleep.account_sleep(
                minute_labels,
                labels.origin_s,
                window,
                tz=self.profile.timezone,
                bed_s=bed_ts,
                rise_s=rise_ts,
            )
            span = (
                (accounting.onset_s, accounting.final_awakening_s)
                if accounting.onset_s is not None and accounting.final_awakening_s is not None
                else None
            )
            for metric_id in ids:
                self.put(metric_id, getattr(accounting, metric_id), span)
            midpoint = self.metrics["sleep_midpoint"]
            if midpoint["value"] is not None:  # contract unit: minutes after local midnight
                midpoint["value"] = midpoint["value"] * 60.0
            self.put(
                "sleep_duration_24h",
                sleep.sleep_duration_24h(
                    minute_labels,
                    labels.origin_s,
                    night.interval,
                    has_candidate=bool(night.windows),
                ),
                night.interval,
            )
            first = (night.interval[0] - labels.origin_s) // 60
            count = (night.interval[1] - night.interval[0]) // 60
            slept = [int(v) for v in minute_labels[first : first + count]]
            if span:
                ref = {
                    "onset_ts": span[0],
                    "final_awakening_ts": span[1],
                    "sleep_date": self.day.isoformat(),
                }
            if window:
                lo = (window[0] - labels.origin_s) // 60
                hi = (window[1] - labels.origin_s) // 60
                names = {sleep.SLEEP: "sleep", sleep.WAKE: "wake", sleep.UNKNOWN: "unknown"}
                epochs = {
                    "start_ts": window[0],
                    "step_s": 60,
                    "states": [names[int(v)] for v in minute_labels[lo:hi]],
                }
        night_json: Json = {
            "date": self.day.isoformat(),
            "timezone": self.profile.timezone,
            "window": ref,
            "bed_time_ts": bed_ts,
            "epochs": epochs if ref else None,
            "overnight": {"t": [], "hr_bpm": [], "rmssd_ms": [], "resp_rpm": []},
            "naps": [
                {"start_ts": s, "end_ts": e, "duration_min": (e - s) / 60.0}
                for s, e in night.window.naps
            ],
            "stages_supported": False,
            "flags": list(dict.fromkeys([*night.window.flags, *(labels.flags if labels else ())])),
            "limitations": [
                *CATALOGUE["sleep_window"]["limitations"],
                *CATALOGUE["sleep_wake_epoch"]["limitations"],
                *([_PARTIAL_DAY_TEXT] if night.window.partial else []),
                *([] if caps.gravity_verified else [_REASON_TEXT[GRAVITY_UNVERIFIED]]),
            ],
        }
        stage_sig = night.signals
        if window and caps.gravity_verified and self.ctx.now >= night.interval[1]:
            # Stage adapter applies its isolated-spike rule once to original observations.
            stage_sig = load_signals(
                self.ctx.conn,
                stage_sig.start,
                stage_sig.start + stage_sig.hr.size,
                preprocess_hr=False,
            )
        stages = sleep_stages.estimate_sleep_stages(
            stage_sig.hr,
            stage_sig.xyz,
            stage_sig.worn,
            stage_sig.start,
            night.window,
            completed=self.ctx.now >= night.interval[1],
            gravity_verified=caps.gravity_verified,
        )
        night_json.update(
            experimental=True,
            validation=stages["validation"],
            stages_supported=stages["stages_supported"],
            stage_summary=stages["stage_summary"],
        )
        night_json["flags"].extend(stages["flags"])
        night_json["limitations"].extend(stages["limitations"])
        if stages["stages_supported"]:
            night_json["epochs"] = stages["epochs"]
        else:
            pending = window is not None and self.ctx.now < night.interval[1]
            night_json["limitations"].append(
                _no_stages_text(stages["flags"], window_pending=pending)
            )
        if not stages["stages_supported"] and night_json["epochs"] is not None:
            count = len(night_json["epochs"]["states"])
            night_json["epochs"].update(
                probability=[None] * count,
                probabilities=[None] * count,
                flags=[[] for _ in range(count)],
            )
        return ref, night_json, slept

    def night_physiology(self, night_json: Json) -> None:
        """Sleep resting HR, nocturnal HRV, respiration and the overnight series."""
        night = self.ctx.night(self.day)
        sig, window = night.signals, night.window.window
        ref = night_json["window"]
        angle = (
            orientation_vectors(sig.xyz)
            if self.ctx.caps.gravity_verified
            else np.full((sig.hr.size, 3), np.nan)
        )
        asleep = np.zeros(sig.hr.size, dtype=bool)
        if night.labels is not None and night.labels.labels is not None:
            per_second = np.repeat(night.labels.labels == sleep.SLEEP, 60)
            asleep[: per_second.size] = per_second[: asleep.size]
        onset = window[0] - sig.start if window else 0
        end = window[1] - sig.start if window else 0
        span = window or night.interval
        self.put(
            "resting_hr_sleep",
            heart.resting_hr_sleep(sig.hr, angle, asleep, onset, end, ref is not None),
            span,
        )

        hrv_ids = ("rmssd", "ln_rmssd", "sdnn", "pnn50", "respiratory_rate_sleep")
        series: hrv.RRSeries | None = None
        mask: hrv.ArtifactMask | None = None
        records = load_rr(self.ctx.conn, window[0], window[1]) if window else []
        unsupported_window = night.window.quality == "unsupported" and night.window.reasons
        no_window = (
            (night.window.reasons[0], "unsupported")
            if unsupported_window
            else ("no_eligible_sleep_episode", "insufficient")
        )
        if window:
            self.spo2(window)
        else:
            self.set(_missing("spo2_sleep", *no_window))
        hist = history_rr.nightly_hrv(records, *window) if window else None
        live_series = load_live_rr(self.ctx.conn, sig.start, sig.start + sig.hr.size)
        if hist is not None and (hist.rmssd.value is not None or not live_series.order_verified):
            for result in (hist.rmssd, hist.ln_rmssd, hist.sdnn, hist.pnn50):
                self.put(result.id, result, span)
            rr_all = [v for _, values in records for v in values]
            self.put("respiratory_rate_sleep", history_rr.nightly_respiratory_rate(rr_all), span)
        elif not live_series.order_verified:
            for metric_id in hrv_ids:
                self.set(_missing(metric_id, *no_window))
        else:
            # Live runs (science.md §1.4) only when history gives no night: Pulso's own method.
            series = live_series
            mask = hrv.rr_artifact_mask(series, self.age)
            if window is None:
                for metric_id in hrv_ids:
                    self.set(_missing(metric_id, "no_eligible_sleep_episode"))
            else:
                selected, selected_ln = hrv.nocturnal_hrv(
                    series, mask, sig.hr, angle, sig.worn, asleep, onset, end
                )
                self.put("rmssd", selected, span)
                self.put("ln_rmssd", selected_ln, span)
                chosen = selected.details.get("selected_start_s")
                if isinstance(chosen, int):
                    _, results = hrv.hrv_window_metrics(
                        series, mask, chosen, sig.hr, angle, sig.worn
                    )
                    self.put("sdnn", results["sdnn"], span)
                    self.put("pnn50", results["pnn50"], span)
                else:
                    self.set(metric_value("sdnn", None, selected.quality, selected.reasons))
                    self.set(metric_value("pnn50", None, selected.quality, selected.reasons))
                self.put(
                    "respiratory_rate_sleep",
                    respiration.respiratory_rate_sleep(
                        series, mask, sig.hr, angle, sig.worn, asleep, onset, end
                    ),
                    span,
                )
                for metric_id in hrv_ids:
                    self.metrics[metric_id]["evidence"] = hrv.EVIDENCE

        overnight = night_json["overnight"]
        if ref is None:
            return
        history_windows = (
            {w.start - sig.start: w for w in hist.windows} if hist and series is None else {}
        )
        bins = history_rr.window_records(records, *window) if history_windows and window else {}
        for start in range(onset, end - 299, 300):
            values = sig.hr[start : start + 300]
            values = values[np.isfinite(values)]
            rmssd: float | None = None
            rate: float | None = None
            if start in history_windows:
                rmssd = history_windows[start].rmssd
                rates = [
                    r
                    for r in history_rr.respiratory_rates(bins.get(sig.start + start, []))
                    if r is not None
                ]
                rate = float(np.median(rates)) if rates else None
            elif series is not None and mask is not None:
                gate, results = hrv.hrv_window_metrics(series, mask, start, sig.hr, angle, sig.worn)
                rmssd = results["rmssd"].value
                if gate.passed:
                    spectrum = hrv.spectral_window(series, mask, start, sig.hr, angle, sig.worn)
                    if spectrum.passed:
                        peak, _ = respiration.window_breathing_hz(spectrum.freq, spectrum.psd)
                        rate = None if peak is None else 60.0 * peak
            overnight["t"].append(sig.start + start)
            overnight["hr_bpm"].append(float(np.median(values)) if values.size >= 150 else None)
            overnight["rmssd_ms"].append(rmssd)
            overnight["resp_rpm"].append(rate)

    def spo2(self, window: tuple[int, int]) -> None:
        """`spo2_sleep` (science.md §5.2): F82 window medians inside the main sleep window."""
        rows: dict[int, int] = {}
        for unix, raw in self.ctx.conn.execute(
            "SELECT unix, spo2_raw FROM motion_1hz WHERE unix >= ? AND unix < ?"
            " AND spo2_raw IS NOT NULL ORDER BY unix, device_id",
            window,
        ):
            rows.setdefault(unix, raw)
        self.put("spo2_sleep", history_rr.nightly_spo2(list(rows.items())), window)

    def rr_quality(self) -> None:
        records = load_rr(self.ctx.conn, self.start, self.start + self.elapsed)
        history = history_rr.daily_rr_quality(records, self.elapsed)
        if history is not None:
            n = sum(len(values) for _, values in records)
            for metric_id, value in zip(
                ("rr_coverage_pct", "rr_artifact_pct"), history, strict=True
            ):
                self.set(
                    metric_value(metric_id, value, "ok", ("history_rr_filter",), sample_count=n)
                )
            return
        series = load_live_rr(self.ctx.conn, self.start, self.end)
        verified = series.order_verified
        mask = hrv.rr_artifact_mask(series, self.age) if verified else None
        usable = mask is not None and mask.reason is None
        accepted = mask.accepted if usable and mask else np.zeros(series.size, dtype=bool)
        self.put(
            "rr_coverage_pct",
            quality.rr_coverage_pct(
                series.rr_ms, series.beat_end_s, accepted, 0, self.elapsed, verified
            ),
        )
        if mask is not None and mask.reason is not None:
            self.set(_missing("rr_artifact_pct", mask.reason, "unsupported"))
        else:
            flagged = int(mask.flagged.sum()) if mask else 0
            self.put("rr_artifact_pct", quality.rr_artifact_pct(flagged, series.size, verified))

    def sleep_history(self, slept: list[int] | None) -> None:
        target_result = sleep.sleep_target(
            self.profile.age_on(self.day), self.profile.sleep_target_min
        )
        self.put("sleep_target", target_result)
        debt = sleep.sleep_debt(
            self.ctx.history(self.day, 7, "total_sleep_time"), target_result.value
        )
        self.put("sleep_debt", debt)
        need = sleep.sleep_need(target_result.value, debt.value)
        self.put("sleep_need", need)
        performance = sleep.sleep_performance(self.metrics["total_sleep_time"]["value"], need.value)
        if "debt_not_yet_available" in need.reasons:
            performance = replace(
                performance, reasons=(*performance.reasons, "debt_not_yet_available")
            )
        self.put("sleep_performance", performance)
        target = self.profile.sleep_target_min
        duration = self.metrics["sleep_duration_24h"]["value"]
        self.put("sleep_component", recovery.sleep_component(duration, target))
        days = [*self.ctx.history(self.day, 6, "sleep_duration_24h"), duration]
        if not self.complete:
            days = [*self.ctx.history(self.day, 7, "sleep_duration_24h")]
        self.put("sleep_shortfall_7d", sleep.sleep_shortfall_7d(days, target))

        labels: list[NDArray[np.int8]] = []
        offset_changed = False
        for back in range(6, -1, -1):
            other = self.day - timedelta(days=back)
            stored = self.ctx.stored(other, "context") if back else {"sleep": slept}
            values = stored.get("sleep") if stored else None
            if values is not None and len(values) != 1440:
                offset_changed = True
                values = None
            labels.append(
                np.full(1440, sleep.UNKNOWN, dtype=np.int8)
                if values is None
                else np.asarray(values, dtype=np.int8)
            )
        self.put(
            "sleep_regularity_index",
            sleep.sleep_regularity_index(np.concatenate(labels), offset_changed=offset_changed),
        )

    # -- WHOOP-comparable estimates (science.md §6.9, §8.4, §9.3) ------------------------------

    def strain_estimate(self) -> None:
        """DS-E over the observed seconds; an unfinished day gives a running value."""
        elapsed = self.elapsed if not self.complete else self.sig.hr.size
        result = whoop_scores.day_strain_estimate(
            self.sig.hr[:elapsed], elapsed // 60, in_progress=not self.complete
        )
        self.put("day_strain_estimate", result, (self.start, self.start + elapsed))

    def nap_records(self) -> Json:
        """Nap sleep minutes and the main window of this night, kept for the next night's credit."""
        night = self.ctx.night(self.day)
        labels = night.labels
        naps: list[Json] = []
        if labels is not None and labels.labels is not None:
            for s, e in night.window.naps:
                lo = max((s - labels.origin_s) // 60, 0)
                hi = max((e - labels.origin_s) // 60, 0)
                naps.append(
                    {
                        "start_ts": s,
                        "end_ts": e,
                        "asleep_min": int(np.count_nonzero(labels.labels[lo:hi] == sleep.SLEEP)),
                    }
                )
        main = night.window.window
        return {"naps": naps, "main_window": list(main) if main else None}

    def nap_credit_min(self, own: Json) -> float:
        """Sleep minutes of naps taken in the waking day before this night's main sleep."""
        credit = 0.0
        main = own["main_window"]
        for nap in own["naps"]:
            if main is None or nap["start_ts"] < main[0]:
                credit += nap["asleep_min"]
        before = self.ctx.stored(self.day - timedelta(days=1), "context") or {}
        prior_main = before.get("main_window")
        if prior_main is not None:
            credit += sum(
                n["asleep_min"] for n in before.get("naps", []) if n["start_ts"] >= prior_main[1]
            )
        return credit

    def last_scored_sleep(self) -> whoop_scores.LastScoredSleep | None:
        for back in range(1, 15):
            row = self.ctx.stored(self.day - timedelta(days=back), "day")
            metrics = row["metrics"] if row else {}
            need = metrics.get("sleep_need_estimate", {}).get("value")
            asleep = metrics.get("total_sleep_time", {}).get("value")
            if need is not None and asleep is not None:
                return whoop_scores.LastScoredSleep(float(need), float(asleep), back)
        return None

    def sleep_estimates(self, own: Json) -> None:
        """Sleep need (baseline + debt + strain need - naps) and performance SP-C2."""
        if not self.has_data:
            self.set(_missing("sleep_need_estimate", "no_data"))
            self.set(_missing("sleep_performance_estimate", "no_data"))
            return
        target = sleep.sleep_target(self.age, self.profile.sleep_target_min).value
        previous = self.ctx.stored(self.day - timedelta(days=1), "day")
        prior = previous["metrics"].get("day_strain_estimate", {}) if previous else {}
        counted = prior.get("value") is not None and not {
            "day_in_progress",
            "hr_coverage_below_80pct",
        } & {r["code"] for r in prior.get("reasons", [])}
        prior_strain = prior["value"] if counted else None
        need = whoop_scores.sleep_need_estimate(
            target, self.last_scored_sleep(), prior_strain, self.nap_credit_min(own)
        )
        self.put("sleep_need_estimate", need)
        self.put(
            "sleep_performance_estimate",
            whoop_scores.sleep_performance_estimate(
                self.metrics["total_sleep_time"]["value"], need.value
            ),
        )

    def recovery_estimate(self) -> None:
        """REC-L against the user's own earlier nights (up to 60), with a 3-night calibration."""
        rmssd = self.ctx.history(self.day, 60, "rmssd")
        rhr = self.ctx.history(self.day, 60, "resting_hr_sleep")
        sp = self.ctx.history(self.day, 60, "sleep_performance_estimate")
        earlier = [
            whoop_scores.EarlierNight(h, r, p) for h, r, p in zip(rmssd, rhr, sp, strict=True)
        ]
        result = whoop_scores.recovery_estimate(
            earlier,
            self.metrics["rmssd"]["value"],
            self.metrics["resting_hr_sleep"]["value"],
            self.metrics["sleep_performance_estimate"]["value"],
        )
        self.put("recovery_estimate", result)
        entry = self.metrics["recovery_estimate"]
        if entry["value"] is not None:
            entry["value_text"] = whoop_scores.recovery_band(entry["value"])
        elif any(r["code"] == "recovery_calibrating" for r in entry["reasons"]):
            entry["value_text"] = "calibrating"

    # -- activity, load, energy ---------------------------------------------------------------

    def session_intervals(
        self, hr_rest: float | None, hr_max: float | None
    ) -> list[tuple[int, int, str]]:
        """Visible sessions as ``(start, end, origin)`` seconds from the day start.

        Automatic bouts plus saved labels; a user session absorbs the bouts inside it, so
        every second is listed and loaded once (science.md §3.3).
        """
        if self._sessions is not None:
            return self._sessions
        caps = self.ctx.caps
        detected: list[tuple[int, int]] = []
        if hr_rest is not None and hr_max is not None and caps.gravity_verified:
            detected = [
                (self.start + s, self.start + e)
                for s, e in heart.exercise_candidates(self.sig.hr, self.angle, hr_rest, hr_max)
            ]
        rows = activity_labels.labels(self.ctx.conn, self.day.isoformat())
        spans: list[tuple[int, int, str]] = []
        for item in activity_labels.merge(detected, rows):
            lo = max(item["start_ts"] - self.start, 0)
            hi = min(item["end_ts"] - self.start, self.sig.hr.size)
            if hi > lo:
                spans.append((lo, hi, item["origin"]))
        self._sessions = spans
        return self._sessions

    def activity_block(
        self, hr_rest: float | None, hr_max: float | None
    ) -> tuple[list[Json], list[float | None]]:
        sig, caps = self.sig, self.ctx.caps
        n_min = sig.hr.size // 60
        orientation = minute_orientation_activity(self.angle)[:n_min]
        references = hr_rest is not None and hr_max is not None and hr_max > hr_rest
        sessions = self.session_intervals(hr_rest, hr_max)
        mask = load.intervals_to_mask(sig.hr.size, [(s, e) for s, e, _ in sessions])
        day_complete = (
            self.complete and caps.gravity_verified and self.hr_cov >= 90.0 and self.wear_h >= 20.0
        )

        names = ("moderate_activity_minutes", "vigorous_activity_minutes", "mvpa_minutes")
        if not references:
            for metric_id in (*names, "trimp_integrated", "sedentary_proxy_minutes"):
                self.set(_missing(metric_id, "hr_references_missing", "unsupported"))
        else:
            assert hr_rest is not None and hr_max is not None
            if not caps.gravity_verified:
                for metric_id in (*names, "trimp_integrated", "sedentary_proxy_minutes"):
                    self.set(_missing(metric_id, GRAVITY_UNVERIFIED, "unsupported"))
            else:
                result = activity.hr_activity_minutes(
                    sig.hr, mask, hr_rest, hr_max, day_complete=day_complete
                )
                self.put("moderate_activity_minutes", result.moderate)
                self.put("vigorous_activity_minutes", result.vigorous)
                self.put("mvpa_minutes", result.mvpa)
                if not sessions and day_complete and self.profile.sex:
                    self.set(metric_value("trimp_integrated", 0.0, "low", window=self.window))
                else:
                    self.put(
                        "trimp_integrated",
                        load.trimp_integrated(sig.hr, mask, hr_rest, hr_max, self.profile.sex),
                    )
                self.sedentary(orientation, hr_rest, hr_max)

        trimp = self.metrics["trimp_integrated"]["value"]
        self.put(
            "daily_strain",
            load.daily_strain(trimp, self.hr_cov, self.wear_h, day_complete),
        )
        self.tag_rest_source(
            (*names, "trimp_integrated", "sedentary_proxy_minutes", "daily_strain")
        )
        history = [*self.ctx.history(self.day, 34, "trimp_integrated"), trimp]
        self.put(
            "acute_chronic_workload_ratio",
            load.acute_chronic_workload_ratio(
                np.array([np.nan if v is None else v for v in history], dtype=np.float64)
            ),
        )
        self.energy(mask, hr_max)
        workouts = [
            w
            for index, (s, e, origin) in enumerate(sessions, start=1)
            if hr_rest is not None
            and hr_max is not None
            and (w := self.workout(index, s, e, origin, hr_rest, hr_max)) is not None
        ]
        return workouts, [_number(v) for v in orientation]

    def sedentary(self, orientation: FloatArray, hr_rest: float, hr_max: float) -> None:
        sig = self.sig
        windows = self.ctx.night(self.day).windows
        windows += self.ctx.night(self.day + timedelta(days=1)).windows
        changes = sleep.epoch_orientation_changes(
            sig.xyz[:, 0], sig.xyz[:, 1], sig.xyz[:, 2], sig.worn
        )
        labels = sleep.sleep_wake_minutes(changes, sig.hr, sig.worn, windows, sig.start).labels
        if labels is None:
            self.set(_missing("sedentary_proxy_minutes", "incomplete_analysis_interval"))
            return
        n_min = labels.size
        reserve = np.full(n_min, np.nan)
        for minute in range(n_min):
            values = sig.hr[minute * 60 : (minute + 1) * 60]
            values = values[np.isfinite(values)]
            if values.size >= 48:
                reserve[minute] = (float(np.median(values)) - hr_rest) / (hr_max - hr_rest)
        result = activity.sedentary_proxy_minutes(
            labels, orientation[:n_min], reserve, wear_hours=self.wear_h
        )
        self.put("sedentary_proxy_minutes", result.result)

    def energy(self, mask: BoolArray, hr_max: float | None) -> None:
        profile, age = self.profile, self.age
        body = profile.weight_kg is not None and profile.height_cm is not None
        if age is None or not body:
            code = "birth_date_missing" if age is None else "body_size_missing"
            self.set(_missing("resting_energy_expenditure", code, "unsupported"))
            self.set(_missing("exercise_energy_gross", code, "unsupported"))
            return
        assert profile.weight_kg is not None and profile.height_cm is not None
        self.put(
            "resting_energy_expenditure",
            energy.resting_energy_expenditure(
                profile.sex, age, profile.weight_kg, profile.height_cm
            ),
        )
        if not self.ctx.caps.gravity_verified:
            self.set(_missing("exercise_energy_gross", GRAVITY_UNVERIFIED, "unsupported"))
            return
        self.put(
            "exercise_energy_gross",
            energy.exercise_energy_gross(
                self.sig.hr,
                mask,
                profile.sex,
                age,
                profile.weight_kg,
                math.nan if hr_max is None else hr_max,
                passive_candidate=True,
            ),
        )

    def workout(
        self, index: int, s: int, e: int, origin: str, hr_rest: float, hr_max: float
    ) -> Json | None:
        sig, profile = self.sig, self.profile
        mask = load.intervals_to_mask(sig.hr.size, [(s, e)])
        trimp = load.trimp_integrated(sig.hr, mask, hr_rest, hr_max, profile.sex)
        if trimp.value is None:  # the contract has no null load; an unloadable bout is omitted
            return None
        values = sig.hr[s:e][np.isfinite(sig.hr[s:e])]
        zones = heart.hr_zone_minutes(
            sig.hr[s:e], hr_rest, hr_max, session=True, edges=heart.WHOOP_ZONE_EDGES
        )
        kcal = None
        if self.age is not None and profile.weight_kg is not None:
            kcal = energy.exercise_energy_gross(
                sig.hr, mask, profile.sex, self.age, profile.weight_kg, hr_max, True
            ).value
        recovery_60s = heart.heart_rate_recovery_60s(
            sig.hr, self.angle, e, hr_rest, hr_max, user_stop=False
        )
        return {
            "id": f"w-{self.day.isoformat()}-{index}",
            "origin": origin,
            "start_ts": self.start + s,
            "end_ts": self.start + e,
            "duration_min": (e - s) / 60.0,
            "avg_hr": round(float(values.mean()), 1),
            "max_hr": float(values.max()),
            "trimp_integrated": round(trimp.value, 1),
            "zone_minutes": _zone_json(zones),
            "energy_gross_kcal": kcal,
            "hr_recovery_60s": recovery_60s.value,
            "quality": trimp.quality,
        }

    # -- fitness, recovery, circadian -------------------------------------------------------

    def fitness(self, hr_rest: float | None, hr_max: float | None) -> None:
        if hr_rest is None or hr_max is None:
            self.set(_missing("vo2max_hr_ratio", "hr_references_missing", "unsupported"))
            return
        extrapolated = self.profile.hrmax_override is None or self.profile.hrrest_override is None
        self.put(
            "vo2max_hr_ratio",
            fitness.vo2max_hr_ratio(hr_max, hr_rest, self.age, extrapolated, self.profile.sex),
        )
        self.tag_rest_source(("vo2max_hr_ratio",))

    def recovery(self) -> None:
        value = {k: self.metrics[k]["value"] for k in self.metrics}
        ln_7 = self.ctx.history(self.day, 7, "ln_rmssd")
        rhr_7 = self.ctx.history(self.day, 7, "resting_hr_sleep")
        deviation = recovery.ln_rmssd_deviation(value["ln_rmssd"], ln_7)
        self.put("ln_rmssd_deviation", deviation)
        self.put(
            "resting_hr_deviation",
            recovery.resting_hr_deviation(value["resting_hr_sleep"], rhr_7),
        )
        readiness = recovery.readiness_score(
            value["ln_rmssd"], value["resting_hr_sleep"], value["sleep_component"], ln_7, rhr_7
        )
        self.put("readiness_score", readiness)
        if readiness.value is not None:
            self.metrics["readiness_score"]["components"] = [
                {
                    "id": key,
                    "label": label,
                    "value": _number(readiness.extra[key]),
                    "weight": weight,
                    "unit": "points",
                    "source_metric": source,
                }
                for key, label, weight, source in (
                    ("hrv_component", "HRV", recovery.W_HRV, "ln_rmssd"),
                    ("rhr_component", "Resting HR", recovery.W_RHR, "resting_hr_sleep"),
                    ("sleep_component", "Sleep", recovery.W_SLEEP, "sleep_component"),
                )
            ]
        self.recovery_estimate()
        self.baselines()

    def baselines(self) -> None:
        """Personal deviations (§11.1) and the two-day unusual-pattern flag (§11.2)."""
        specs = (
            ("resting_hr_sleep", "rhr_sleep"),
            ("ln_rmssd", "ln_rmssd"),
            ("respiratory_rate_sleep", "resp_rate"),
        )
        today: list[baseline.PersonalDeviation] = []
        yesterday: list[baseline.PersonalDeviation] = []
        previous = self.ctx.stored(self.day - timedelta(days=1), "day")
        for metric_id, key in specs:
            prior = self.ctx.history(self.day, 28, metric_id)
            base = baseline.personal_baseline(prior)
            current = self.metrics[metric_id]["value"]
            result = baseline.personal_deviation(current, base, key)
            today.append(result)
            before = self.ctx.history(self.day - timedelta(days=1), 28, metric_id)
            yesterday.append(
                baseline.personal_deviation(
                    previous["metrics"][metric_id]["value"] if previous else None,
                    baseline.personal_baseline(before),
                    key,
                )
            )
            if result.delta is not None and base.median is not None and base.mad is not None:
                self.metrics[metric_id]["deviation"] = {
                    "baseline_median": base.median,
                    "baseline_mad": base.mad,
                    "baseline_n": base.count,
                    "baseline_start": (self.day - timedelta(days=28)).isoformat(),
                    "baseline_end": (self.day - timedelta(days=1)).isoformat(),
                    "delta": result.delta,
                    "z": result.z,
                    "band": None,
                }
        state, why = baseline.unusual_pattern_flag(
            baseline.DailyDeviations(*today), baseline.DailyDeviations(*yesterday)
        )
        self.set(
            metric_value(
                "unusual_pattern_flag",
                None,
                "insufficient" if state == "unknown" else "low",
                (why,) if why else (),
                value_text=state,
            )
        )

    def circadian(self, orientation: list[float | None]) -> None:
        cosinor = circadian.hr_cosinor(
            self.sig.hr, offset_changed=self.end - self.start != 24 * 3600
        )
        for metric_id, value in (
            ("hr_cosinor_mesor", cosinor.mesor),
            ("hr_cosinor_amplitude", cosinor.amplitude),
            ("hr_cosinor_acrophase", cosinor.acrophase_h),
        ):
            self.set(
                metric_value(
                    metric_id,
                    value,
                    cosinor.quality,
                    cosinor.reasons,
                    window=self.window,
                    details={"r2": cosinor.r2, "n_bins": cosinor.n_bins},
                )
            )
        minutes: list[float] = []
        offset_changed = False
        for back in range(6, -1, -1):
            other = self.day - timedelta(days=back)
            stored = self.ctx.stored(other, "context") if back else {"orientation": orientation}
            values = stored.get("orientation") if stored else None
            if values is not None and len(values) != 1440:
                offset_changed, values = True, None
            minutes.extend(
                [math.nan] * 1440
                if values is None
                else [math.nan if v is None else v for v in values]
            )
        rhythm = circadian.interdaily_stability_variability(
            np.asarray(minutes), offset_changed=offset_changed
        )
        for metric_id, value in (
            ("interdaily_stability", rhythm.interdaily_stability),
            ("intradaily_variability", rhythm.intradaily_variability),
        ):
            if self.ctx.caps.gravity_verified:
                self.set(metric_value(metric_id, value, rhythm.quality, rhythm.reasons))
            else:
                self.set(_missing(metric_id, GRAVITY_UNVERIFIED, "unsupported"))

    # -- assembly ------------------------------------------------------------------------------

    def insights(self, workouts: list[Json]) -> list[Json]:
        out: list[Json] = []

        def add(key: str, metric_id: str, direction: str | None, text: str) -> None:
            out.append(
                {"id": f"ins-{key}", "metric_id": metric_id, "direction": direction, "text": text}
            )

        slept = self.metrics["sleep_duration_24h"]["value"]
        target = self.profile.sleep_target_min
        if slept is not None and slept != target:
            word, direction = ("below", "down") if slept < target else ("above", "up")
            add(
                "sleep",
                "sleep_duration_24h",
                direction,
                f"Recorded sleep was {abs(slept - target):.0f} min {word} "
                f"your {target}-min target.",
            )
        deviation = self.metrics["resting_hr_sleep"]["deviation"]
        if deviation and abs(deviation["delta"]) >= 1:
            word, direction = ("above", "up") if deviation["delta"] > 0 else ("below", "down")
            add(
                "rhr",
                "resting_hr_sleep",
                direction,
                f"Sleep resting HR was {abs(deviation['delta']):.0f} bpm {word} "
                "your 28-day median.",
            )
        if workouts:
            longest = max(workouts, key=lambda w: w["duration_min"])
            add(
                "workout",
                "trimp_integrated",
                None,
                f"Longest detected exercise interval: {longest['duration_min']:.0f} min "
                f"at an average HR of {longest['avg_hr']:.0f} bpm.",
            )
        if self.has_data and self.hr_cov < 80.0:
            add(
                "coverage",
                "hr_coverage_pct",
                None,
                f"Heart rate covers {self.hr_cov:.0f}% of the time, so daily values "
                "describe only the observed portion.",
            )
        return out[:4]

    def thermal(self) -> None:
        night = self.ctx.night(self.day)
        window = night.window.window
        if window is None or self.ctx.now < window[1]:
            for key in (temperature.INDEX, temperature.DEVIATION):
                self.set(
                    metric_value(
                        key,
                        None,
                        "insufficient",
                        ("thermal_sleep_window_required", temperature.LIMIT),
                    )
                )
            return
        lo, hi = window
        raw = np.full(hi - lo, np.nan)
        for unix, word, distinct in self.ctx.conn.execute(
            "SELECT unix, MIN(skin_temp_raw), COUNT(DISTINCT skin_temp_raw) FROM motion_1hz"
            " WHERE unix >= ? AND unix < ? GROUP BY unix",
            (lo, hi),
        ):
            if distinct == 1:
                raw[unix - lo] = word
        offset = lo - night.signals.start
        worn = night.signals.worn[offset : offset + hi - lo]
        result = temperature.nightly_index(raw, worn)
        self.put(temperature.INDEX, result, window)
        metric = self.metrics[temperature.INDEX]
        metric["coverage_pct"] = result.extra.get("coverage_pct")
        metric["sample_count"] = (
            int(result.extra["valid_seconds"] or 0) if result.value is not None else None
        )
        self.put(
            temperature.DEVIATION,
            temperature.nightly_deviation(
                result.value, self.ctx.history(self.day, 14, temperature.INDEX)
            ),
            window,
        )

    def stress(self, excluded: BoolArray) -> None:
        """Autonomic load while still (§11.3) and its per-window strip."""
        metric_id = stress.METRIC_ID
        n = self.sig.hr.size
        self.stress_strip: Json = {
            "start_ts": self.start,
            "step_s": stress.WINDOW_S,
            "t": [],
            "state": [],
            "level": [],
            "score": [],
        }
        if not self.ctx.caps.gravity_verified:
            self.set(_missing(metric_id, GRAVITY_UNVERIFIED, "unsupported"))
            return
        series = load_live_rr(self.ctx.conn, self.start, self.end)
        mask = (
            hrv.rr_artifact_mask(series, self.age)
            if series.order_verified and self.age is not None
            else None
        )
        prior = recovery.prior_stats(self.ctx.history(self.day, 7, "ln_rmssd"))
        result = stress.autonomic_load_still(
            series,
            mask,
            self.sig.hr,
            self.angle,
            self.sig.worn,
            excluded[:n],
            self.elapsed,
            self.metrics["resting_hr_sleep"]["value"],
            prior.mean if prior else None,
        )
        self.put(metric_id, result.result)
        metric = self.metrics[metric_id]
        still = int(result.result.details.get("still_windows") or 0)
        scored = int(result.result.details.get("scored_windows") or 0)
        if metric["reasons"] and metric["reasons"][0]["code"] == "rr_coverage_still_low":
            metric["reasons"][0]["text"] = (
                f"{scored} of {still} still waking windows have usable beat-to-beat data; "
                f"needs at least {stress.MIN_SCORED} and half of them."
            )
        if still:
            metric["coverage_pct"] = 100.0 * scored / still
        strip = self.stress_strip
        for window in result.windows:
            strip["t"].append(self.start + window.start_s)
            strip["state"].append(window.state)
            strip["level"].append(window.load.level if window.load else None)
            strip["score"].append(round(window.load.score, 3) if window.load else None)

    def compute(self) -> DayResult:
        wear = self.quality_and_hr()
        hr_max, hr_max_source = self.hr_max_reference()
        sleep_ref, night_json, slept = self.sleep_block()
        self.night_physiology(night_json)
        hr_rest = self.hr_rest_reference()
        self.thermal()
        self.rr_quality()
        self.sleep_history(slept)
        own_naps = self.nap_records()
        self.sleep_estimates(own_naps)
        night = self.ctx.night(self.day)
        # Seconds that may be sleep: candidates, plus every noon-to-noon interval where the
        # detector could not run (§3.1 "outside all sleep candidates" is unknown there).
        asleep = np.zeros(self.sig.hr.size, dtype=bool)
        for other in (night, self.ctx.night(self.day + timedelta(days=1))):
            spans = other.windows if other.window.quality == "low" else [other.interval]
            for s, e in spans:
                asleep[max(s - self.start, 0) : max(e - self.start, 0)] = True
        exercise = load.intervals_to_mask(
            self.sig.hr.size, [(s, e) for s, e, _ in self.session_intervals(hr_rest, hr_max)]
        )
        self.put(
            "resting_hr_daytime",
            heart.resting_hr_daytime(self.sig.hr, self.angle, asleep, exercise),
        )
        self.stress(asleep | exercise)
        workouts, orientation = self.activity_block(hr_rest, hr_max)
        self.strain_estimate()
        self.fitness(hr_rest, hr_max)
        self.recovery()
        self.circadian(orientation)

        zones: Json | None = None
        if hr_rest is not None and hr_max is not None and hr_max > hr_rest:
            result = heart.hr_zone_minutes(
                self.sig.hr[: self.elapsed], hr_rest, hr_max, edges=heart.WHOOP_ZONE_EDGES
            )
            zones = {
                "scheme": heart.WHOOP_ZONE_SCHEME,
                "hrmax": hr_max,
                "hrrest": hr_rest,
                "boundaries_bpm": [round(v, 1) for v in result.boundaries_bpm],
                "minutes": _zone_json(result),
            }
        valid_hr = bool(np.isfinite(self.sig.hr).any())
        day_quality = (
            "insufficient"
            if not valid_hr
            else "ok"
            if self.wear_h >= 20 and self.hr_cov >= 80
            else "low"
        )
        if not self.has_data:
            for metric in self.metrics.values():
                if metric["value"] is None and metric["quality"] == "insufficient":
                    metric["reasons"] = [reason("no_data")]
        offset = datetime.fromtimestamp(self.start, self.ctx.tz).utcoffset()
        summary: Json = {
            "date": self.day.isoformat(),
            "timezone": self.profile.timezone,
            "utc_offset_s": int(offset.total_seconds()) if offset else 0,
            "start_ts": self.start,
            "end_ts": self.end,
            "duration_s": self.end - self.start,
            "complete": self.complete,
            "has_data": self.has_data,
            "computed_at": self.ctx.now,
            "method_version": METHOD_VERSION,
            "quality": day_quality,
            "wear": wear,
            "profile_used": {
                "age_years": self.age,
                "sex": self.profile.sex,
                "hrmax": hr_max,
                "hrmax_source": hr_max_source,
                "hrrest": hr_rest,
                "hrrest_source": "override" if self.profile.hrrest_override else None,
                "sleep_target_min": self.profile.sleep_target_min,
            },
            "sleep": sleep_ref,
            "hr_zones": zones,
            "workouts": workouts,
            "insights": self.insights(workouts),
            "metrics": {metric_id: self.metrics[metric_id] for metric_id in DAILY_IDS},
        }
        context = {
            "sleep": slept,
            "orientation": orientation,
            "stress": self.stress_strip,
            **own_naps,
        }
        return DayResult(summary, night_json, context)


def _zone_json(zones: heart.ZoneMinutes) -> Json:
    out = {name: round(value, 1) for name, value in zones.minutes.items()}
    out["unknown"] = round(zones.unknown_minutes, 1)
    return out


# ---- entry points --------------------------------------------------------------------------


def compute_day(
    conn: sqlite3.Connection,
    day: date,
    *,
    capabilities: Capabilities | None = None,
    now: int | None = None,
) -> DayResult:
    """Compute one local day without storing it (also used for days without data)."""
    ctx = _Computer(conn, capabilities or Capabilities(), int(time.time()) if now is None else now)
    return _Day(ctx, day).compute()


def data_days(conn: sqlite3.Connection, tz: ZoneInfo, now: int) -> list[date]:
    """Local dates that hold at least one decoded HR or motion second."""
    out: list[date] = []
    cursor = EARLIEST_UNIX
    while True:
        row = conn.execute(
            "SELECT MIN(u) FROM ("
            " SELECT MIN(unix) AS u FROM hr_1hz WHERE unix >= :a AND unix <= :b"
            " UNION ALL SELECT MIN(unix) FROM motion_1hz WHERE unix >= :a AND unix <= :b"
            " UNION ALL SELECT MIN(CAST(utc AS INTEGER)) FROM live_notifications"
            " WHERE utc >= :a AND utc <= :b)",
            {"a": cursor, "b": now + 86400},
        ).fetchone()
        if row[0] is None:
            return out
        day = local_date(row[0], tz)
        out.append(day)
        cursor = day_bounds(day, tz)[1]


def _first_stale_day(conn: sqlite3.Connection, tz: ZoneInfo, now: int) -> date | None:
    """Earliest local date affected by frames stored since the last successful run."""
    row = conn.execute(
        "SELECT details FROM metric_runs WHERE status = 'success' AND method_version = ?"
        " ORDER BY id DESC LIMIT 1",
        (METHOD_VERSION,),
    ).fetchone()
    details = json.loads(row[0]) if row else {}
    mark = details.get("max_frame_id", 0)
    live_first = conn.execute(
        "SELECT MIN(CAST(utc AS INTEGER)) FROM live_notifications WHERE id > ?",
        (details.get("max_live_id", 0),),
    ).fetchone()[0]
    first = conn.execute(
        "SELECT MIN(unix) FROM raw_frames WHERE id > ? AND unix >= ? AND unix <= ?",
        (mark, EARLIEST_UNIX, now + 86400),
    ).fetchone()[0]
    if live_first is not None:
        first = min(first, live_first) if first is not None else live_first
    # The day before reads the night that ends on the first touched day.
    return None if first is None else local_date(first, tz) - timedelta(days=1)


def recompute(
    conn: sqlite3.Connection,
    days: Iterable[date] | Literal["all"] | None = None,
    *,
    capabilities: Capabilities | None = None,
    now: int | None = None,
) -> list[str]:
    """Compute and store daily metrics; returns the recomputed local dates.

    ``None`` is incremental: every day from the earliest one with new frames onwards (later
    days depend on earlier ones). ``"all"`` drops stored results first. An iterable
    recomputes exactly those dates.
    """
    stamp = int(time.time()) if now is None else now
    ctx = _Computer(conn, capabilities or Capabilities(), stamp)
    watermark = conn.execute("SELECT COALESCE(MAX(id), 0) FROM raw_frames").fetchone()[0]
    live_watermark = conn.execute("SELECT COALESCE(MAX(id), 0) FROM live_notifications").fetchone()[
        0
    ]
    if days == "all":
        conn.execute("DELETE FROM daily_metrics")
        targets = data_days(conn, ctx.tz, stamp)
    elif days is None:
        first = _first_stale_day(conn, ctx.tz, stamp)
        targets = [d for d in data_days(conn, ctx.tz, stamp) if first is not None and d >= first]
    else:
        targets = sorted(days)
    run_id = conn.execute(
        "INSERT INTO metric_runs (method_version, started_at, status) VALUES (?, ?, 'running')",
        (METHOD_VERSION, stamp),
    ).lastrowid
    status = "failed"
    try:
        for day in targets:
            result = _Day(ctx, day).compute()
            _store(conn, day, result, run_id, stamp)
            # A night is reused by the previous day's computation only; drop older ones.
            ctx._nights = {d: n for d, n in ctx._nights.items() if d > day}
        # An explicit date list says nothing about other new frames: keep the old watermark.
        status = "success" if days is None or days == "all" else "partial"
    finally:
        conn.execute(
            "UPDATE metric_runs SET finished_at = ?, status = ?, details = ? WHERE id = ?",
            (
                int(time.time()),
                status,
                json.dumps({"max_frame_id": watermark, "max_live_id": live_watermark}),
                run_id,
            ),
        )
    return [d.isoformat() for d in targets]


def _store(
    conn: sqlite3.Connection, day: date, result: DayResult, run_id: int | None, stamp: int
) -> None:
    summary = result.summary
    qualities = {key: value["quality"] for key, value in summary["metrics"].items()}
    conn.execute("BEGIN IMMEDIATE")
    try:
        for family, payload, flags in (
            ("day", summary, qualities),
            ("night", result.night, {}),
            ("context", result.context, {}),
        ):
            conn.execute(
                "INSERT OR REPLACE INTO daily_metrics"
                " (date, family, metrics, quality, run_id, computed_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    day.isoformat(),
                    family,
                    json.dumps(payload, allow_nan=False),
                    json.dumps(flags),
                    run_id,
                    stamp,
                ),
            )
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
