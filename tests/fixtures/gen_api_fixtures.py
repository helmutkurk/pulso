"""Generate the API contract artefacts from one schema source.

Single source of truth: the SCHEMAS table below. Running this script writes

* ``web/src/api/types.ts``          TypeScript types (generated from the schemas)
* ``web/src/api/schemas.json``      the same schemas as machine-readable JSON
* ``web/src/api/fixtures/*.json``   deterministic SYNTHETIC responses (30 days)
* the schema reference block of ``docs/api.md`` (between the marker comments)

and validates every fixture against its schema before anything is written.
Everything is invented from a fixed seed; no real data is read or reproduced.

Usage: ``uv run python tests/fixtures/gen_api_fixtures.py`` (the history fixtures are computed
by ``pulso.api.history`` over an invented database).
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import sys
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "web" / "src" / "api"
FIX_DIR = API_DIR / "fixtures"
DOC = ROOT / "docs" / "api.md"
SCIENCE = ROOT / "docs" / "science.md"
SEED = 20261217
# History/report fixtures take the machine zone; pin it so they never reflect the host.
os.environ["TZ"] = "America/Lima"
TZ_NAME = "Europe/Berlin"
TZ = ZoneInfo(TZ_NAME)
METHOD_VERSION = "science_v1"
FIRST_DAY = date(2024, 1, 1)
N_DAYS = 30
NOW_LOCAL = datetime(2024, 1, 30, 20, 15, tzinfo=TZ)  # "now" of the synthetic world

Schema = dict[str, Any]

# --------------------------------------------------------------------------- schema DSL


def _s(t: str, **kw: Any) -> Schema:
    return {"type": t, **kw}


INT = _s("integer")
NUM = _s("number")
STR = _s("string")
BOOL = _s("boolean")
PROB = _s("number", minimum=0, maximum=1)
COUNT = _s("integer", minimum=0)
TRUE = _s("boolean", const=True)
STAGES = ("wake", "light", "deep", "rem")


def null(s: Schema) -> Schema:
    return {**s, "nullable": True}


def enum(*values: str) -> Schema:
    return _s("string", enum=list(values))


def arr(item: Schema) -> Schema:
    return _s("array", items=item)


def ref(name: str) -> Schema:
    return {"$ref": name}


def mapof(item: Schema, keys: str | None = None) -> Schema:
    """String-keyed object; ``keys`` names an enum schema that lists every required key."""
    s = _s("object", additionalProperties=item)
    if keys:
        s["keys"] = keys
    return s


def F(s: Schema, doc: str) -> Schema:
    return {**s, "description": doc}


def obj(fields: dict[str, Schema], doc: str = "", optional: tuple[str, ...] = ()) -> Schema:
    required = [name for name in fields if name not in optional]
    schema = _s("object", properties=fields, required=required, description=doc)
    if optional:
        schema["optional"] = list(optional)
    return schema


QUALITY = ("ok", "low", "insufficient", "unsupported")
EVIDENCE = (
    "standard",
    "validated_elsewhere",
    "experimental",
    "convention",
    "unsupported",
)
GROUPS = (
    "quality",
    "heart_rate",
    "hrv",
    "respiration",
    "sleep",
    "activity",
    "load",
    "energy",
    "fitness",
    "recovery",
    "circadian",
)

# --------------------------------------------------------------------------- metric catalogue source

# (id, name, group, unit, evidence, max_quality, method, inputs, valid_range, refs, limitations)
# Text is condensed from docs/science.md; the section anchor equals the metric id.
_C = tuple[str, str, str, str, str, str, str, list[str], str, list[str], list[str]]
CATALOGUE_ROWS: list[_C] = [
    (
        "wear_minutes",
        "Wear time",
        "quality",
        "min",
        "convention",
        "ok",
        "Seconds with wear_state on or probable_on divided by 60; confirmed, probable, unknown and off minutes are reported separately.",
        ["wear_state"],
        "0 to the length of the local day",
        ["R01"],
        [
            "Not total actual wear when history is missing.",
            "Probable-on is inferred from valid HR only.",
        ],
    ),
    (
        "hr_coverage_pct",
        "HR coverage",
        "quality",
        "%",
        "convention",
        "ok",
        "100 * valid worn HR seconds / elapsed requested seconds; the denominator includes non-wear and missing history.",
        ["hr", "wear_state"],
        "0-100",
        ["R01"],
        ["Availability indicator, not accuracy."],
    ),
    (
        "rr_coverage_pct",
        "RR time coverage",
        "quality",
        "%",
        "convention",
        "ok",
        "History R-R: cleaned RR time (300-2000 ms, step < 200 ms) over elapsed time, times 100. Live runs only: union length of accepted RR intervals over the window.",
        ["rr"],
        "0-100",
        ["R03"],
        [
            "Null when beat timing is unverified.",
            "Overlap is a protocol flag, not extra coverage.",
        ],
    ),
    (
        "rr_artifact_pct",
        "RR artifact share",
        "quality",
        "%",
        "convention",
        "ok",
        "100 * removed intervals / original intervals: history R-R by the range and step filter, live runs by the RR artifact mask.",
        ["rr"],
        "0-100",
        ["R03", "R04"],
        ["Not a diagnosed ectopic burden."],
    ),
    (
        "signal_quality_score",
        "Signal quality score",
        "quality",
        "points",
        "convention",
        "ok",
        "HR coverage percentage for HR; for RR 100 * (accepted interval-union duration / window) * (accepted / original).",
        ["hr", "rr"],
        "0-100",
        ["R01"],
        [
            "Reproducible availability indicator, not ECG signal-to-noise or probability of accuracy."
        ],
    ),
    (
        "hr_min",
        "Minimum HR",
        "heart_rate",
        "bpm",
        "standard",
        "ok",
        "Minimum accepted 1 Hz sample in the interval; at least 60 valid seconds.",
        ["hr"],
        "25-240 accepted",
        ["R01"],
        ["Sensitive to optical artifacts; not resting HR."],
    ),
    (
        "hr_avg",
        "Average HR",
        "heart_rate",
        "bpm",
        "standard",
        "ok",
        "Mean of accepted 1 Hz samples; at least 60 valid seconds.",
        ["hr"],
        "25-240 accepted",
        ["R01"],
        ["Averages only observed seconds, not gaps."],
    ),
    (
        "hr_max",
        "Maximum observed HR",
        "heart_rate",
        "bpm",
        "standard",
        "ok",
        "Maximum accepted 1 Hz sample; at least 60 valid seconds.",
        ["hr"],
        "25-240 accepted",
        ["R01"],
        ["Not physiological maximum HR or a safe exercise limit."],
    ),
    (
        "resting_hr_sleep",
        "Resting HR (sleep)",
        "heart_rate",
        "bpm",
        "experimental",
        "low",
        "Median of per-window medians over non-overlapping 5-min windows inside the main sleep window (all minutes sleep, >=90% HR coverage, no gap >10 s, still wrist); at least 6 windows.",
        ["hr", "sleep_wake_epoch", "orientation_activity"],
        "25-120",
        ["R32"],
        [
            "Sleep is not controlled waking rest.",
            "The lowest nightly sample is never substituted.",
        ],
    ),
    (
        "resting_hr_daytime",
        "Quiet waking HR",
        "heart_rate",
        "bpm",
        "experimental",
        "low",
        "Median HR of qualifying 5-min windows outside sleep, 30 min after exercise excluded, >=90% HR/motion coverage.",
        ["hr", "orientation_activity"],
        "25-120",
        ["R32"],
        ["Posture, caffeine and stress shift it; never mixed with the sleep series."],
    ),
    (
        "hrmax_estimate",
        "Maximum HR estimate",
        "heart_rate",
        "bpm",
        "validated_elsewhere",
        "ok",
        "Tanaka: 208 - 0.7 * age (age 18-81); optional Gulati: 206 - 0.88 * age; a user override replaces both.",
        ["profile.birth_date", "profile.hrmax_override"],
        "about 130-200",
        ["R05", "R06"],
        [
            "Substantial individual prediction error.",
            "Never derived from a daily maximum.",
        ],
    ),
    (
        "rmssd",
        "RMSSD (nocturnal)",
        "hrv",
        "ms",
        "validated_elsewhere",
        "low",
        "Median over the main sleep window of 5-min RMSSD; each window uses successive 300-2000 ms history R-R pairs with |difference| < 200 ms (>=10 pairs); >=6 windows. Method of LeonardSEO wearable5.0.",
        ["rr", "sleep_window"],
        ">=0; commonly 5-200",
        ["R01", "R02", "R50"],
        [
            "Pulse-derived HRV estimate from optical data, not ECG.",
            "External validation: one WHOOP 5.0 owner, 31 nights, 1.69 ms from WHOOP's HRV (r 0.91); not a clinical validation.",
            "Affected by respiration, ectopy and optical errors.",
        ],
    ),
    (
        "ln_rmssd",
        "ln RMSSD",
        "hrv",
        "ln(ms)",
        "validated_elsewhere",
        "low",
        "ln(RMSSD / 1 ms); RMSSD = 0 gives null (zero_variability).",
        ["rmssd"],
        "often 1.6-5.3",
        ["R30", "R31", "R50"],
        ["Same limits as RMSSD."],
    ),
    (
        "sdnn",
        "SDNN (nocturnal)",
        "hrv",
        "ms",
        "experimental",
        "low",
        "Median over the RMSSD windows of the sample standard deviation (n-1) of cleaned history R-R intervals.",
        ["rr", "rr_artifact_mask"],
        "often 5-200",
        ["R01", "R02"],
        ["Five-minute SDNN is not interchangeable with 24-hour SDNN."],
    ),
    (
        "pnn50",
        "pNN50 (nocturnal)",
        "hrv",
        "%",
        "experimental",
        "low",
        "Median over the RMSSD windows of 100 * count(|x_j - x_i| > 50 ms) / number of successive pairs (strict >).",
        ["rr", "rr_artifact_mask"],
        "0-100",
        ["R01", "R02"],
        ["Strongly age and breathing dependent."],
    ),
    (
        "respiratory_rate_sleep",
        "Respiratory rate (sleep)",
        "respiration",
        "breaths/min",
        "validated_elsewhere",
        "low",
        "Per 60 s of beat time, the f^2-weighted DFT peak (0.1-0.5 Hz) of the 4-Hz resampled, detrended, Hann-windowed R-R tachogram; nightly median of >=10 windows in the main sleep window. Method of LeonardSEO wearable5.0.",
        ["rr", "sleep_window"],
        "6-30 detectable",
        ["R12", "R13", "R50"],
        [
            "Estimated from respiratory sinus arrhythmia, not airflow.",
            "External validation: one WHOOP 5.0 owner, 31 nights, 0.17 breaths/min from WHOOP's value (r 0.86); not a clinical validation.",
        ],
    ),
    (
        "sleep_window",
        "Main sleep window",
        "sleep",
        "unix s",
        "experimental",
        "low",
        "Onset and final awakening of the main sleep period estimated from wrist angle change and HR corroboration.",
        ["accel", "hr"],
        "up to 14 h",
        ["R14", "R15"],
        [
            "No bed-time diary: time in bed is unknown.",
            "Quiet wake can be classified as sleep.",
        ],
    ),
    (
        "sleep_wake_epoch",
        "Sleep/wake epochs",
        "sleep",
        "state",
        "experimental",
        "low",
        "One-minute labels sleep, wake or unknown from sustained wrist inactivity (>=5 min of angle change <=5 deg) and HR <= 60th percentile + 5 bpm. No stages.",
        ["accel", "hr"],
        "sleep | wake | unknown",
        ["R14", "R17"],
        [
            "This binary method does not compute stages; the separate PSG-trained estimate is experimental.",
            "Naps outside candidate windows may be missed.",
        ],
    ),
    (
        "total_sleep_time",
        "Total sleep time",
        "sleep",
        "min",
        "experimental",
        "low",
        "Sum of sleep-labelled minutes inside the main sleep window.",
        ["sleep_wake_epoch", "sleep_window"],
        "0-840",
        ["R14"],
        ["Immobility-based estimate."],
    ),
    (
        "sleep_onset_latency",
        "Sleep onset latency",
        "sleep",
        "min",
        "experimental",
        "low",
        "(onset - bed_time) / 60; requires an explicitly supplied bed time.",
        ["sleep_window", "diary.bed_time"],
        ">=0",
        ["R14"],
        ["Unsupported without a bed-time entry."],
    ),
    (
        "wake_after_sleep_onset",
        "Wake after sleep onset",
        "sleep",
        "min",
        "experimental",
        "low",
        "Wake minutes in [onset, final awakening).",
        ["sleep_wake_epoch"],
        ">=0",
        ["R14"],
        ["Unknown minutes widen the range."],
    ),
    (
        "sleep_efficiency",
        "Sleep efficiency (time in bed)",
        "sleep",
        "%",
        "experimental",
        "low",
        "100 * sleep minutes in bed / (rise_time - bed_time); needs both diary boundaries.",
        ["sleep_wake_epoch", "diary.bed_time", "diary.rise_time"],
        "0-100",
        ["R14"],
        ["Unsupported without a diary entry; see sleep_maintenance_efficiency."],
    ),
    (
        "sleep_maintenance_efficiency",
        "Sleep maintenance efficiency",
        "sleep",
        "%",
        "experimental",
        "low",
        "100 * sleep minutes in [onset, final awakening) / elapsed minutes of that interval.",
        ["sleep_wake_epoch", "sleep_window"],
        "0-100",
        ["R14"],
        ["Not the same as time-in-bed efficiency."],
    ),
    (
        "sleep_midpoint",
        "Sleep midpoint",
        "sleep",
        "min since local midnight",
        "experimental",
        "low",
        "onset + (final awakening - onset) / 2, shown as local clock time; value is minutes after local midnight of the wake-up day.",
        ["sleep_window"],
        "0-1440",
        ["R14"],
        ["Interval midpoint, not the median sleep minute."],
    ),
    (
        "sleep_duration_24h",
        "Sleep duration (24 h)",
        "sleep",
        "min",
        "experimental",
        "low",
        "Sleep minutes in the noon-to-noon accounting interval ending at noon of the wake-up day, each minute once, naps included.",
        ["sleep_wake_epoch"],
        "0 to interval length",
        ["R14", "R19"],
        ["Requires >=90% known labels."],
    ),
    (
        "sleep_regularity_index",
        "Sleep regularity index",
        "sleep",
        "points",
        "validated_elsewhere",
        "low",
        "200 * A / N - 100 over minute pairs 24 h apart in a trailing 7 x 24 h window (A = equal labels, N = known pairs).",
        ["sleep_wake_epoch"],
        "-100 to 100",
        ["R18"],
        [
            "Regularity of timing, not adequacy of duration.",
            "Needs >=5 of 6 adjacent day pairs with >=80% paired minutes.",
        ],
    ),
    (
        "sleep_target",
        "Personal sleep target",
        "sleep",
        "min",
        "convention",
        "low",
        "Configured adult personal target, default 480 min; age >=18 required.",
        ["profile.birth_date", "profile.sleep_target_min"],
        "420-540",
        [],
        [
            "Pulso convention, not WHOOP-equivalent or measured biological need.",
            "Sleep classification uncertainty propagates; missing inputs yield null.",
        ],
    ),
    (
        "sleep_debt",
        "Decayed sleep debt estimate",
        "sleep",
        "min",
        "convention",
        "low",
        "Sum of 0.5**k * max(target - main-night TST[d-1-k], 0), k=0..6; all seven prior nights required.",
        ["total_sleep_time", "sleep_target"],
        "0-1071.5625",
        [],
        [
            "Pulso convention, not WHOOP-equivalent or measured biological need.",
            "Sleep classification uncertainty propagates; missing inputs yield null.",
        ],
    ),
    (
        "sleep_need",
        "Adjusted sleep target",
        "sleep",
        "min",
        "convention",
        "low",
        "Personal target + min(decayed sleep debt, 60 min).",
        ["sleep_target", "sleep_debt"],
        "420-600",
        [],
        [
            "Pulso convention, not WHOOP-equivalent or measured biological need.",
            "Sleep classification uncertainty propagates; missing inputs yield null.",
        ],
    ),
    (
        "sleep_performance",
        "Sleep performance estimate",
        "sleep",
        "%",
        "convention",
        "low",
        "100 * min(main-night TST / adjusted sleep target, 1).",
        ["total_sleep_time", "sleep_need"],
        "0-100",
        [],
        [
            "Pulso convention, not WHOOP-equivalent or measured biological need.",
            "Sleep classification uncertainty propagates; missing inputs yield null.",
        ],
    ),
    (
        "sleep_window_efficiency",
        "Sleep efficiency (window-based estimate)",
        "sleep",
        "%",
        "convention",
        "low",
        "100 * known sleep duration / elapsed detected window duration; >=90% known, no unknown run >5 min, at least one sleep minute; boundary minutes weighted by overlap.",
        ["sleep_wake_epoch", "sleep_window"],
        "0-100",
        [],
        [
            "Pulso convention: detected window is not time in bed; quiet wake inflates efficiency.",
            "Unknown minutes remain in the denominator; classification is unvalidated.",
        ],
    ),
    (
        "sleep_component",
        "Sleep goal fraction",
        "sleep",
        "points",
        "convention",
        "ok",
        "100 * clip(sleep_duration_24h / sleep_target, 0, 1).",
        ["sleep_duration_24h", "profile.sleep_target_min"],
        "0-100",
        ["R19"],
        ["Pulso convention; not stages, quality or biological need."],
    ),
    (
        "sleep_shortfall_7d",
        "Sleep shortfall (7 days)",
        "sleep",
        "min",
        "convention",
        "low",
        "sum over the last 7 completed days of max(0, target - sleep_duration_24h); all seven days required.",
        ["sleep_duration_24h", "profile.sleep_target_min"],
        "0-3780",
        ["R19"],
        ["Not a physiological sleep-debt model; surplus does not repay a deficit."],
    ),
    (
        "moderate_activity_minutes",
        "Moderate activity",
        "activity",
        "min",
        "experimental",
        "ok",
        "Minutes with HR reserve fraction 0.40 <= r < 0.60 over eligible observed seconds.",
        ["hr", "profile.hrmax", "profile.hrrest"],
        "0 to observed duration",
        ["R22"],
        ["HR rises with heat, stress, illness and medication; low-HR strength work is missed."],
    ),
    (
        "vigorous_activity_minutes",
        "Vigorous activity",
        "activity",
        "min",
        "experimental",
        "ok",
        "Minutes with HR reserve fraction 0.60 <= r <= 1.00.",
        ["hr", "profile.hrmax", "profile.hrrest"],
        "0 to observed duration",
        ["R22"],
        ["Same limits as moderate activity."],
    ),
    (
        "mvpa_minutes",
        "Moderate-to-vigorous minutes",
        "activity",
        "min",
        "experimental",
        "ok",
        "moderate + vigorous minutes, no double weighting.",
        ["moderate_activity_minutes", "vigorous_activity_minutes"],
        ">=0",
        ["R21", "R22"],
        ["Null (not zero) when the day is incomplete."],
    ),
    (
        "sedentary_proxy_minutes",
        "Low-motion waking time",
        "activity",
        "min",
        "experimental",
        "low",
        "Waking minutes with orientation activity <= 1 deg and median reserve fraction < 0.40.",
        ["sleep_wake_epoch", "orientation_activity", "hr"],
        "0 to waking minutes",
        ["R20", "R21"],
        ["Wrist data cannot tell sitting from quiet standing."],
    ),
    (
        "trimp_integrated",
        "Integrated HR load",
        "load",
        "AU",
        "experimental",
        "low",
        "sum over accepted seconds of (1/60) * r_t * a * exp(b * r_t); male a = 0.64, b = 1.92; female a = 0.86, b = 1.67.",
        ["hr", "profile.sex", "profile.hrmax", "profile.hrrest"],
        ">=0",
        ["R23", "R24"],
        ["Pulso adaptation of the Banister TRIMP; not comparable with other products."],
    ),
    (
        "session_strain",
        "Session strain (Pulso convention)",
        "load",
        "points",
        "convention",
        "low",
        "min(21, 21 * ln(1 + L / 20) / ln(16)); L is session integrated TRIMP.",
        ["trimp_integrated"],
        "0-21",
        [],
        [
            "Pulso convention: 300 AU anchor; not additive or comparable to daily strain.",
            "HR-based estimate, not muscular load; inherits session coverage gates.",
        ],
    ),
    (
        "daily_strain",
        "Strain (Pulso convention)",
        "load",
        "points",
        "convention",
        "low",
        "min(21, 21 * ln(1 + L / 20) / ln(1 + 500 / 20)) with L = trimp_integrated.",
        ["trimp_integrated"],
        "0-21",
        ["R23", "R24"],
        [
            "500 AU is a display anchor chosen by Pulso, not a physiological maximum.",
            "Needs >=20 h wear and >=90% HR coverage; otherwise observed-portion only.",
        ],
    ),
    (
        "acute_chronic_workload_ratio",
        "Acute:chronic workload ratio",
        "load",
        "ratio",
        "convention",
        "low",
        "mean(L[d-6..d]) / mean(L[d-34..d-7]); needs 35 complete calendar days.",
        ["trimp_integrated"],
        ">=0",
        ["R26"],
        [
            "No safe zone or injury-risk meaning is implied.",
            "Ratio artifacts are documented in the literature.",
        ],
    ),
    (
        "resting_energy_expenditure",
        "Resting energy expenditure",
        "energy",
        "kcal/day",
        "validated_elsewhere",
        "ok",
        "Mifflin-St Jeor: 10 * kg + 6.25 * cm - 5 * age + s (s = 5 male, -161 female).",
        ["profile"],
        "about 800-3000",
        ["R28"],
        ["Predicts REE, not measured BMR."],
    ),
    (
        "exercise_energy_gross",
        "Exercise energy (gross)",
        "energy",
        "kcal",
        "experimental",
        "low",
        "Keytel model without VO2max, summed over eligible exercise seconds (male kJ/min = -55.0969 + 0.6309 * HR + 0.1988 * kg + 0.2017 * age).",
        ["hr", "profile"],
        ">=0",
        ["R27"],
        [
            "Estimate for steady aerobic exercise at 57-90% HRmax only.",
            "Not total daily energy expenditure.",
        ],
    ),
    (
        "vo2max_hr_ratio",
        "VO2max estimate (HR ratio)",
        "fitness",
        "mL/kg/min",
        "validated_elsewhere",
        "low",
        "15.3 * HRmax / HRrest.",
        ["profile.hrmax", "profile.hrrest"],
        "display range 15-90",
        ["R29"],
        [
            "Validated in 46 well-trained men; other adults are extrapolation.",
            "Not measured aerobic capacity.",
        ],
    ),
    (
        "ln_rmssd_deviation",
        "HRV deviation",
        "recovery",
        "ln(ms)",
        "convention",
        "low",
        "ln RMSSD today minus the mean of >=5 valid nights in the preceding 7 days; percent difference = 100 * (exp(delta) - 1).",
        ["ln_rmssd"],
        "unbounded",
        ["R30", "R31"],
        ["Smallest-worthwhile-change band is a Pulso convention."],
    ),
    (
        "resting_hr_deviation",
        "Resting HR deviation",
        "recovery",
        "bpm",
        "convention",
        "low",
        "Sleep resting HR today minus the mean of >=5 prior sleep values in the preceding 7 days.",
        ["resting_hr_sleep"],
        "signed",
        ["R32"],
        ["Never mixed with daytime resting HR."],
    ),
    (
        "readiness_score",
        "Readiness (Pulso convention)",
        "recovery",
        "points",
        "convention",
        "low",
        "0.50 * hrv_component + 0.20 * rhr_component + 0.30 * sleep_component, with component = clip(70 +/- 15 * z, 0, 100).",
        ["ln_rmssd", "resting_hr_sleep", "sleep_component"],
        "0-100",
        ["R19", "R30", "R31", "R32"],
        [
            "All constants and weights are design choices, not an outcome-validated model.",
            "Does not detect overtraining or prescribe rest.",
        ],
    ),
    (
        "unusual_pattern_flag",
        "Unusual pattern flag",
        "recovery",
        "flag",
        "experimental",
        "low",
        "True when RHR, lnRMSSD and respiratory rate all deviate from the 28-day baseline (z thresholds and minimum deltas) on two consecutive days.",
        ["resting_hr_sleep", "ln_rmssd", "respiratory_rate_sleep"],
        "true | false | unknown",
        ["R35", "R36"],
        [
            "Never a diagnosis; sleep, exercise, alcohol and stress also move these signals.",
            "Unknown is not reassurance.",
        ],
    ),
    (
        "hr_cosinor_mesor",
        "24 h HR mesor",
        "circadian",
        "bpm",
        "standard",
        "ok",
        "Intercept M of the cosinor fit HR(t) = M + b cos(2 pi t / 24) + c sin(2 pi t / 24) over 288 five-minute bins.",
        ["hr"],
        "25-240",
        ["R33"],
        ["Daily activity, exercise and sleep mask endogenous phase."],
    ),
    (
        "hr_cosinor_amplitude",
        "24 h HR amplitude",
        "circadian",
        "bpm",
        "standard",
        "ok",
        "sqrt(b^2 + c^2), half peak-to-trough.",
        ["hr"],
        ">=0, often 0-30",
        ["R33"],
        ["No health cutoff."],
    ),
    (
        "hr_cosinor_acrophase",
        "24 h HR peak time",
        "circadian",
        "h",
        "standard",
        "low",
        "(atan2(c, b) mod 2 pi) * 24 / (2 pi): local hour of the fitted peak.",
        ["hr"],
        "[0, 24)",
        ["R33"],
        ["Withheld (weak_rhythm) when amplitude < 1 bpm or R^2 < 0.10."],
    ),
    (
        "interdaily_stability",
        "Interdaily stability",
        "circadian",
        "ratio",
        "validated_elsewhere",
        "low",
        "N * sum_h (mean_h - mean)^2 / (p * D) over hourly activity means across the trailing 7 complete days.",
        ["orientation_activity"],
        "0-1",
        ["R34"],
        ["Not a sleep-stage or fragmentation index."],
    ),
    (
        "intradaily_variability",
        "Intradaily variability",
        "circadian",
        "ratio",
        "validated_elsewhere",
        "low",
        "N * sum (x_i - x_(i-1))^2 / ((N - 1) * D) over consecutive hourly means in the trailing 7 days.",
        ["orientation_activity"],
        ">=0, often 0-2",
        ["R34"],
        ["Hourly wrist activity only."],
    ),
    (
        "hr_zone_minutes",
        "Minutes per HR zone",
        "heart_rate",
        "min",
        "convention",
        "ok",
        "Minutes of accepted HR in Karvonen reserve buckets below_zone, zone_1 [0.5,0.6) ... zone_5 [0.9,1.0], above_reference, plus an unknown bucket.",
        ["hr", "profile.hrmax", "profile.hrrest"],
        "0 to observed duration",
        ["R07", "R22"],
        ["Pulso's five zone labels are a convention, not lactate or ventilatory zones."],
    ),
    (
        "heart_rate_recovery_60s",
        "HR recovery after exercise (60 s)",
        "heart_rate",
        "bpm",
        "experimental",
        "low",
        "median(HR[t0-5, t0)) - median(HR[t0+55, t0+65)) after an identifiable exercise stop t0.",
        ["hr", "orientation_activity"],
        "commonly 0-80, negative kept",
        ["R08"],
        ["Do not apply the published mortality cutoff or any prognosis to passive data."],
    ),
    (
        "wear_state",
        "Wear state",
        "quality",
        "state",
        "convention",
        "ok",
        "Per-second on, probable_on, off or unknown from decoded on/off events; valid HR alone gives probable_on.",
        ["events", "hr"],
        "categorical",
        ["R01"],
        ["Motionless sleep never implies off."],
    ),
    (
        "rr_artifact_mask",
        "RR artifact mask",
        "quality",
        "flag",
        "validated_elsewhere",
        "ok",
        "Interval-level detection of implausible or ectopic-like beats following published artifact-correction methods.",
        ["rr"],
        "per interval",
        ["R03", "R04"],
        ["Requires verified interval ordering."],
    ),
]

CATALOGUE_ROWS.append(
    (
        "sleep_stage_estimate",
        "Estimated sleep stages — experimental",
        "sleep",
        "stage",
        "experimental",
        "low",
        "30-s PSG-trained multinomial logistic regression and training-label HMM; "
        "32 HR/orientation/time features, subject-held-out validation, confidence abstention. "
        "Unavailable until matching trained weights and a measured evaluation exist.",
        ["hr", "verified_per_second_axes", "sleep_window", "evaluated_model_artifact"],
        "wake | light (N1+N2) | deep (N3) | rem | unknown; probabilities 0-1",
        ["R17", "R37", "R43", "R45", "R46"],
        [
            "Apple Watch PSG training does not validate WHOOP estimates.",
            "No EEG or RR features; quiet wake and sleep stages may be confused.",
            "Experimental estimate, not a diagnosis. Synthetic examples are not validation.",
        ],
    )
)

CATALOGUE_ROWS.extend(
    [
        (
            "skin_temperature_index",
            "Skin temperature (sleep)",
            "respiration",
            "°C",
            "validated_elsewhere",
            "low",
            "Mean of worn F73/100 °C readings (5-45 °C) in the completed main sleep window; >=1800 seconds and >=70% window coverage.",
            ["F73 raw word", "wear_state", "sleep_window"],
            "5-45 °C; usually 31-36",
            ["R48", "R50"],
            [
                "Wrist skin-sensor reading, not core temperature; not fever detection.",
                "External validation: one WHOOP 5.0 owner, 29 nights, 0.10 °C from WHOOP's skin temperature (r 0.89); no reference thermometer.",
                "Room temperature, fit and experimental sleep boundaries affect it.",
            ],
        ),
        (
            "skin_temperature_deviation",
            "Skin temperature deviation",
            "respiration",
            "°C",
            "convention",
            "low",
            "Nightly skin temperature minus median of prior 14 calendar nights; minimum 7 valid nights, excluding today.",
            ["skin_temperature_index", "prior 14 nights"],
            "-15 to +15 °C",
            ["R48"],
            [
                "Pulso convention baseline; not fever detection or a diagnosis.",
                "Environment, fit, sensor drift and experimental sleep boundaries affect changes.",
                "Physiology context: Krauchi and Wirz-Justice 1994, DOI 10.1152/ajpregu.1994.267.3.R819; not validation of this deviation.",
            ],
        ),
    ]
)

CATALOGUE_ROWS.append(
    (
        "autonomic_load_still",
        "Autonomic load while still",
        "recovery",
        "points",
        "convention",
        "low",
        "Per 300-s still waking window: score = 0.5*min(max(0, median HR - sleep RHR)/30, 1) + 0.5*min(max(0, lnRMSSD baseline - ln RMSSD)/ln 2, 1); levels at 0.25/0.50/0.75; daily value = 100 * mean score; needs >=3 scored windows and >=50% of still windows.",
        ["hr", "orientation", "wear_state", "live_rr", "resting_hr_sleep", "ln_rmssd_baseline_7d"],
        "0-100 points; window levels Low, Moderate, Elevated, High",
        ["R49", "R01", "R02"],
        [
            "Pulso convention, not WHOOP-equivalent; not psychological stress or a diagnosis.",
            "Awake HR and RMSSD normally differ from sleep; Moderate can be a usual waking state.",
            "Posture, caffeine, heat, illness, speaking and recent exercise move both terms; needs live RR.",
        ],
    )
)

CATALOGUE_ROWS.append(
    (
        "spo2_sleep",
        "Blood oxygen (sleep)",
        "respiration",
        "%",
        "validated_elsewhere",
        "low",
        "Mean over the main sleep window of the strap's own SpO2 windows (F82, 30 s every 1200 s during sleep): per window the median of 70-100 values, >=5 valid seconds. Method of LeonardSEO wearable5.0.",
        ["F82 raw byte", "sleep_window"],
        "70-100 %",
        ["R50"],
        [
            "External validation: one WHOOP 5.0 owner, 31 nights, 0.72 % from WHOOP's value (r 0.81); not a clinical oximeter comparison.",
            "Two nights of another strap moved opposite to the app value; unexplained.",
            "Not a diagnosis of sleep apnea or any respiratory condition.",
        ],
    )
)

from pulso.analytics.catalog import CATALOGUE as _REAL_CATALOGUE  # noqa: E402
from pulso.analytics.catalog import POPULATION_NORMS  # noqa: E402
from pulso.analytics.reference import annotate_metrics, reference_for  # noqa: E402

for _id in (
    "day_strain_estimate",
    "session_strain_estimate",
    "sleep_need_estimate",
    "sleep_performance_estimate",
    "recovery_estimate",
):
    _c = _REAL_CATALOGUE[_id]
    CATALOGUE_ROWS.append(
        (
            _id,
            _c["name"],
            _c["group"],
            _c["unit"],
            _c["evidence"],
            _c["max_quality"],
            _c["method"],
            _c["inputs"],
            _c["valid_range"],
            [x["key"] for x in _c["citations"]],
            _c["limitations"],
        )
    )

DAILY_IDS = [
    r[0]
    for r in CATALOGUE_ROWS
    if r[0]
    not in (
        "session_strain",
        "session_strain_estimate",
        "sleep_window",
        "sleep_wake_epoch",
        "sleep_stage_estimate",
        "hr_zone_minutes",
        "heart_rate_recovery_60s",
        "wear_state",
        "rr_artifact_mask",
    )
]
ALL_IDS = [r[0] for r in CATALOGUE_ROWS]
TREND_IDS = [
    "readiness_score",
    "recovery_estimate",
    "day_strain_estimate",
    "sleep_performance_estimate",
    "rmssd",
    "resting_hr_sleep",
    "respiratory_rate_sleep",
    "sleep_duration_24h",
    "sleep_maintenance_efficiency",
    "daily_strain",
    "mvpa_minutes",
    "vo2max_hr_ratio",
]
TREND_BASELINE_FLOOR = {
    "resting_hr_sleep": 2.0,
    "rmssd": 0.05,
    "respiratory_rate_sleep": 1.0,
}

REASON = obj(
    {
        "code": F(STR, "Stable snake_case code, e.g. rr_order_or_timing_unverified."),
        "text": F(
            STR,
            "English sentence for the UI, specific about the threshold and what was found.",
        ),
    }
)

ZONE_MIN = obj(
    {
        "below_zone": NUM,
        "zone_1": NUM,
        "zone_2": NUM,
        "zone_3": NUM,
        "zone_4": NUM,
        "zone_5": NUM,
        "above_reference": NUM,
        "unknown": F(NUM, "Minutes with no valid HR (also non-wear)."),
    },
    "Minutes per Karvonen reserve bucket (one decimal).",
)

HISTORY_HEAD: dict[str, Schema] = {
    "period": enum("7d", "30d", "90d", "1y", "all", "custom", "week", "month"),
    "from": STR,
    "to": STR,
    "timezone": STR,
    "first_data_date": STR,
    "previous_range": null(ref("HistorySpan")),
    "last_year_range": null(ref("HistorySpan")),
    "stale_days": F(COUNT, "Stored days that predate a metric; 'pulso recompute' fills them."),
}

ALARM_DAY = enum("mon", "tue", "wed", "thu", "fri", "sat", "sun")

SYNC_ALERT = F(
    null(enum("reminder", "warning", "critical")),
    "Age of the last COMPLETE sync: over 24 h, 72 h or 168 h; null when fresher or unknown.",
)

SCHEMAS: dict[str, Schema] = {
    "CycleUpdate": obj({"cycle_day": _s("integer", minimum=1, maximum=366)}),
    "CycleSensor": obj({"value": null(NUM), "quality": ref("Quality"), "reason": STR}),
    "CyclePoint": obj(
        {
            "date": STR,
            "cycle_day": null(_s("integer", minimum=1, maximum=366)),
            "resting_hr": ref("CycleSensor"),
            "skin_index": ref("CycleSensor"),
        }
    ),
    "CycleLog": obj(
        {
            "date": STR,
            "from": STR,
            "to": STR,
            "timezone": STR,
            "why": STR,
            "points": arr(ref("CyclePoint")),
        }
    ),
    "JournalAssociation": obj(
        {
            "n_yes": COUNT,
            "n_no": COUNT,
            "mean_yes": null(NUM),
            "mean_no": null(NUM),
            "difference": null(NUM),
            "p_value": null(PROB),
            "cliffs_delta": null(NUM),
            "quality": enum("low", "insufficient"),
            "reason": STR,
        }
    ),
    "JournalHabit": obj(
        {
            "id": INT,
            "name": STR,
            "answer": null(BOOL),
            "amount": null(NUM),
            "unit": null(STR),
            "association": ref("JournalAssociation"),
        }
    ),
    "Journal": obj(
        {
            "date": STR,
            "from": STR,
            "to": STR,
            "timezone": STR,
            "why": STR,
            "limitation": STR,
            "items": arr(ref("JournalHabit")),
        }
    ),
    "AlarmWrite": obj(
        {
            "time": F(STR, "HH:MM, 24 hours, local to the profile time zone."),
            "days": F(arr(ALARM_DAY), "Weekdays of a repeating alarm; empty for a one-off alarm."),
            "once_date": F(null(STR), "YYYY-MM-DD of a one-off alarm; null when repeating."),
            "label": F(STR, "At most 60 printable characters, may be empty."),
            "duration_s": F(_s("integer", minimum=5, maximum=60), "Vibration length in seconds."),
            "snooze_minutes": _s("integer", minimum=1, maximum=60),
            "snooze_repeats": _s("integer", minimum=0, maximum=5),
            "enabled": BOOL,
        },
        "Exactly one of days (non-empty) or once_date is set.",
    ),
    "AlarmItem": obj(
        {
            "id": INT,
            "label": STR,
            "time": STR,
            "days": arr(ALARM_DAY),
            "once_date": null(STR),
            "enabled": BOOL,
            "duration_s": _s("integer", minimum=5, maximum=60),
            "snooze_minutes": _s("integer", minimum=1, maximum=60),
            "snooze_repeats": _s("integer", minimum=0, maximum=5),
            "next_at": F(null(INT), "Next occurrence (unix seconds); null when disabled or past."),
            "status": F(
                enum("armed", "pending", "failed", "waiting", "disabled", "expired"),
                "armed: the strap holds it. pending: not armed yet (strap not in range). "
                "failed: the strap or clock refused it. waiting: a later alarm or more than "
                "7 days ahead.",
            ),
            "status_reason": null(STR),
            "armed_for": F(null(INT), "Occurrence (unix seconds) the strap was armed for."),
        }
    ),
    "AlarmNext": obj({"alarm_id": INT, "at": INT, "label": STR}),
    "AlarmArmed": obj({"alarm_id": null(INT), "at": INT}),
    "AlarmList": obj(
        {
            "timezone": STR,
            "alarms": arr(ref("AlarmItem")),
            "next": null(ref("AlarmNext")),
            "armed": F(
                null(ref("AlarmArmed")),
                "Pulso's own record of what it armed; the strap cannot be read back.",
            ),
            "note": STR,
        }
    ),
    "AlarmAction": obj(
        {
            "ok": BOOL,
            "outcome": F(
                enum(
                    "ok",
                    "unchanged",
                    "not_in_range",
                    "connection_failed",
                    "clock_skew",
                    "clock_unreadable",
                    "no_response",
                    "rejected",
                    "invalid",
                ),
                "unchanged: the strap already held the right alarm; nothing was written.",
            ),
            "message": STR,
        }
    ),
    "HabitCreate": obj({"name": STR}),
    "HabitAnswer": {
        **obj({"answer": null(BOOL), "amount": null(NUM), "unit": null(STR)}),
        "required": ["answer"],
    },
    "Quality": F(enum(*QUALITY), "Data/method suitability, never medical certainty."),
    "Evidence": F(enum(*EVIDENCE), "Evidence label from docs/science.md section 1."),
    "MetricId": F(enum(*ALL_IDS), "Metric id; equals the section anchor on the Science screen."),
    "DailyMetricId": F(enum(*DAILY_IDS), "Metric ids present in every day summary."),
    "MetricGroup": enum(*GROUPS),
    "Reason": REASON,
    "ApiError": obj(
        {
            "error": obj(
                {
                    "code": F(
                        enum(
                            "bad_request",
                            "not_found",
                            "conflict",
                            "validation_error",
                            "too_many_points",
                            "sync_running",
                            "ack_required",
                            "internal",
                        ),
                        "Machine-readable code.",
                    ),
                    "message": STR,
                    "details": F(null(STR), "Optional extra context."),
                }
            )
        },
        "Body of every non-2xx response.",
    ),
    "Health": obj(
        {
            "status": enum("ok"),
            "version": F(STR, "Pulso version."),
            "schema_version": F(INT, "Database schema version."),
            "method_version": F(STR, "Metric method version, e.g. science_v1."),
            "api_version": F(INT, "Contract version; 1 for this document."),
        }
    ),
    "Profile": obj(
        {
            "birth_date": F(
                null(STR),
                "YYYY-MM-DD; age = completed years on the reporting date. Null makes age-based metrics unsupported.",
            ),
            "sex": F(
                null(enum("male", "female")),
                "Selects published coefficient sets; never inferred. Null makes sex-specific equations null.",
            ),
            "height_cm": F(null(NUM), "120-230."),
            "weight_kg": F(null(NUM), "30-250."),
            "hrmax_override": F(
                null(INT), "User-supplied HRmax, 80-230 bpm; null = use the estimate."
            ),
            "hrrest_override": F(
                null(INT), "User-supplied HRrest, 25-120 bpm; must be below HRmax."
            ),
            "hrmax_formula": F(enum("tanaka", "gulati"), "Estimate used when no override is set."),
            "sleep_target_min": F(
                INT, "Sleep target in minutes, 420-540 (convention default 480)."
            ),
            "timezone": F(
                STR,
                "IANA zone defining local days; changing it triggers recomputation.",
            ),
            "units": enum("metric", "imperial"),
            "theme": enum("system", "light", "dark"),
            "updated_at": F(null(INT), "Unix seconds UTC of the last change."),
        },
        "Settings of the single local user. PUT replaces the whole object (all fields required except updated_at, which the server sets).",
    ),
    "ProfileUpdate": obj(
        {
            "birth_date": null(STR),
            "sex": null(enum("male", "female")),
            "height_cm": null(NUM),
            "weight_kg": null(NUM),
            "hrmax_override": null(INT),
            "hrrest_override": null(INT),
            "hrmax_formula": enum("tanaka", "gulati"),
            "sleep_target_min": INT,
            "timezone": STR,
            "units": enum("metric", "imperial"),
            "theme": enum("system", "light", "dark"),
        },
        "PUT /api/profile body: Profile without updated_at.",
    ),
    "Device": obj(
        {
            "id": F(STR, "Local label (e.g. device-1); never a MAC address or serial."),
            "name": F(STR, "Display name."),
            "model": F(STR, "Model string, e.g. WHOOP 5.0."),
            "firmware": F(null(STR), "Firmware version string if read."),
            "firmware_reason": null(STR),
            "battery_received_ms": null(INT),
            "battery_source": null(STR),
            "battery_quality": enum("historical", "unavailable"),
            "battery_reason": STR,
            "battery_pct": F(null(NUM), "0-100, one decimal; null if never read."),
            "battery_read_at": F(null(INT), "Unix seconds UTC of the battery reading."),
            "first_seen": INT,
            "last_seen": F(INT, "Unix seconds UTC of the last connection."),
            "last_sync_at": F(null(INT), "Unix seconds UTC of the last successful sync."),
            "first_data_ts": F(null(INT), "Earliest stored record timestamp."),
            "last_data_ts": F(null(INT), "Latest stored record timestamp."),
        }
    ),
    "DeviceList": obj({"devices": arr(ref("Device"))}),
    "ResearchRow": obj(
        {
            "id": INT,
            "device_id": STR,
            "packet_type": INT,
            "record_time": null(INT),
            "received_ms": INT,
            "channel": null(STR),
            "decoder_version": STR,
            "kind": STR,
            "quality": enum("research"),
            "fields": mapof(STR),
        }
    ),
    "Research": obj(
        {"items": arr(ref("ResearchRow")), "next_before": null(INT), "limitation": STR}
    ),
    "DeviceStates": obj(
        {"charging": null(BOOL), "wear": null(BOOL), "pack": null(BOOL), "live": null(BOOL)}
    ),
    "DeviceEvent": obj(
        {
            "id": INT,
            "event_number": INT,
            "name": null(STR),
            "record_time": null(INT),
            "received_ms": INT,
            "channel": null(STR),
            "quality": enum("uncertain", "annotation"),
            "reason": STR,
            "states": ref("DeviceStates"),
        }
    ),
    "DeviceTimeline": obj(
        {
            "device_id": STR,
            "items": arr(ref("DeviceEvent")),
            "states": ref("DeviceStates"),
            "limitation": STR,
        }
    ),
    "SyncBoundary": obj(
        {
            "id": INT,
            "received": INT,
            "expected_word": null(INT),
            "end_token": null(STR),
            "reject_reason": null(STR),
            "committed_ms": INT,
            "acked_ms": null(INT),
        }
    ),
    "SyncAttempt": obj(
        {
            "id": INT,
            "started_ms": INT,
            "finished_ms": null(INT),
            "outcome": STR,
            "integrity_errors": INT,
            "boundaries": arr(ref("SyncBoundary")),
        }
    ),
    "DeviceLedger": obj({"attempts": arr(ref("SyncAttempt"))}),
    "SyncRun": obj(
        {
            "id": INT,
            "started_at": INT,
            "finished_at": F(null(INT), "Null while running."),
            "outcome": enum(
                "running",
                "success",
                "partial",
                "failed",
                "cancelled",
                "strap_not_found",
            ),
            "ack": F(
                BOOL,
                "True if history chunks were acknowledged to the strap (chunks are ACKed only after a durable commit).",
            ),
            "records_received": INT,
            "records_committed": INT,
            "error": F(null(STR), "Short message on failure."),
            "note": F(null(STR), "Set when the run waited for, or reports, a sync already in progress."),
        }
    ),
    "CollectionStatus": obj(
        {
            "name": STR,
            "sync_overdue": BOOL,
            "hours_since_complete_sync": null(NUM),
            "sync_freshness_reason": null(STR),
            "sync_alert": SYNC_ALERT,
            "pending_since": F(
                null(INT),
                "Start of the newest COMPLETE attempt whose chunks were all acknowledged; only "
                "data recorded since can still be on the strap. Null when unknown.",
            ),
            "last_success_at": F(null(INT), "End of the last COMPLETE attempt by any collector."),
            "last_attempt_at": F(null(INT), "End of the last attempt, whatever its outcome."),
            "last_attempt_outcome": F(null(STR), "Outcome of that attempt, e.g. `disconnected`."),
            "watch_running": BOOL,
            "watch_reason": null(STR),
            "next_sync": null(STR),
            "schedule_reason": null(STR),
            "battery_pct": null(NUM),
            "battery_observed_at": null(NUM),
            "battery_reason": STR,
            "backlog_pages": null(INT),
            "backlog_reason": STR,
            "coverage_utc": arr(obj({"day": STR, "hours": NUM})),
        }
    ),
    "SyncStatus": obj(
        {
            "state": F(
                enum("idle", "running", "error", "strap_not_found"),
                "Current state; the UI derives Synced/Stale from last_success_at.",
            ),
            "progress_pct": F(null(NUM), "0-100 while running if estimable, else null."),
            "current": F(null(ref("SyncRun")), "The running attempt."),
            "last_success_at": F(null(INT), "Same clock as `collection.last_success_at`: the last COMPLETE attempt."),
            "history": F(arr(ref("SyncRun")), "Last 10 runs, newest first."),
            "collection": ref("CollectionStatus"),
            "sync_overdue": BOOL,
            "hours_since_complete_sync": null(NUM),
            "sync_freshness_reason": null(STR),
            "sync_alert": SYNC_ALERT,
        }
    ),
    "SyncRequest": obj(
        {
            "ack": F(
                BOOL,
                "Required and explicit. true = acknowledge committed chunks (strap trims them); false = read-only --no-ack mode.",
            )
        },
        "POST /api/sync body. A missing ack is rejected with 422 ack_required.",
    ),
    "ImportResult": obj(
        {
            "import_id": INT,
            "filename": STR,
            "format": F(enum("noop_sqlite", "pulso_csv"), "Detected local export format."),
            "records_read": INT,
            "records_inserted": INT,
            "records_duplicate": INT,
            "records_rejected": INT,
            "first_ts": F(null(INT), "Earliest imported record."),
            "last_ts": F(null(INT), "Latest imported record."),
            "started_at": INT,
            "finished_at": INT,
            "days_recomputed": F(arr(STR), "Local dates whose metrics were recomputed."),
        }
    ),
    "DataInfo": obj(
        {
            "path": F(STR, "Database path on this machine."),
            "size_bytes": INT,
            "hr_records": INT,
            "rr_records": INT,
            "raw_records": INT,
            "first_ts": null(INT),
            "last_ts": null(INT),
            "days_with_data": INT,
            "schema_version": INT,
        }
    ),
    "DayListItem": obj(
        {
            "date": F(STR, "Local date YYYY-MM-DD."),
            "has_data": BOOL,
            "complete": BOOL,
            "wear_minutes": F(NUM, "Minutes."),
            "hr_coverage_pct": F(NUM, "0-100."),
            "readiness_score": null(NUM),
            "daily_strain": null(NUM),
            "sleep_duration_min": F(null(NUM), "sleep_duration_24h."),
            "quality": ref("Quality"),
        }
    ),
    "DayList": obj(
        {
            "timezone": STR,
            "from": STR,
            "to": STR,
            "days": F(
                arr(ref("DayListItem")),
                "Ascending by date; one entry per local date in range.",
            ),
        }
    ),
    "Component": obj(
        {
            "id": STR,
            "label": STR,
            "value": null(NUM),
            "weight": F(null(NUM), "Weight in the composite, 0-1."),
            "unit": STR,
            "source_metric": F(null(ref("MetricId")), "Metric the component derives from."),
        }
    ),
    "Deviation": obj(
        {
            "baseline_median": NUM,
            "baseline_mad": NUM,
            "baseline_n": INT,
            "baseline_start": F(STR, "Local date, inclusive."),
            "baseline_end": F(STR, "Local date, inclusive."),
            "delta": F(NUM, "Today minus baseline median, in the metric unit."),
            "z": F(
                null(NUM),
                "delta / max(1.4826 * MAD, floor); descriptive, not a test statistic.",
            ),
            "band": F(
                null(enum("below", "within", "above")),
                "Descriptive position against the smallest worthwhile change; null when not defined.",
            ),
        }
    ),
    "MetricValue": obj(
        {
            "id": ref("MetricId"),
            "value": F(null(NUM), "Null = not available; never 0, NaN or carried forward."),
            "value_text": F(
                null(STR),
                "Categorical value (e.g. unusual_pattern_flag: true | false | unknown).",
            ),
            "unit": STR,
            "quality": ref("Quality"),
            "evidence": ref("Evidence"),
            "reasons": F(
                arr(ref("Reason")),
                "Why value is null or quality is reduced; empty when ok.",
            ),
            "coverage_pct": F(
                null(NUM), "Share of the observation window with usable input, 0-100."
            ),
            "sample_count": null(INT),
            "observed_s": F(null(INT), "Observed duration in seconds."),
            "start_ts": F(null(INT), "Start of the evidence window (unix s UTC)."),
            "end_ts": F(null(INT), "End (exclusive)."),
            "method_version": STR,
            "explain_id": F(
                ref("MetricId"),
                "GET /api/metrics/{explain_id} returns the method, citations and limits.",
            ),
            "components": F(null(arr(ref("Component"))), "Composite scores only."),
            "deviation": F(null(ref("Deviation")), "Personal baseline comparison where defined."),
            "details": F(
                null(mapof(null(NUM))),
                "Extra named numbers (e.g. acute and chronic load, IQR).",
            ),
            "reference": F(
                null(ref("Reference")),
                "Population context from the profile's age and sex; null where no norm is mapped.",
            ),
        }
    ),
    "Reference": obj(
        {
            "band": F(
                null(STR),
                "below | typical | above, or a named category (e.g. within_guideline); null when"
                " no band applies (see reason).",
            ),
            "approx_percentile": F(
                null(NUM), "Interpolated between published percentiles; null if the source has few."
            ),
            "percentile_bound": F(
                null(enum("at_most", "at_least")),
                "Set when the value lies outside the published percentile points.",
            ),
            "source_id": F(null(STR), "Key of the cited source in the norm tables."),
            "caveat": F(null(STR), "Measurement-context limits of the source."),
            "basis": F(STR, "What was compared, e.g. the 7-day MVPA total, or value, age and sex."),
            "reason": F(null(STR), "Why no band is shown; null when a band is."),
        },
        "Quiet population context next to the personal baseline, never a target or diagnosis.",
    ),
    "WearMinutes": obj({"on": NUM, "probable_on": NUM, "off": NUM, "unknown": NUM}),
    "ProfileUsed": obj(
        {
            "age_years": null(INT),
            "sex": null(enum("male", "female")),
            "hrmax": null(NUM),
            "hrmax_source": null(enum("override", "tanaka", "gulati")),
            "hrrest": null(NUM),
            "hrrest_source": null(enum("override")),
            "sleep_target_min": INT,
        },
        "Profile values used for this day's computation (provenance).",
    ),
    "ZoneMinutes": ZONE_MIN,
    "HrZones": obj(
        {
            "scheme": F(
                STR,
                "Zone edge scheme: hrr_40_60_70_80_90 = 40/60/70/80/90 % of heart-rate reserve.",
            ),
            "hrmax": NUM,
            "hrrest": NUM,
            "boundaries_bpm": F(
                arr(NUM),
                "Six bpm values at reserve fractions 0.4, 0.6, 0.7, 0.8, 0.9, 1.0.",
            ),
            "minutes": ref("ZoneMinutes"),
        }
    ),
    "SleepRef": obj(
        {
            "onset_ts": INT,
            "final_awakening_ts": INT,
            "sleep_date": F(STR, "Local date the sleep belongs to (date of the final awakening)."),
        }
    ),
    "ActivitySession": obj(
        {
            "id": STR,
            "start_ts": INT,
            "end_ts": INT,
            "duration_min": NUM,
            "origin": enum("automatic", "user"),
            "confirmed": BOOL,
            "sport": null(STR),
            "context_conflict": F(
                BOOL,
                "Unreviewed automatic candidate overlapping a sex or car event; review it.",
            ),
            "suggested_sport": F(
                null(ref("SportSuggestion")),
                "Automatic, unlabelled sessions only; experimental, never replaces a user's sport.",
            ),
            "strain": ref("MetricValue"),
            "strain_estimate": ref("MetricValue"),
            "load": ref("MetricValue"),
            "zones": null(ref("HrZones")),
            "zone_quality": ref("Quality"),
            "zone_reasons": arr(ref("Reason")),
        }
    ),
    "SportSuggestion": obj(
        {
            "label": STR,
            "probability": F(NUM, "Mean over the session's 60 s windows, at least 0.6."),
            "model_version": STR,
            "evidence": enum("experimental"),
        }
    ),
    "ActivitySessions": obj(
        {"date": STR, "items": arr(ref("ActivitySession")), "reasons": arr(ref("Reason"))}
    ),
    "SessionUpdate": obj({"start_ts": INT, "end_ts": INT, "confirmed": BOOL, "sport": null(STR)}),
    "Workout": obj(
        {
            "id": STR,
            "origin": F(
                enum("automatic", "user"),
                "Automatic candidates are not proof of exercise.",
            ),
            "start_ts": INT,
            "end_ts": INT,
            "duration_min": NUM,
            "avg_hr": NUM,
            "max_hr": NUM,
            "trimp_integrated": F(NUM, "AU."),
            "zone_minutes": ref("ZoneMinutes"),
            "energy_gross_kcal": null(NUM),
            "hr_recovery_60s": null(NUM),
            "quality": ref("Quality"),
        }
    ),
    "Insight": obj(
        {
            "id": STR,
            "metric_id": ref("MetricId"),
            "direction": F(null(enum("up", "down", "flat")), "Direction versus baseline."),
            "text": F(STR, "Rule-based, factual sentence (never advice or diagnosis)."),
        }
    ),
    "DaySummary": obj(
        {
            "date": STR,
            "timezone": STR,
            "utc_offset_s": F(INT, "Offset at the start of the local day."),
            "start_ts": F(INT, "Local midnight as unix seconds UTC."),
            "end_ts": F(INT, "Next local midnight (exclusive)."),
            "duration_s": F(INT, "82800, 86400 or 90000."),
            "complete": F(
                BOOL,
                "False while the day is still in progress; metrics then describe the observed portion.",
            ),
            "has_data": BOOL,
            "computed_at": INT,
            "method_version": STR,
            "quality": ref("Quality"),
            "wear": ref("WearMinutes"),
            "profile_used": ref("ProfileUsed"),
            "sleep": F(null(ref("SleepRef")), "Main sleep that ended on this date."),
            "hr_zones": null(ref("HrZones")),
            "workouts": arr(ref("Workout")),
            "insights": F(arr(ref("Insight")), "At most 4."),
            "metrics": F(
                mapof(ref("MetricValue"), keys="DailyMetricId"),
                "Every daily metric id is present; unavailable ones have value null.",
            ),
        }
    ),
    "HrPoints": obj(
        {
            "t": F(arr(INT), "Sample times, unix s UTC, ascending."),
            "bpm": F(arr(null(NUM)), "Mean HR per bucket; null = no valid sample."),
            "min": F(null(arr(null(NUM))), "Bucket minimum; null array when step_s = 1."),
            "max": F(null(arr(null(NUM))), "Bucket maximum; null array when step_s = 1."),
        }
    ),
    "HrSeries": obj(
        {
            "date": STR,
            "start_ts": F(INT, "Inclusive."),
            "end_ts": F(INT, "Exclusive."),
            "step_s": F(INT, "Bucket length: 1, 5, 15, 60, 300 or 900."),
            "agg": F(enum("none", "mean"), "none when step_s = 1."),
            "points": ref("HrPoints"),
        }
    ),
    "RrRecords": obj(
        {
            "t": F(arr(INT), "Record timestamps, unix s UTC."),
            "rr_ms": F(
                arr(arr(NUM)),
                "Per record, 1-4 intervals in milliseconds (ticks already converted).",
            ),
            "artifact": F(
                null(arr(arr(BOOL))),
                "true = flagged by the artifact mask; null when ordering is not verified.",
            ),
        }
    ),
    "RrSeries": obj(
        {
            "date": STR,
            "start_ts": INT,
            "end_ts": INT,
            "ordering_verified": F(
                BOOL, "False means RR-derived HRV is unsupported for this range."
            ),
            "records": ref("RrRecords"),
        }
    ),
    "ActivitySeries": obj(
        {
            "date": STR,
            "start_ts": INT,
            "end_ts": INT,
            "step_s": F(INT, "Always 60."),
            "t": arr(INT),
            "orientation_activity": F(
                arr(null(NUM)),
                "Mean absolute 5-s wrist angle change in degrees per 5 s (0-180); null = unknown. Not activity counts.",
            ),
            "wear": F(
                arr(enum("on", "probable_on", "off", "unknown")),
                "Wear state per minute.",
            ),
        }
    ),
    "StressWindowState": enum("scored", "unscored", "not_still", "excluded"),
    "StressStrip": obj(
        {
            "date": STR,
            "start_ts": INT,
            "end_ts": INT,
            "step_s": F(INT, "Always 300."),
            "visible": F(
                BOOL,
                "False when the daily value is null (e.g. too little RR coverage); then the window arrays are empty.",
            ),
            "level_labels": F(arr(STR), "Labels of levels 0-3: Low, Moderate, Elevated, High."),
            "metric": F(
                ref("MetricValue"),
                "autonomic_load_still: Pulso convention, not WHOOP-equivalent; reasons explain a null.",
            ),
            "t": F(
                arr(INT),
                "Window starts, unix s UTC, every 300 s from local midnight over the elapsed day.",
            ),
            "state": F(
                arr(ref("StressWindowState")),
                "scored; unscored = still waking but RR gate or reference missing; not_still = movement or missing motion/HR/wear; excluded = sleep or exercise candidate.",
            ),
            "level": F(arr(null(INT)), "0-3 for scored windows, else null."),
            "score": F(arr(null(NUM)), "Window score 0-1 for scored windows, else null."),
        },
        "Autonomic load while still per 5-min window (science §11.3).",
    ),
    "SleepStage": enum(*STAGES, "unknown"),
    "SleepStageClass": enum(*STAGES),
    "SleepHypnogramState": enum("sleep", *STAGES, "unknown"),
    "StageProbabilities": obj({stage: PROB for stage in STAGES}),
    "SleepEpochs": obj(
        {
            "start_ts": INT,
            "step_s": F(INT, "30 for stages; 60 for the binary fallback."),
            "states": F(
                arr(ref("SleepHypnogramState")),
                "Stage view uses SleepStage only; fallback uses sleep/wake/unknown. Never mix sleep and stage labels.",
            ),
            "probability": F(
                arr(null(PROB)),
                "Posterior of the Viterbi-chosen stage, not maximum posterior. Null for unknown and binary fallback.",
            ),
            "probabilities": F(
                arr(null(ref("StageProbabilities"))),
                "Four smoothed marginals summing to 1. Retained for confidence abstention; null for unavailable inputs/fallback.",
            ),
            "flags": F(
                arr(arr(STR)),
                "Per-epoch reasons; same length as states and both probability arrays.",
            ),
        }
    ),
    "ConfidenceInterval": obj(
        {"low": NUM, "high": NUM, "valid_replicates": COUNT},
        "Subject-cluster bootstrap percentile 95% interval; null parent means undefined.",
    ),
    "StageAgreement": obj(
        {
            "sensitivity": null(PROB),
            "specificity": null(PROB),
            "ppv": null(PROB),
            "reference_epochs": COUNT,
            "predicted_epochs": COUNT,
            "ci95": obj(
                {
                    key: null(ref("ConfidenceInterval"))
                    for key in ("sensitivity", "specificity", "ppv")
                }
            ),
        }
    ),
    "StageValidationAgreement": obj(
        {
            "kappa_4class": null(_s("number", minimum=-1, maximum=1)),
            "kappa_3class": null(_s("number", minimum=-1, maximum=1)),
            "accuracy": F(null(PROB), "Four-class accuracy, fraction 0-1, not percent."),
            "accuracy_3class": null(PROB),
            "macro_f1": null(PROB),
            "stages": obj({stage: ref("StageAgreement") for stage in STAGES}),
            "ci95": obj(
                {
                    key: null(ref("ConfidenceInterval"))
                    for key in (
                        "kappa_4class",
                        "kappa_3class",
                        "accuracy",
                        "accuracy_3class",
                        "macro_f1",
                    )
                }
            ),
        },
        "Undefined statistics are null, never zero. Aggregation identified by enclosing field.",
    ),
    "StageConfusionMatrix": obj(
        {
            "reference_order": arr(ref("SleepStageClass")),
            "prediction_order": arr(ref("SleepStage")),
            "counts": arr(arr(COUNT)),
        },
        "Rows are PSG W/L/D/R. Columns W/L/D/R, optionally unknown last after abstention. Integers, not percentages.",
    ),
    "StageBlandAltman": obj(
        {
            "unit": enum("min"),
            "n_nights": COUNT,
            "bias": F(null(NUM), "Estimate minus PSG reference minutes."),
            "loa_low": null(NUM),
            "loa_high": null(NUM),
            "proportional_bias_slope": null(NUM),
            "ci95": obj(
                {
                    key: null(ref("ConfidenceInterval"))
                    for key in ("bias", "loa_low", "loa_high", "proportional_bias_slope")
                }
            ),
            "loa_unavailable_reason": F(
                null(enum("fewer_than_two_complete_nights")),
                "Why the limits of agreement are null: fewer than two complete held-out nights "
                "(all CIs then null too). Null when the limits exist.",
            ),
        }
    ),
    "StageReliabilityBin": obj(
        {
            "lower": PROB,
            "upper": PROB,
            "n_epochs": COUNT,
            "mean_probability": null(PROB),
            "accuracy": null(PROB),
        }
    ),
    "ExternalStageValidation": obj(
        {
            "dataset": STR,
            "dataset_version": STR,
            "dataset_doi": STR,
            "model_version": STR,
            "n_subjects": COUNT,
            "n_epochs": COUNT,
            "kappa_4class": NUM,
            "kappa_4class_ci95": obj({"low": NUM, "high": NUM}),
            "accuracy": PROB,
            "predicted_deep_pct_approx": NUM,
            "psg_deep_pct_approx": NUM,
            "report_url": STR,
            "limitation": STR,
        },
        "Published external aggregate results for the frozen v1; never individual DREAMT data.",
    ),
    "SleepStageValidation": obj(
        {
            "external_validation": null(ref("ExternalStageValidation")),
            "status": F(
                enum("evaluated", "synthetic"),
                "Synthetic is a fixture demonstration and never evidence for enabling a production model.",
            ),
            "agreement": enum("meets_targets", "low_agreement", "not_evaluated"),
            "model_version": STR,
            "model_sha256": null(STR),
            "dataset": STR,
            "dataset_version": STR,
            "dataset_doi": STR,
            "dataset_license": STR,
            "protocol": enum("leave_one_subject_out"),
            "n_subjects": COUNT,
            "n_nights": COUNT,
            "n_epochs": COUNT,
            "eligible_epochs": COUNT,
            "displayed_epochs": COUNT,
            "excluded_nights": COUNT,
            "failed_thresholds": arr(STR),
            "domain_shift": F(
                enum("apple_watch_to_whoop_unvalidated"),
                "No WHOOP+PSG external validation is implied by these results.",
            ),
            "kappa_4class": F(
                null(NUM), "Primary pre-abstention equal-subject mean; details in subject_mean."
            ),
            "kappa_3class": null(NUM),
            "accuracy": null(PROB),
            "accuracy_3class": null(PROB),
            "stages": obj({stage: ref("StageAgreement") for stage in STAGES}),
            "subject_mean": ref("StageValidationAgreement"),
            "pooled": ref("StageValidationAgreement"),
            "displayed_conditional": ref("StageValidationAgreement"),
            "displayed_sensitivity": obj({stage: null(PROB) for stage in STAGES}),
            "confusion_matrix": ref("StageConfusionMatrix"),
            "displayed_confusion_matrix": ref("StageConfusionMatrix"),
            "confusion_matrix_3class": F(
                arr(arr(COUNT)), "3x3 pooled matrix, PSG rows/predicted columns wake,nrem,rem."
            ),
            "bland_altman": obj({key: ref("StageBlandAltman") for key in (*STAGES, "tst", "waso")}),
            "brier_score": null(_s("number", minimum=0, maximum=2)),
            "reliability_bins": arr(ref("StageReliabilityBin")),
            "limitations": arr(STR),
        },
        "Summary of the frozen held-out model report; not measurements of the user's night. Full local report retains per-subject metrics, plots, exclusions and robustness experiments.",
    ),
    "SleepStageSummary": obj(
        {
            "minutes": obj({stage: _s("number", minimum=0) for stage in (*STAGES, "unknown")}),
            "percent_of_interval": obj(
                {stage: _s("number", minimum=0, maximum=100) for stage in (*STAGES, "unknown")}
            ),
            "percent_of_estimated_sleep": obj(
                {stage: null(_s("number", minimum=0, maximum=100)) for stage in STAGES}
            ),
            "estimated_tst_min": _s("number", minimum=0),
            "known_stage_coverage_pct": _s("number", minimum=0, maximum=100),
            "unrepresented_seconds": _s("integer", minimum=0, maximum=29),
            "deep_latency_min": null(_s("number", minimum=0)),
            "rem_latency_min": null(_s("number", minimum=0)),
            "descriptive_cycle_count": null(COUNT),
        },
        "Observed stage accounting, separate from binary sleep metrics. Null summary if <90% known labels or an unknown run >5 min; no unknown imputation.",
    ),
    "OvernightSeries": obj(
        {
            "t": F(arr(INT), "Five-minute window starts."),
            "hr_bpm": arr(null(NUM)),
            "rmssd_ms": arr(null(NUM)),
            "resp_rpm": arr(null(NUM)),
        }
    ),
    "Nap": obj({"start_ts": INT, "end_ts": INT, "duration_min": NUM}),
    "SleepPlan": obj(
        {
            "date": STR,
            "timezone": STR,
            "wake_date": STR,
            "bedtime_ts": null(INT),
            "wake_ts": null(INT),
            "habitual_wake_min": null(NUM),
            "need_min": null(NUM),
            "latency_min": null(NUM),
            "wake_nights": COUNT,
            "latency_nights": COUNT,
            "consistency": null(NUM),
            "quality": enum("low", "insufficient"),
            "evidence": enum("convention"),
            "reason": STR,
        }
    ),
    "CalibrationMetric": obj(
        {
            "id": STR,
            "total_valid": COUNT,
            "n": COUNT,
            "required": COUNT,
            "status": enum("learning", "usable"),
            "median": null(NUM),
            "q1": null(NUM),
            "q3": null(NUM),
            "baseline_required": COUNT,
            "recent_n": COUNT,
            "recent_required": COUNT,
            "baseline_status": enum("learning", "usable"),
            "reason": null(STR),
        }
    ),
    "PersonalCalibration": obj(
        {
            "date": STR,
            "from": STR,
            "to": STR,
            "excluded_habits": arr(STR),
            "excluded_nights": COUNT,
            "unknown_journal_nights": COUNT,
            "items": arr(ref("CalibrationMetric")),
        }
    ),
    "NightComparison": obj(
        {
            "value": null(NUM),
            "median": null(NUM),
            "difference": null(NUM),
            "n": COUNT,
            "quality": ref("Quality"),
            "reason": null(STR),
        }
    ),
    "NightContext": obj(
        {
            "usual": ref("PersonalCalibration"),
            "journal_date": F(
                STR,
                "Journal date is wake date D minus one calendar day: the evening before the night.",
            ),
            "habits": F(
                arr(obj({"name": STR, "answer": BOOL, "amount": null(NUM), "unit": null(STR)})),
                "Explicit answers only; unknown habits are omitted.",
            ),
            "excluded_habits": F(
                arr(STR),
                "Habits answered yes on this evening; other nights after an evening with any of them are left out of the comparison.",
            ),
            "comparison": F(
                obj(
                    {
                        key: ref("NightComparison")
                        for key in (
                            "resting_hr_sleep",
                            "rmssd",
                            "total_sleep_time",
                            "wake_after_sleep_onset",
                            "respiratory_rate_sleep",
                        )
                    }
                ),
                "Personal comparison, not a baseline or diagnosis. Stored daily metrics from the last 30 calendar dates through today, excluding D and nights after an evening with any of excluded_habits (including later stored nights when viewing history); per-metric valid (ok/low, finite) count; all values null below three comparable nights. Difference = this night minus median; quality inherits the weakest input.",
            ),
        }
    ),
    "SleepNight": obj(
        {
            "date": F(STR, "Wake-up date the night belongs to."),
            "context": ref("NightContext"),
            "timezone": STR,
            "window": F(null(ref("SleepRef")), "Null when no main sleep was detected."),
            "bed_time_ts": F(null(INT), "Only from a diary entry; otherwise null."),
            "epochs": F(
                null(ref("SleepEpochs")),
                "Stage hypnogram when supported; otherwise the one-minute binary fallback.",
            ),
            "overnight": ref("OvernightSeries"),
            "naps": arr(ref("Nap")),
            "stages_supported": F(
                BOOL,
                "True only with a matching PSG-trained/evaluated artifact and passed nightly input gates; not clinical validity.",
            ),
            "experimental": TRUE,
            "validation": F(
                null(ref("SleepStageValidation")),
                "Null until measured model evaluation exists; synthetic fixtures explicitly identified.",
            ),
            "stage_summary": null(ref("SleepStageSummary")),
            "flags": F(
                arr(STR),
                "e.g. no_validated_staging_model, domain_shift_unvalidated, insufficient_stage_coverage.",
            ),
            "limitations": arr(STR),
        }
    ),
    "TrendPoint": obj(
        {
            "date": STR,
            "value": null(NUM),
            "quality": ref("Quality"),
            "coverage_pct": null(NUM),
            "baseline_low": null(NUM),
            "baseline_median": null(NUM),
            "baseline_high": null(NUM),
        }
    ),
    "BaselineStatus": obj(
        {
            "state": enum("calibrating", "ready"),
            "valid_days": F(INT, "Valid prior days in the 28-day window for the latest point."),
            "required_days": F(INT, "14 (plus >=5 in the last 7)."),
            "science_defined": F(
                BOOL,
                "True when docs/science.md defines personal_baseline for this metric; otherwise a Pulso display convention.",
            ),
            "method": F(
                STR,
                "median_mad_28d: median +/- max(1.4826 * MAD, floor) of the preceding 28 days; rmssd is banded in ln space and back-transformed.",
            ),
            "floor": F(
                null(NUM),
                "Floor in the band's working unit (bpm, ln-ms, breaths/min); null when none.",
            ),
        }
    ),
    "TrendSummary": obj(
        {
            "latest": null(NUM),
            "latest_date": null(STR),
            "previous_period_mean": F(
                null(NUM), "Mean over the equally long period before `from`."
            ),
            "delta": F(null(NUM), "latest minus previous_period_mean."),
            "days_with_data": INT,
            "days_total": INT,
        }
    ),
    "Trend": obj(
        {
            "metric_id": ref("MetricId"),
            "name": STR,
            "unit": STR,
            "timezone": STR,
            "from": STR,
            "to": STR,
            "evidence": ref("Evidence"),
            "reference": F(
                null(ref("Reference")), "Population band of the latest value, where a norm applies."
            ),
            "quality_latest": ref("Quality"),
            "baseline": ref("BaselineStatus"),
            "summary": ref("TrendSummary"),
            "points": F(arr(ref("TrendPoint")), "One per local date in range, ascending."),
        }
    ),
    "Citation": obj(
        {
            "key": F(STR, "Reference key in docs/science.md, e.g. R05."),
            "authors": STR,
            "year": INT,
            "title": STR,
            "doi": F(null(STR), "Bare DOI; the app shows it as text and never fetches it."),
        }
    ),
    "MetricInfo": obj(
        {
            "id": ref("MetricId"),
            "name": STR,
            "group": ref("MetricGroup"),
            "unit": STR,
            "evidence": ref("Evidence"),
            "max_quality": F(enum("ok", "low"), "Best quality the method can reach."),
            "is_estimate": F(
                BOOL,
                "True unless evidence is standard; the UI shows the Estimate badge.",
            ),
            "is_pulso_convention": F(
                BOOL, "True for composites and thresholds that are Pulso's own."
            ),
            "method": F(STR, "Formula / algorithm summary."),
            "inputs": arr(STR),
            "valid_range": STR,
            "citations": arr(ref("Citation")),
            "limitations": arr(STR),
            "method_version": STR,
            "science_anchor": F(STR, "Anchor id on the Science screen (equals id)."),
            "population_norm": F(null(STR), "Norm table behind the metric's population band."),
        }
    ),
    "MetricCatalogue": obj(
        {
            "method_version": STR,
            "disclaimer": STR,
            "items": arr(ref("MetricInfo")),
        }
    ),
    "QualityDay": obj(
        {
            "date": STR,
            "hours_of_data": F(NUM, "Hours of valid HR data (0-25)."),
            "level": F(INT, "Heatmap level 0 (empty) to 4."),
            "wear_on_min": NUM,
            "wear_probable_on_min": NUM,
            "wear_off_min": NUM,
            "wear_unknown_min": NUM,
            "hr_coverage_pct": NUM,
            "accel_coverage_pct": null(NUM),
            "rr_coverage_pct": null(NUM),
            "rr_artifact_pct": null(NUM),
        }
    ),
    "Gap": obj(
        {
            "start_ts": INT,
            "end_ts": INT,
            "duration_s": INT,
            "kind": enum("missing_history", "non_wear", "clock_discontinuity"),
        }
    ),
    "QualityReport": obj(
        {
            "timezone": STR,
            "from": STR,
            "to": STR,
            "days": arr(ref("QualityDay")),
            "gaps": F(arr(ref("Gap")), "Gaps of at least 300 s, newest first."),
            "longest_gap_s": INT,
        }
    ),
    "HistorySpan": obj({"from": STR, "to": STR}),
    "HistoryComparison": obj(
        {
            "n": COUNT,
            "median": null(NUM),
            "mean": null(NUM),
            "delta_median": F(null(NUM), "Selected period median minus reference median."),
            "cliffs_delta": null(NUM),
            "effect": null(enum("negligible", "small", "medium", "large")),
            "p": F(null(PROB), "Mann-Whitney U, two-sided; null below the n gate."),
            "q": F(null(PROB), "p adjusted across metrics (Benjamini-Hochberg)."),
            "unavailable": null(STR),
        }
    ),
    "HistoryMetric": obj(
        {
            "id": ref("DailyMetricId"),
            "name": STR,
            "unit": STR,
            "group": ref("MetricGroup"),
            "quality_counts": F(
                mapof(COUNT),
                "Number of included values by stored quality flag; no upgrade of estimates.",
            ),
            "unavailable_reasons": F(
                arr(STR),
                "Distinct stored reasons for unavailable values within the selected period.",
            ),
            "excluded_days": F(COUNT, "Daily totals dropped: unfinished day or < 600 min wear."),
            "n": COUNT,
            "days_total": COUNT,
            "coverage_pct": NUM,
            "mean": null(NUM),
            "median": null(NUM),
            "q1": null(NUM),
            "q3": null(NUM),
            "min": null(NUM),
            "min_date": null(STR),
            "max": null(NUM),
            "max_date": null(STR),
            "best": null(NUM),
            "best_date": null(STR),
            "previous": null(ref("HistoryComparison")),
            "last_year": null(ref("HistoryComparison")),
        }
    ),
    "HistoryCoverageDay": obj(
        {"date": STR, "wear_minutes": NUM, "hr_coverage_pct": NUM, "has_data": BOOL}
    ),
    "HistoryOverview": obj(
        {
            **HISTORY_HEAD,
            "days_total": COUNT,
            "days_with_data": COUNT,
            "coverage": arr(ref("HistoryCoverageDay")),
            "metrics": arr(ref("HistoryMetric")),
        }
    ),
    "HistoryWeekday": obj(
        {
            "weekday": F(COUNT, "0 = Monday (wake date)."),
            "n": COUNT,
            "median": null(NUM),
            "q1": null(NUM),
            "q3": null(NUM),
        }
    ),
    "HistoryWeekend": obj(
        {
            "weekday_n": COUNT,
            "weekend_n": COUNT,
            "weekday_median": null(NUM),
            "weekend_median": null(NUM),
            "delta_median": null(NUM),
            "p": null(PROB),
            "unavailable": null(STR),
        }
    ),
    "HistoryDetail": obj(
        {
            **HISTORY_HEAD,
            "metric": ref("HistoryMetric"),
            "points": arr(obj({"date": STR, "value": NUM})),
            "trend": obj(
                {
                    "n": COUNT,
                    "slope_per_30d": null(NUM),
                    "start_date": null(STR),
                    "end_date": null(STR),
                    "start_value": null(NUM),
                    "end_value": null(NUM),
                    "tau": null(NUM),
                    "p": null(PROB),
                    "lag1": null(NUM),
                    "autocorrelated": BOOL,
                    "text": null(STR),
                    "unavailable": null(STR),
                }
            ),
            "change": obj(
                {
                    "date": null(STR),
                    "median_before": null(NUM),
                    "median_after": null(NUM),
                    "p": null(PROB),
                    "unavailable": null(STR),
                }
            ),
            "histogram": arr(obj({"lo": NUM, "hi": NUM, "count": COUNT})),
            "weekdays": arr(ref("HistoryWeekday")),
            "weekend": ref("HistoryWeekend"),
        }
    ),
    "HistorySleepGroup": obj(
        {
            "n": COUNT,
            "onset_min": F(null(NUM), "Minutes from local midnight; negative = before."),
            "midpoint_min": null(NUM),
            "wake_min": null(NUM),
        }
    ),
    "HistoryAssociation": obj(
        {
            "x_id": ref("DailyMetricId"),
            "x_name": STR,
            "y_id": ref("DailyMetricId"),
            "y_name": STR,
            "lag_days": COUNT,
            "shares_inputs": F(BOOL, "One side is computed partly from the other."),
            "n": COUNT,
            "rho": null(NUM),
            "p": null(PROB),
            "q": null(PROB),
            "significant": BOOL,
            "unavailable": null(STR),
        }
    ),
    "HistoryPatterns": obj(
        {
            **HISTORY_HEAD,
            "sleep_timing": obj(
                {
                    "weekday": ref("HistorySleepGroup"),
                    "weekend": ref("HistorySleepGroup"),
                    "social_jetlag_min": null(NUM),
                    "unavailable": null(STR),
                }
            ),
            "weekly": arr(
                obj(
                    {
                        "id": ref("DailyMetricId"),
                        "name": STR,
                        "unit": STR,
                        "weekdays": arr(ref("HistoryWeekday")),
                        "weekend": ref("HistoryWeekend"),
                    }
                )
            ),
            "associations": arr(ref("HistoryAssociation")),
        }
    ),
    "HistoryExport": obj(
        {
            "from": STR,
            "to": STR,
            "timezone": STR,
            "days": F(arr(mapof(null(NUM))), "Each row also carries its 'date' string."),
        }
    ),
}

# --------------------------------------------------------------------------- health schemas

EVENT_FIELDS: dict[str, Schema] = {
    "kind": ref("EventKind"),
    "habit_id": F(null(INT), "Journal habit id; required for habit events, else null."),
    "start_ts": INT,
    "end_ts": F(null(INT), "Exclusive end, later than the start; null is an instant."),
    "note": F(null(STR), "At most 2000 characters."),
}
RECORD_FIELDS: dict[str, Schema] = {
    "kind": ref("HealthKind"),
    "name": F(STR, "1-200 characters."),
    "source": F(STR, "Where the information comes from, 1-200 characters."),
    "information_date": F(STR, "YYYY-MM-DD, not after today."),
    "verification": ref("Verification"),
    "event_date": null(STR),
    "end_date": F(null(STR), "Not before event_date."),
    "note": F(null(STR), "At most 4000 characters."),
    "vaccine_status": F(null(ref("VaccineStatus")), "Required for vaccines only."),
    "next_dose_date": F(null(STR), "Vaccines only."),
    "place": F(null(STR), "At most 200 characters."),
    "cost_minor": F(null(COUNT), "Minor units of currency."),
    "refund_minor": F(null(COUNT), "Minor units of currency."),
    "currency": F(null(STR), "Three capital letters; required with an amount."),
    "result": F(null(STR), "Tests only."),
    "dosage": F(null(STR), "Medication only."),
    "reaction": F(null(STR), "Allergies only."),
    "visit_ts": F(null(INT), "Visits only; may be in the future."),
    "resolved": F(null(BOOL), "Questions only."),
}
NEW_ID = F(STR, "UUID; generated when omitted.")
SCHEMAS.update(
    {
        "EventKind": enum("sleep", "sex", "car", "company", "habit"),
        "DayEvent": obj({"id": STR, **EVENT_FIELDS, "revision": INT}),
        "DayEventCreate": obj(
            {
                "id": NEW_ID,
                **EVENT_FIELDS,
                "start_ts": F(INT, "Now when omitted."),
                "revision": F(INT, "1 when omitted; send it to restore a deleted item."),
            },
            optional=("id", "start_ts", "revision"),
        ),
        "DayEventUpdate": obj(
            {"id": STR, **EVENT_FIELDS, "revision": F(INT, "The revision that was read.")},
            optional=("id",),
        ),
        "DayEvents": obj({"date": STR, "timezone": STR, "items": arr(ref("DayEvent"))}),
        "HealthKind": enum(
            "vaccine",
            "condition",
            "exposure",
            "test",
            "medication",
            "allergy",
            "visit",
            "question",
        ),
        "Verification": enum("documented", "self_reported", "unverified"),
        "VaccineStatus": enum("given", "pending", "unknown"),
        "HealthRecord": obj({"id": STR, **RECORD_FIELDS, "revision": INT}),
        "HealthRecordCreate": obj(
            {
                "id": NEW_ID,
                **RECORD_FIELDS,
                "revision": F(INT, "1 when omitted; send it to restore a deleted item."),
            },
            optional=("id", "revision"),
        ),
        "HealthRecordUpdate": obj(
            {"id": STR, **RECORD_FIELDS, "revision": F(INT, "The revision that was read.")},
            optional=("id",),
        ),
        "HealthRecordList": obj({"items": arr(ref("HealthRecord")), "total": COUNT}),
        "HealthAgenda": obj(
            {
                "pending_vaccines": COUNT,
                "next_visits": F(arr(ref("HealthRecord")), "Up to three, from now, soonest first."),
            }
        ),
    }
)

# --------------------------------------------------------------------------- validator


def validate(value: Any, schema: Schema, path: str = "$") -> list[str]:
    errors: list[str] = []
    if value is None:
        return [] if schema.get("nullable") else [f"{path}: null not allowed"]
    if "$ref" in schema:
        return validate(value, SCHEMAS[schema["$ref"]], path)
    if "const" in schema and (type(value) is not type(schema["const"]) or value != schema["const"]):
        errors.append(f"{path}: expected constant {schema['const']!r}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: above maximum {schema['maximum']}")
    t = schema["type"]
    if t == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: expected integer, got {value!r}")
    elif t == "number":
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            errors.append(f"{path}: expected finite number, got {value!r}")
    elif t == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: expected string, got {value!r}")
        elif "enum" in schema and value not in schema["enum"]:
            errors.append(f"{path}: {value!r} not in {schema['enum']}")
    elif t == "boolean":
        if not isinstance(value, bool):
            errors.append(f"{path}: expected boolean, got {value!r}")
    elif t == "array":
        if not isinstance(value, list):
            errors.append(f"{path}: expected array")
        else:
            for i, v in enumerate(value):
                errors += validate(v, schema["items"], f"{path}[{i}]")
                if len(errors) > 20:
                    break
    elif t == "object":
        if not isinstance(value, dict):
            return [f"{path}: expected object"]
        if "properties" in schema:
            for k in schema["required"]:
                if k not in value:
                    errors.append(f"{path}: missing {k}")
            for k, v in value.items():
                if k not in schema["properties"]:
                    errors.append(f"{path}: unexpected {k}")
                else:
                    errors += validate(v, schema["properties"][k], f"{path}.{k}")
        else:
            if "keys" in schema:
                want = set(SCHEMAS[schema["keys"]]["enum"])
                if set(value) != want:
                    errors.append(f"{path}: keys differ: {sorted(want ^ set(value))}")
            for k, v in value.items():
                errors += validate(v, schema["additionalProperties"], f"{path}.{k}")
    return errors[:20]


# --------------------------------------------------------------------------- TS / markdown emitters


def ts_type(s: Schema) -> str:
    if "$ref" in s:
        return s["$ref"] + (" | null" if s.get("nullable") else "")
    t = s["type"]
    if t in ("integer", "number"):
        base = "number"
    elif t == "string":
        base = " | ".join(json.dumps(v) for v in s["enum"]) if "enum" in s else "string"
    elif t == "boolean":
        base = json.dumps(s["const"]) if "const" in s else "boolean"
    elif t == "array":
        inner = ts_type(s["items"])
        base = f"({inner})[]" if any(c in inner for c in " |") else f"{inner}[]"
    elif "properties" in s:
        base = "{ " + "; ".join(f"{k}: {ts_type(v)}" for k, v in s["properties"].items()) + " }"
    else:
        key = f"Record<{s['keys']}, " if "keys" in s else "Record<string, "
        base = key + ts_type(s["additionalProperties"]) + ">"
    return f"{base} | null" if s.get("nullable") else base


def emit_ts() -> str:
    out = [
        "// GENERATED by tests/fixtures/gen_api_fixtures.py from the schema table. Do not edit by hand.",
        "// Contract: docs/api.md. Times are unix seconds UTC; dates are local YYYY-MM-DD strings.",
        "",
    ]
    for name, s in SCHEMAS.items():
        doc = s.get("description")
        if doc:
            out.append(f"/** {doc} */")
        if s["type"] == "string" and "enum" in s:
            vals = ", ".join(json.dumps(v) for v in s["enum"])
            const = re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper() + "_VALUES"
            out.append(f"export const {const} = [{vals}] as const;")
            out.append(f"export type {name} = (typeof {const})[number];")
        elif "properties" in s:
            out.append(f"export interface {name} {{")
            for k, v in s["properties"].items():
                if v.get("description"):
                    out.append(f"  /** {v['description']} */")
                key = k if re.fullmatch(r"[A-Za-z_]\w*", k) else json.dumps(k)
                if k in s.get("optional", ()):
                    key += "?"
                out.append(f"  {key}: {ts_type(v)};")
            out.append("}")
        else:
            out.append(f"export type {name} = {ts_type(s)};")
        out.append("")
    return "\n".join(out)


def md_type(s: Schema) -> str:
    if "$ref" in s:
        return f"[`{s['$ref']}`](#{s['$ref'].lower()})"
    t = s["type"]
    if "const" in s:
        return f"`{json.dumps(s['const'])}`"
    if t == "string" and "enum" in s:
        base = " \\| ".join(f'`"{v}"`' for v in s["enum"][:12]) + (
            " …" if len(s["enum"]) > 12 else ""
        )
    elif t == "array":
        base = md_type(s["items"]) + "[]"
    elif t == "object" and "properties" not in s:
        base = f"map&lt;string, {md_type(s['additionalProperties'])}&gt;"
    elif t == "object":
        base = "object"
    else:
        base = f"`{t}`"
    return base


def emit_md() -> str:
    out: list[str] = []
    for name, s in SCHEMAS.items():
        out.append(f"#### {name}")
        out.append("")
        if s.get("description"):
            out.append(s["description"])
            out.append("")
        if "properties" in s:
            out.append("| Field | Type | Null | Description |")
            out.append("|---|---|---|---|")
            for k, v in s["properties"].items():
                nn = "yes" if v.get("nullable") else "no"
                out.append(f"| `{k}` | {md_type(v)} | {nn} | {v.get('description', '')} |")
        elif s["type"] == "string" and "enum" in s:
            out.append("Values: " + ", ".join(f"`{v}`" for v in s["enum"]) + ".")
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------- synthetic world

rng = random.Random(SEED)


def r1(x: float) -> float:
    return round(x, 1)


def median(xs: list[float]) -> float:
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def sd(xs: list[float]) -> float:
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def local_ts(d: date, h: float = 0.0) -> int:
    base = datetime(d.year, d.month, d.day, tzinfo=TZ)
    return int(base.timestamp()) + int(h * 3600)


def iso(d: date) -> str:
    return d.isoformat()


DATES = [FIRST_DAY + timedelta(days=i) for i in range(N_DAYS)]
NOW_TS = int(NOW_LOCAL.timestamp())
MISSING_DAY = 17  # 2024-01-18: strap not worn / not synced
SHORT_DAY = 11  # 2024-01-12: worn overnight and until late morning only
TODAY = N_DAYS - 1  # 2024-01-30, in progress
SHOW = N_DAYS - 2  # 2024-01-29, the showcase complete day
AGE = 33
HRMAX = round(208 - 0.7 * AGE, 1)
HRREST = 52
WEIGHT, HEIGHT = 78.0, 182.0
SEX = "male"
TARGET = 480
REE = round(10 * WEIGHT + 6.25 * HEIGHT - 5 * AGE + 5, 1)

PROFILE: dict[str, Any] = {
    "birth_date": "1990-06-15",
    "sex": SEX,
    "height_cm": HEIGHT,
    "weight_kg": WEIGHT,
    "hrmax_override": None,
    "hrrest_override": HRREST,
    "hrmax_formula": "tanaka",
    "sleep_target_min": TARGET,
    "timezone": TZ_NAME,
    "units": "metric",
    "theme": "system",
    "updated_at": local_ts(FIRST_DAY, 9.5),
}


class Day:
    """Latent state and derived values of one synthetic local day."""

    def __init__(self, i: int) -> None:
        self.i = i
        self.date = DATES[i]
        self.start = local_ts(self.date)
        self.end = local_ts(self.date + timedelta(days=1))
        self.has_data = i != MISSING_DAY
        self.complete = i != TODAY
        self.vals: dict[str, float | None] = {}
        self.workouts: list[dict[str, Any]] = []
        self.sleep_ref: dict[str, Any] | None = None
        self.states: list[str] = []
        self.wear_min = 0.0
        self.hr_cov = 0.0


def gen_sleep(day: Day) -> None:
    prev = local_ts(day.date - timedelta(days=1))
    onset = prev + int((23 * 60 + rng.gauss(0, 32)) * 60)
    sp = int(min(540, max(360, rng.gauss(448, 34))))
    if day.i == SHOW:
        sp = 452
    final = onset + sp * 60
    states = ["sleep"] * sp
    waso_target = int(max(8, rng.gauss(29, 9)))
    placed = 0
    while placed < waso_target:
        ln = rng.randint(2, 8)
        at = rng.randint(15, sp - 20)
        for k in range(at, min(at + ln, sp - 5)):
            if states[k] == "sleep":
                states[k] = "wake"
                placed += 1
    for _ in range(2):
        states[rng.randint(5, sp - 5)] = "unknown"
    day.sleep_ref = {
        "onset_ts": onset,
        "final_awakening_ts": final,
        "sleep_date": iso(day.date),
    }
    day.states = states


def gen_workouts(day: Day) -> None:
    dow = day.date.weekday()
    train = dow in (0, 2, 4, 5) and rng.random() < 0.85
    if day.i == SHOW:
        train = True
    if not train or not day.has_data:
        return
    start = local_ts(day.date, 17.75 + rng.gauss(0, 0.5))
    dur = int(rng.gauss(52, 10)) if day.i != SHOW else 52
    avg = r1(rng.gauss(142, 8)) if day.i != SHOW else 144.0
    mx = r1(avg + rng.uniform(16, 30))
    r = (avg - HRREST) / (HRMAX - HRREST)
    trimp = dur * r * 0.64 * math.exp(1.92 * r)
    z = {
        k: 0.0
        for k in (
            "below_zone",
            "zone_1",
            "zone_2",
            "zone_3",
            "zone_4",
            "zone_5",
            "above_reference",
            "unknown",
        )
    }
    w = [0.04, 0.12, 0.30, 0.34, 0.16, 0.04]
    for k, f in zip(
        ("below_zone", "zone_1", "zone_2", "zone_3", "zone_4", "zone_5"), w, strict=True
    ):
        z[k] = r1(dur * f)
    z["zone_2"] = r1(dur - sum(v for k, v in z.items() if k != "zone_2"))
    kj = -55.0969 + 0.6309 * avg + 0.1988 * WEIGHT + 0.2017 * AGE
    kcal = kj * dur / 4.184
    day.workouts.append(
        {
            "id": f"w-{iso(day.date)}-1",
            "origin": "automatic",
            "start_ts": start,
            "end_ts": start + dur * 60,
            "duration_min": float(dur),
            "avg_hr": avg,
            "max_hr": mx,
            "trimp_integrated": r1(trimp),
            "zone_minutes": z,
            "energy_gross_kcal": r1(kcal),
            "hr_recovery_60s": r1(rng.gauss(28, 5)),
            "quality": "low",
        }
    )


DAYS = [Day(i) for i in range(N_DAYS)]
for _d in DAYS:
    gen_sleep(_d)
    gen_workouts(_d)
    n = _d.has_data
    _d.wear_min = (
        0.0
        if not n
        else (
            580.0 if _d.i == SHORT_DAY else (1170.0 if _d.i == TODAY else r1(rng.gauss(1395, 14)))
        )
    )
    _d.hr_cov = (
        0.0 if not n else (38.0 if _d.i == SHORT_DAY else r1(min(99.5, rng.gauss(96.5, 1.6))))
    )
    if _d.i == TODAY:
        _d.hr_cov = 94.8

# raw physiology per day
_ar = 0.0
for _d in DAYS:
    if not _d.has_data:
        continue
    _ar = 0.6 * _ar + rng.gauss(0, 1.0)
    trained_yesterday = _d.i > 0 and bool(DAYS[_d.i - 1].workouts)
    rhr = 54.2 + 1.6 * math.sin(_d.i / 4.5) + 0.9 * _ar + (0.8 if trained_yesterday else 0)
    lnr = math.log(64) - 0.045 * (rhr - 54.2) + rng.gauss(0, 0.10)
    rmssd = math.exp(lnr)
    st = _d.states
    tst = sum(1 for s in st if s == "sleep")
    waso = sum(1 for s in st if s == "wake")
    known = tst + waso
    nap = 25.0 if _d.i % 9 == 4 else 0.0
    _d.vals.update(
        {
            "resting_hr_sleep": r1(rhr),
            "ln_rmssd": round(lnr, 3),
            "rmssd": r1(rmssd),
            "sdnn": r1(rmssd * 1.18 + rng.gauss(0, 3)),
            "pnn50": r1(max(2, min(80, 35 + 0.9 * (rmssd - 64) + rng.gauss(0, 3)))),
            "respiratory_rate_sleep": r1(14.8 + rng.gauss(0, 0.45)),
            "total_sleep_time": float(tst),
            "wake_after_sleep_onset": float(waso),
            "sleep_maintenance_efficiency": r1(100 * tst / known),
            "sleep_duration_24h": tst + nap,
            "nap_min": nap,
        }
    )
    sr = _d.sleep_ref
    assert sr
    mid = (sr["onset_ts"] + sr["final_awakening_ts"]) / 2
    _d.vals["sleep_midpoint"] = float(round((mid - _d.start) / 60))


def prior_vals(i: int, key: str, n: int) -> list[float]:
    return [v for j in range(max(0, i - n), i) if (v := DAYS[j].vals.get(key)) is not None]


def personal_baseline(
    i: int, key: str, transform: Callable[[float], float] = lambda x: x
) -> dict[str, Any] | None:
    window = [(j, DAYS[j].vals.get(key)) for j in range(max(0, i - 28), i)]
    valid = [(j, transform(v)) for j, v in window if v is not None]
    recent = [1 for j, _ in valid if j >= i - 7]
    if len(valid) < 14 or len(recent) < 5:
        return None
    xs = [v for _, v in valid]
    m = median(xs)
    mad = median([abs(x - m) for x in xs])
    return {
        "median": m,
        "mad": mad,
        "n": len(xs),
        "start": DATES[max(0, i - 28)],
        "end": DATES[i - 1],
    }


def fit_cosine(day: Day) -> None:
    mesor = 71.5 + rng.gauss(0, 1.2)
    amp = 10.5 + rng.gauss(0, 1.0)
    phase = 15.4 + rng.gauss(0, 0.5)
    day.vals.update(
        {
            "hr_cosinor_mesor": r1(mesor),
            "hr_cosinor_amplitude": r1(amp),
            "hr_cosinor_acrophase": round(phase, 2),
        }
    )


# --------------------------------------------------------------------------- showcase-day HR series


def synth_hr_day(day: Day, upto: int | None = None) -> list[float | None]:
    """1 Hz HR for one local day with sleep, a workout, walks and three recording gaps."""
    lr = random.Random(SEED + day.i)
    n = day.end - day.start
    out: list[float | None] = [None] * n
    sr = day.sleep_ref
    assert sr
    rhr = day.vals["resting_hr_sleep"] or 54.0
    noise = 0.0
    sleep_state = {sr["onset_ts"] - day.start + k * 60: s for k, s in enumerate(day.states)}
    wk = day.workouts[0] if day.workouts else None
    for s in range(n):
        ts = day.start + s
        lim = upto if upto is not None else n
        if s >= lim:
            break
        h = s / 3600
        noise = 0.93 * noise + lr.gauss(0, 0.8)
        in_sleep = sr["onset_ts"] <= ts < sr["final_awakening_ts"]
        if in_sleep:
            frac = (ts - sr["onset_ts"]) / (sr["final_awakening_ts"] - sr["onset_ts"])
            st = sleep_state.get(((ts - day.start) // 60) * 60, "sleep")
            base = rhr + 7 * math.exp(-4 * frac) + 5 * frac**3 + (7 if st == "wake" else 0)
        else:
            base = 66 + 8 * math.sin((h - 9) / 24 * 2 * math.pi) + 4 * (1 if 8 <= h <= 22 else 0)
            if int(h * 4) % 11 == 3:
                base += 12  # short walks
        if wk and wk["start_ts"] - 600 <= ts < wk["end_ts"] + 300:
            if ts < wk["start_ts"]:
                base = 90
            elif ts < wk["end_ts"]:
                t = ts - wk["start_ts"]
                base = wk["avg_hr"] + 9 * math.sin(t / 240) + min(1.0, t / 240) * 6 - 4
            else:
                base = max(base, wk["avg_hr"] - 38 * min(1, (ts - wk["end_ts"]) / 60) * 1.2)
        out[s] = max(38.0, min(196.0, round(base + noise)))
    gaps = [
        (day.start + 9 * 3600 + 1210, 300),
        (day.start + 13 * 3600 + 2000, 720),
        (day.start + 20 * 3600 + 600, 2400),
    ]
    for g0, ln in gaps:
        for k in range(ln):
            idx = g0 - day.start + k
            if idx < n:
                out[idx] = None
    return out


# --------------------------------------------------------------------------- derive metrics


def mv(
    id_: str,
    value: float | None,
    quality: str,
    *,
    reasons: list[tuple[str, str]] | None = None,
    cov: float | None = None,
    count: int | None = None,
    obs: int | None = None,
    win: tuple[int, int] | None = None,
    text: str | None = None,
    comps: list[dict[str, Any]] | None = None,
    dev: dict[str, Any] | None = None,
    details: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    row = next(r for r in CATALOGUE_ROWS if r[0] == id_)
    unit, evidence, maxq = row[3], row[4], row[5]
    if value is None and quality in ("ok", "low"):
        quality = "insufficient"
    if maxq == "low" and quality == "ok":
        quality = "low"
    return {
        "id": id_,
        "value": value,
        "value_text": text,
        "unit": unit,
        "quality": quality,
        "evidence": evidence,
        "reasons": [{"code": c, "text": t} for c, t in (reasons or [])],
        "coverage_pct": cov,
        "sample_count": count,
        "observed_s": obs,
        "start_ts": win[0] if win else None,
        "end_ts": win[1] if win else None,
        "method_version": METHOD_VERSION,
        "explain_id": id_,
        "components": comps,
        "deviation": dev,
        "details": details,
        "reference": None,
    }


def none_metric(id_: str, code: str, text: str, quality: str = "insufficient") -> dict[str, Any]:
    return mv(id_, None, quality, reasons=[(code, text)])


def deviation(
    i: int,
    key: str,
    value: float,
    floor: float,
    tf: Callable[[float], float] = lambda x: x,
    swc: float | None = None,
) -> dict[str, Any] | None:
    b = personal_baseline(i, key, tf)
    if b is None:
        return None
    delta = tf(value) - b["median"]
    scale = max(1.4826 * b["mad"], floor)
    band: str | None = None
    if swc is not None:
        band = "below" if delta < -swc else ("above" if delta > swc else "within")
    return {
        "baseline_median": round(b["median"], 3),
        "baseline_mad": round(b["mad"], 3),
        "baseline_n": b["n"],
        "baseline_start": iso(b["start"]),
        "baseline_end": iso(b["end"]),
        "delta": round(delta, 3),
        "z": round(delta / scale, 2),
        "band": band,
    }


def week_baseline(i: int, key: str) -> tuple[float, float, int] | None:
    xs = prior_vals(i, key, 7)
    if len(xs) < 5:
        return None
    return mean(xs), sd(xs), len(xs)


def strain_of(load: float) -> float:
    return min(21.0, 21 * math.log(1 + load / 20) / math.log(1 + 500 / 20))


WHOOP_LABEL = (
    "Approximation of WHOOP's score, external single-subject validation (LeonardSEO "
    "wearable5.0, one owner): see the metric explanation for its out-of-sample numbers."
)


def whoop_estimates(day: Day, ms: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Synthetic values of the WHOOP-comparable estimates (deterministic, no new random draws)."""
    i, v = day.i, day.vals
    out: dict[str, dict[str, Any]] = {}
    label = [("whoop_approx", WHOOP_LABEL)]
    load = v.get("trimp_integrated")
    full = day.wear_min >= 1200 and day.hr_cov >= 90
    if load is not None and (full or i == TODAY):
        strain = r1(min(21.0, 0.78115 * (load * 0.8) ** 0.40855))
        v["day_strain_estimate"] = strain
        flags = label + (
            [("day_in_progress", "The day is not over: running value of the observed part.")]
            if i == TODAY
            else []
        )
        out["day_strain_estimate"] = mv("day_strain_estimate", strain, "low", reasons=flags)
    else:
        out["day_strain_estimate"] = none_metric(
            "day_strain_estimate", "no_heart_rate_minutes", "No minute has enough valid HR."
        )
    prior_tst = prior_vals(i, "total_sleep_time", 1)
    prior_need = prior_vals(i, "sleep_need_estimate", 1)
    prior_strain = prior_vals(i, "day_strain_estimate", 1)
    if day.has_data:
        debt = (
            min(127.8, 0.5 * max(0.0, prior_need[-1] - prior_tst[-1]))
            if prior_need and prior_tst
            else 0.0
        )
        s = prior_strain[-1] if prior_strain else 0.0
        strain_need = 25995.162137 * s**0.728090984 * math.exp(0.167421361 * s) / 60000 if s else 0
        need = r1(TARGET + debt + strain_need)
        v["sleep_need_estimate"] = need
        flags = label + ([] if prior_need else [("debt_chain_start", "Debt starts at zero.")])
        out["sleep_need_estimate"] = mv(
            "sleep_need_estimate",
            need,
            "low",
            reasons=flags,
            details={
                "baseline_min": float(TARGET),
                "debt_min": r1(debt),
                "strain_need_min": r1(strain_need),
                "nap_credit_min": 0.0,
            },
        )
    else:
        out["sleep_need_estimate"] = none_metric("sleep_need_estimate", "no_data", "No data.")
    tst = v.get("total_sleep_time")
    need_value = v.get("sleep_need_estimate")
    if tst and need_value:
        x = tst / need_value
        sp = r1(min(100.0, max(0.0, 94.81929 - 4.67893 * x**-2.8839)))
        v["sleep_performance_estimate"] = sp
        out["sleep_performance_estimate"] = mv(
            "sleep_performance_estimate",
            sp,
            "low",
            reasons=label + [("consistency_assumed_80", "Neutral consistency 80 is used.")],
        )
    else:
        out["sleep_performance_estimate"] = none_metric(
            "sleep_performance_estimate", "main_night_sleep_required", "Needs a measured sleep."
        )
    lns = prior_vals(i, "ln_rmssd", 60)
    rhrs = prior_vals(i, "resting_hr_sleep", 60)
    if v.get("ln_rmssd") is None or v.get("resting_hr_sleep") is None:
        out["recovery_estimate"] = none_metric(
            "recovery_estimate", "recovery_hrv_missing", "Needs last night's HRV."
        )
    elif min(len(lns), len(rhrs)) < 3:
        out["recovery_estimate"] = mv(
            "recovery_estimate",
            None,
            "insufficient",
            reasons=label + [("recovery_calibrating", "Calibrating: the first three nights.")],
            text="calibrating",
            details={
                "calibration_nights_done": float(min(len(lns), len(rhrs)) + 1),
                "calibration_nights_required": 3.0,
            },
        )
    else:
        z = (
            1.57883
            + 2.45494 * (v["ln_rmssd"] - sum(lns) / len(lns))
            - 0.11481 * (v["resting_hr_sleep"] - sum(rhrs) / len(rhrs))
        )
        rec = r1(100 / (1 + math.exp(-z)))
        v["recovery_estimate"] = rec
        out["recovery_estimate"] = mv(
            "recovery_estimate",
            rec,
            "low",
            reasons=label + [("recovery_sleep_term_omitted", "Sleep term left out.")],
            text="green" if rec >= 67 else "yellow" if rec >= 34 else "red",
            details={"z": round(z, 3), "baseline_nights": float(len(lns))},
        )
    return out


def day_metrics(day: Day) -> dict[str, dict[str, Any]]:
    i = day.i
    v = day.vals
    ms: dict[str, dict[str, Any]] = {}
    win = (day.start, day.end)
    if not day.has_data:
        for id_ in DAILY_IDS:
            ms[id_] = none_metric(
                id_,
                "no_data",
                "No records were received for this local day.",
                "insufficient",
            )
        ms["wear_minutes"] = mv("wear_minutes", 0.0, "ok", cov=0.0, win=win)
        ms["hr_coverage_pct"] = mv("hr_coverage_pct", 0.0, "ok", win=win)
        ms["hrmax_estimate"] = mv("hrmax_estimate", HRMAX, "ok", win=win)
        ms["resting_energy_expenditure"] = mv("resting_energy_expenditure", REE, "ok")
        return ms
    full = day.wear_min >= 1200 and day.hr_cov >= 90
    dur_s = day.end - day.start
    ms["wear_minutes"] = mv(
        "wear_minutes",
        day.wear_min,
        "ok",
        cov=r1(100 * day.wear_min * 60 / dur_s),
        win=win,
        details={"on": day.wear_min - 22.0, "probable_on": 22.0},
    )
    ms["hr_coverage_pct"] = mv(
        "hr_coverage_pct", day.hr_cov, "ok", win=win, obs=int(dur_s * day.hr_cov / 100)
    )
    ms["rr_coverage_pct"] = mv(
        "rr_coverage_pct",
        None,
        "unsupported",
        reasons=[
            (
                "rr_order_or_timing_unverified",
                "Beat timing is not verified for this history format.",
            )
        ],
    )
    rr_art = r1(rng.uniform(1.0, 3.5))
    ms["rr_artifact_pct"] = mv("rr_artifact_pct", rr_art, "ok", count=int(rng.uniform(9000, 14000)))
    ms["signal_quality_score"] = mv(
        "signal_quality_score",
        day.hr_cov,
        "ok" if day.hr_cov >= 95 else ("low" if day.hr_cov >= 80 else "insufficient"),
        win=win,
    )
    rhr = v["resting_hr_sleep"]
    sr = day.sleep_ref
    assert sr
    swin = (sr["onset_ts"], sr["final_awakening_ts"])
    if day.i == TODAY:
        hr = [x for x in synth_hr_day(day, NOW_TS - day.start) if x is not None]
    elif day.i == SHOW:
        full_hr = synth_hr_day(day)
        hr = [x for x in full_hr if x is not None]
        for w in day.workouts:  # keep the workout summary consistent with the 1 Hz series
            inside = [
                x
                for x in full_hr[w["start_ts"] - day.start : w["end_ts"] - day.start]
                if x is not None
            ]
            w["max_hr"], w["avg_hr"] = float(max(inside)), r1(mean(inside))
    else:
        hr = None
    if hr:
        hmin, havg, hmax = min(hr), mean(hr), max(hr)
    else:
        hmin, havg, hmax = (
            rhr - 3,
            69.0 + rng.gauss(0, 2.5),
            128 + rng.gauss(0, 14) + (30 if day.workouts else 0),
        )
    hq = "ok" if full else "low"
    hr_reason = (
        []
        if full
        else [
            (
                "observed_portion",
                f"Observed portion only: {day.wear_min / 60:.1f} h of wear in the day (20 h needed).",
            )
        ]
    )
    ms["hr_min"] = mv("hr_min", r1(hmin), hq, reasons=hr_reason, win=win)
    ms["hr_avg"] = mv("hr_avg", r1(havg), hq, reasons=hr_reason, win=win)
    ms["hr_max"] = mv("hr_max", r1(hmax), hq, reasons=hr_reason, win=win)
    ms["resting_hr_sleep"] = mv(
        "resting_hr_sleep",
        rhr,
        "low",
        cov=r1(rng.uniform(91, 99)),
        count=int(rng.randint(8, 14)),
        win=swin,
        dev=deviation(i, "resting_hr_sleep", rhr, 2.0),
    )
    ms["resting_hr_daytime"] = (
        mv(
            "resting_hr_daytime",
            r1(rhr + 7.5 + rng.gauss(0, 1.2)),
            "low",
            count=rng.randint(3, 9),
        )
        if full
        else none_metric(
            "resting_hr_daytime",
            "insufficient_waking_data",
            "Needs >=90% HR/motion coverage in waking windows; found less.",
        )
    )
    ms["hrmax_estimate"] = mv("hrmax_estimate", HRMAX, "ok", reasons=[], win=win)
    ln_v = v["ln_rmssd"]
    dur_n = sr["final_awakening_ts"] - sr["onset_ts"]
    hrv_win = (sr["onset_ts"] + 3600, sr["final_awakening_ts"] - 1800)
    rmssd_dev = deviation(
        i,
        "ln_rmssd",
        ln_v,
        0.05,
        swc=max(
            0.5
            * (
                sd(prior_vals(i, "ln_rmssd", 28)) if len(prior_vals(i, "ln_rmssd", 28)) > 1 else 0.1
            ),
            0.03,
        ),
    )
    for k in ("rmssd", "sdnn", "pnn50"):
        ms[k] = mv(
            k,
            v[k],
            "low",
            cov=r1(rng.uniform(88, 97)),
            count=rng.randint(180, 320),
            win=hrv_win,
            dev=None,
        )
    ms["ln_rmssd"] = mv(
        "ln_rmssd", ln_v, "low", cov=r1(rng.uniform(88, 97)), win=hrv_win, dev=rmssd_dev
    )
    ms["respiratory_rate_sleep"] = mv(
        "respiratory_rate_sleep",
        v["respiratory_rate_sleep"],
        "low",
        count=rng.randint(5, 12),
        win=swin,
        dev=deviation(i, "respiratory_rate_sleep", v["respiratory_rate_sleep"], 1.0),
        details={
            "iqr_rpm": r1(rng.uniform(0.5, 1.5)),
            "accepted_windows": float(rng.randint(5, 12)),
        },
    )
    st = day.states
    known = len([s for s in st if s != "unknown"])
    sc = r1(100 * known / len(st))
    ms["total_sleep_time"] = mv(
        "total_sleep_time", v["total_sleep_time"], "low", cov=sc, obs=dur_n, win=swin
    )
    ms["sleep_onset_latency"] = mv(
        "sleep_onset_latency",
        None,
        "unsupported",
        reasons=[
            (
                "bed_time_not_supplied",
                "No bed time was entered; time in bed is unknown.",
            )
        ],
    )
    ms["wake_after_sleep_onset"] = mv(
        "wake_after_sleep_onset",
        v["wake_after_sleep_onset"],
        "low",
        cov=sc,
        win=swin,
        details={"upper_bound": v["wake_after_sleep_onset"] + st.count("unknown")},
    )
    ms["sleep_efficiency"] = mv(
        "sleep_efficiency",
        None,
        "unsupported",
        reasons=[
            (
                "bed_time_not_supplied",
                "Time-in-bed efficiency needs bed and rise times; see sleep maintenance efficiency.",
            )
        ],
    )
    ms["sleep_maintenance_efficiency"] = mv(
        "sleep_maintenance_efficiency",
        v["sleep_maintenance_efficiency"],
        "low",
        cov=sc,
        win=swin,
    )
    ms["sleep_midpoint"] = mv("sleep_midpoint", v["sleep_midpoint"], "low", win=swin)
    ms["sleep_duration_24h"] = mv(
        "sleep_duration_24h",
        v["sleep_duration_24h"],
        "low",
        cov=sc,
        win=(day.start - 43200, day.start + 43200),
    )
    # sleep regularity needs 7 days of labels
    if i >= 6 and i != SHORT_DAY and all(DAYS[j].has_data for j in range(i - 6, i + 1)):
        sri = r1(84 - 0.012 * abs(v["sleep_midpoint"] - 190) * 3 + rng.gauss(0, 1.5))
        ms["sleep_regularity_index"] = mv(
            "sleep_regularity_index",
            sri,
            "low",
            cov=r1(rng.uniform(91, 97)),
            reasons=[
                (
                    "experimental_sleep_labels",
                    "Consistency uses experimental sleep labels; quiet wake and missed naps can bias it.",
                )
            ],
        )
    else:
        ms["sleep_regularity_index"] = none_metric(
            "sleep_regularity_index",
            "insufficient_history",
            "Needs 7 consecutive days with >=5 of 6 adjacent day pairs at >=80% paired minutes.",
        )
    comp = r1(100 * min(1.0, v["sleep_duration_24h"] / TARGET))
    v["sleep_component"] = comp
    ms["sleep_component"] = mv("sleep_component", comp, "ok", details={"target_min": float(TARGET)})
    last7 = [DAYS[j].vals.get("sleep_duration_24h") for j in range(i - 6, i + 1)] if i >= 6 else []
    if i >= 6 and all(x is not None for x in last7) and i != TODAY:
        ms["sleep_shortfall_7d"] = mv(
            "sleep_shortfall_7d", float(sum(max(0.0, TARGET - x) for x in last7)), "low"
        )
    else:
        ms["sleep_shortfall_7d"] = none_metric(
            "sleep_shortfall_7d",
            "missing_day_in_window",
            "All seven completed days must have a sleep value; at least one is missing or the day is in progress.",
        )
    # PU2: prior seven main nights, never the current night.
    ms["sleep_target"] = mv(
        "sleep_target",
        float(TARGET),
        "low",
        reasons=[
            (
                "pulso_convention_not_biological_need",
                "Pulso convention, not measured biological need.",
            )
        ],
    )
    prior = [
        DAYS[j].vals.get("total_sleep_time") if DAYS[j].has_data else None
        for j in range(max(0, i - 7), i)
    ]
    if len(prior) == 7 and all(x is not None for x in prior):
        debt = sum(0.5**k * max(TARGET - x, 0) for k, x in enumerate(reversed(prior)))
        need = TARGET + min(debt, 60)
        for metric_id, value in (
            ("sleep_debt", debt),
            ("sleep_need", need),
            ("sleep_performance", 100 * min(v["total_sleep_time"] / need, 1)),
        ):
            ms[metric_id] = mv(
                metric_id,
                value,
                "low",
                reasons=[
                    (
                        "pulso_convention_not_biological_need",
                        "Pulso convention, not measured biological need.",
                    )
                ],
            )
    else:
        for metric_id in ("sleep_debt", "sleep_need", "sleep_performance"):
            ms[metric_id] = none_metric(
                metric_id,
                "seven_complete_nights_required",
                "Seven prior complete main nights are required.",
            )
    ms["sleep_window_efficiency"] = mv(
        "sleep_window_efficiency",
        100 * st.count("sleep") / len(st),
        "low",
        reasons=[
            (
                "window_based_estimate",
                "Detected window is not time in bed; quiet wake can inflate efficiency.",
            )
        ],
        win=swin,
    )
    # activity / load
    zm = {k: 0.0 for k in ZONE_MIN["properties"]}
    for w in day.workouts:
        for k, x in w["zone_minutes"].items():
            zm[k] += x
    wk_load = sum(w["trimp_integrated"] for w in day.workouts)
    incidental = r1(rng.gauss(14, 4))
    load = r1(wk_load + incidental)
    v["trimp_integrated"] = load
    mod = zm["zone_1"] + zm["zone_2"] * 0.5 if day.workouts else r1(rng.uniform(6, 20))
    vig = zm["zone_2"] * 0.5 + zm["zone_3"] + zm["zone_4"] + zm["zone_5"]
    if full:
        v["moderate_activity_minutes"] = r1(mod)
        v["vigorous_activity_minutes"] = r1(vig)
        v["mvpa_minutes"] = r1(mod + vig)
        v["daily_strain"] = r1(strain_of(load))
    for k in ("moderate_activity_minutes", "vigorous_activity_minutes", "mvpa_minutes"):
        ms[k] = (
            mv(
                k,
                v.get(k),
                "ok",
                reasons=[]
                if full
                else [
                    (
                        "day_incomplete",
                        "No qualifying activity can be established on an incomplete day.",
                    )
                ],
            )
            if full
            else none_metric(
                k,
                "day_incomplete",
                "Day is incomplete; zero activity cannot be established.",
            )
        )
    ms["sedentary_proxy_minutes"] = (
        mv("sedentary_proxy_minutes", r1(rng.gauss(430, 60)), "low")
        if full
        else none_metric(
            "sedentary_proxy_minutes",
            "wear_below_20h",
            f"Needs >=20 h wear; found {day.wear_min / 60:.1f} h.",
        )
    )
    ms["trimp_integrated"] = (
        mv("trimp_integrated", load, "low", win=win, details={"saturated": 0.0})
        if full
        else none_metric(
            "trimp_integrated",
            "wear_below_20h",
            f"Needs >=20 h wear and >=90% HR coverage; found {day.wear_min / 60:.1f} h at {day.hr_cov:.0f}%.",
        )
    )
    if full:
        ms["daily_strain"] = mv(
            "daily_strain",
            v["daily_strain"],
            "low",
            win=win,
            details={"trimp_integrated": load},
        )
    elif day.i == TODAY:
        ms["daily_strain"] = mv(
            "daily_strain",
            r1(strain_of(load * 0.6)),
            "low",
            reasons=[
                (
                    "day_in_progress",
                    "Day is still in progress; value covers the observed portion only.",
                )
            ],
            win=(day.start, NOW_TS),
        )
    else:
        ms["daily_strain"] = none_metric(
            "daily_strain",
            "wear_below_20h",
            f"Needs >=20 h wear; found {day.wear_min / 60:.1f} h.",
        )
    ms["acute_chronic_workload_ratio"] = none_metric(
        "acute_chronic_workload_ratio",
        "insufficient_history",
        f"Needs 35 complete calendar days of load; {i} available.",
    )
    ms["resting_energy_expenditure"] = mv("resting_energy_expenditure", REE, "ok")
    ex = sum(w["energy_gross_kcal"] or 0 for w in day.workouts)
    ms["exercise_energy_gross"] = (
        mv("exercise_energy_gross", r1(ex), "low", count=len(day.workouts))
        if day.workouts
        else mv(
            "exercise_energy_gross",
            None,
            "insufficient",
            reasons=[
                (
                    "no_eligible_exercise",
                    "No exercise interval of >=10 min with >=90% HR coverage.",
                )
            ],
        )
    )
    ms["vo2max_hr_ratio"] = mv(
        "vo2max_hr_ratio",
        r1(15.3 * HRMAX / HRREST),
        "low",
        reasons=[
            (
                "extrapolated_inputs",
                "HRmax is age-predicted (Tanaka), not measured; population differs from the validation study.",
            )
        ],
    )
    v["vo2max_hr_ratio"] = r1(15.3 * HRMAX / HRREST)
    # recovery
    wh = week_baseline(i, "ln_rmssd")
    wr = week_baseline(i, "resting_hr_sleep")
    if wh:
        d = ln_v - wh[0]
        ms["ln_rmssd_deviation"] = mv(
            "ln_rmssd_deviation",
            round(d, 3),
            "low",
            details={
                "percent": round(100 * (math.exp(d) - 1), 1),
                "baseline_mean": round(wh[0], 3),
                "baseline_sd": round(wh[1], 3),
                "swc": round(max(0.5 * wh[1], 0.03), 3),
            },
        )
    else:
        ms["ln_rmssd_deviation"] = none_metric(
            "ln_rmssd_deviation",
            "baseline_building",
            "Needs >=5 valid nights in the preceding 7 days.",
        )
    if wr:
        ms["resting_hr_deviation"] = mv(
            "resting_hr_deviation",
            r1(rhr - wr[0]),
            "low",
            details={"baseline_mean": r1(wr[0]), "baseline_sd": round(wr[1], 2)},
        )
    else:
        ms["resting_hr_deviation"] = none_metric(
            "resting_hr_deviation",
            "baseline_building",
            "Needs >=5 prior sleep resting HR values in the preceding 7 days.",
        )
    if wh and wr:
        zh = (ln_v - wh[0]) / max(wh[1], 0.05)
        zr = (rhr - wr[0]) / max(wr[1], 2.0)
        hc = max(0.0, min(100.0, 70 + 15 * zh))
        rc = max(0.0, min(100.0, 70 - 15 * zr))
        score = r1(0.5 * hc + 0.2 * rc + 0.3 * comp)
        v["readiness_score"] = score
        comps = [
            {
                "id": "hrv_component",
                "label": "HRV",
                "value": r1(hc),
                "weight": 0.5,
                "unit": "points",
                "source_metric": "ln_rmssd",
            },
            {
                "id": "rhr_component",
                "label": "Resting HR",
                "value": r1(rc),
                "weight": 0.2,
                "unit": "points",
                "source_metric": "resting_hr_sleep",
            },
            {
                "id": "sleep_component",
                "label": "Sleep",
                "value": comp,
                "weight": 0.3,
                "unit": "points",
                "source_metric": "sleep_component",
            },
        ]
        ms["readiness_score"] = mv("readiness_score", score, "low", comps=comps)
    else:
        ms["readiness_score"] = none_metric(
            "readiness_score",
            "baseline_building",
            "Calibrating: needs >=5 prior values in each 7-day baseline.",
        )
    # unusual pattern
    ms["unusual_pattern_flag"] = unusual(day, ms)
    # circadian
    if full:
        fit_cosine(day)
        for k in ("hr_cosinor_mesor", "hr_cosinor_amplitude", "hr_cosinor_acrophase"):
            ms[k] = mv(
                k,
                v[k],
                "ok" if k != "hr_cosinor_acrophase" else "low",
                cov=day.hr_cov,
                count=rng.randint(272, 288),
            )
    else:
        for k in ("hr_cosinor_mesor", "hr_cosinor_amplitude", "hr_cosinor_acrophase"):
            ms[k] = none_metric(
                k,
                "bins_below_80pct",
                "Needs >=231 of 288 five-minute bins with >=240 accepted seconds; found fewer.",
            )
    if (
        i >= 6
        and i != SHORT_DAY
        and all(DAYS[j].has_data for j in range(i - 6, i + 1))
        and i != TODAY
    ):
        ms["interdaily_stability"] = mv(
            "interdaily_stability", round(0.62 + rng.gauss(0, 0.03), 2), "low"
        )
        ms["intradaily_variability"] = mv(
            "intradaily_variability", round(0.88 + rng.gauss(0, 0.06), 2), "low"
        )
    else:
        for k in ("interdaily_stability", "intradaily_variability"):
            ms[k] = none_metric(
                k, "insufficient_history", "Needs 7 complete days of hourly activity."
            )
    for key in ("skin_temperature_index", "skin_temperature_deviation"):
        ms[key] = none_metric(
            key,
            "thermal_coverage_insufficient",
            "Synthetic fixture has no eligible thermal sleep samples.",
        )
    ms["spo2_sleep"] = none_metric(
        "spo2_sleep",
        "no_spo2_window",
        "The strap reported no oxygen measurement window during this sleep.",
    )
    ms["autonomic_load_still"] = stress_metric(day)
    ms.update(whoop_estimates(day, ms))
    assert set(ms) == set(DAILY_IDS), set(ms) ^ set(DAILY_IDS)
    return ms


STRESS_LEVELS = ("Low", "Moderate", "Elevated", "High")
STRESS_BLOCKS = ((9.5, 0.12), (11.0, 0.31), (14.5, 0.58), (16.0, 0.83))


def stress_windows(day: Day) -> list[tuple[int, str, int | None, float | None]]:
    """Invented 5-min windows: four 25-min still blocks scored, nights excluded."""
    sr = day.sleep_ref
    upto = NOW_TS if day.i == TODAY else day.end
    out: list[tuple[int, str, int | None, float | None]] = []
    for ts in range(day.start, upto - 299, 300):
        hour = (ts - day.start) / 3600
        block = next((s for h, s in STRESS_BLOCKS if h <= hour < h + 25 / 60), None)
        if block is not None:
            score = round(min(1.0, block + 0.02 * ((ts // 300) % 3)), 3)
            level = 0 if score < 0.25 else 1 if score < 0.5 else 2 if score < 0.75 else 3
            out.append((ts, "scored", level, score))
        elif (sr and sr["onset_ts"] - 1800 <= ts < sr["final_awakening_ts"]) or hour >= 23:
            out.append((ts, "excluded", None, None))
        else:
            out.append((ts, "not_still", None, None))
    return out


def stress_metric(day: Day) -> dict[str, Any]:
    if not day.has_data or day.i == SHORT_DAY:
        return none_metric(
            "autonomic_load_still",
            "no_still_waking_windows",
            "No 5-minute waking window was still enough, worn and covered by heart rate and motion data.",
        )
    if day.i < 7:
        return none_metric(
            "autonomic_load_still",
            "fewer_than_5_prior_nights",
            "Building your baseline: needs HRV from 5 of the previous 7 nights.",
        )
    if day.i == 9:
        return mv(
            "autonomic_load_still",
            None,
            "insufficient",
            reasons=[
                (
                    "rr_coverage_still_low",
                    "2 of 20 still waking windows have usable beat-to-beat data; needs at least 3 and half of them.",
                )
            ],
            cov=10.0,
            details={"still_windows": 20.0, "scored_windows": 2.0, "rr_coverage_still_pct": 10.0},
        )
    scored = [w for w in stress_windows(day) if w[1] == "scored"]
    if len(scored) < 3:
        return none_metric(
            "autonomic_load_still",
            "rr_coverage_still_low",
            "Too few still waking windows have usable beat-to-beat data.",
        )
    minutes = [0.0, 0.0, 0.0, 0.0]
    for w in scored:
        minutes[w[2] or 0] += 5.0
    details: dict[str, float | None] = {
        "still_windows": float(len(scored)),
        "scored_windows": float(len(scored)),
        "rr_coverage_still_pct": 100.0,
        "resting_hr_sleep": float(HRREST),
        "ln_rmssd_baseline_7d": 3.8,
        **{f"level_{i}_minutes": m for i, m in enumerate(minutes)},
    }
    value = round(100 * mean([w[3] or 0.0 for w in scored]), 1)
    return mv(
        "autonomic_load_still",
        value,
        "low",
        cov=100.0,
        count=len(scored),
        win=(day.start, NOW_TS if day.i == TODAY else day.end),
        details=details,
    )


def stress_strip(day: Day) -> dict[str, Any]:
    metric = day.metrics["autonomic_load_still"]
    visible = metric["value"] is not None
    windows = stress_windows(day) if visible else []
    return {
        "date": iso(day.date),
        "start_ts": day.start,
        "end_ts": day.end,
        "step_s": 300,
        "visible": visible,
        "level_labels": list(STRESS_LEVELS),
        "metric": metric,
        "t": [w[0] for w in windows],
        "state": [w[1] for w in windows],
        "level": [w[2] for w in windows],
        "score": [w[3] for w in windows],
    }


def unusual(day: Day, ms: dict[str, dict[str, Any]]) -> dict[str, Any]:
    def cand(d: Day) -> bool | None:
        i = d.i
        if not d.has_data or i < 14:
            return None
        parts = []
        for key, floor, tf, thr in (
            ("resting_hr_sleep", 2.0, lambda x: x, 3.0),
            ("ln_rmssd", 0.05, lambda x: x, math.log(0.9)),
            ("respiratory_rate_sleep", 1.0, lambda x: x, 2.0),
        ):
            val = d.vals.get(key)
            b = personal_baseline(i, key, tf)
            if val is None or b is None:
                return None
            delta = val - b["median"]
            z = delta / max(1.4826 * b["mad"], floor)
            parts.append(
                (z >= 2 and delta >= thr) if key != "ln_rmssd" else (z <= -2 and delta <= thr)
            )
        return all(parts)

    c0 = cand(day)
    if c0 is None:
        return mv(
            "unusual_pattern_flag",
            None,
            "insufficient",
            reasons=[
                (
                    "baseline_building",
                    "Needs three valid 28-day baselines (>=14 days, >=5 in the last 7).",
                )
            ],
            text="unknown",
        )
    if not c0:
        return mv("unusual_pattern_flag", 0.0, "low", text="false")
    c1 = cand(DAYS[day.i - 1]) if day.i > 0 else None
    if c1 is None:
        return mv(
            "unusual_pattern_flag",
            None,
            "insufficient",
            reasons=[
                (
                    "awaiting_second_day",
                    "Today is a candidate; yesterday's inputs are unavailable.",
                )
            ],
            text="unknown",
        )
    return mv(
        "unusual_pattern_flag",
        1.0 if c1 else 0.0,
        "low",
        text="true" if c1 else "false",
    )


for _d in DAYS:
    _d.metrics = day_metrics(_d)
    # backfill vals used by trends
    for _k, _m in _d.metrics.items():
        if _m["value"] is not None:
            _d.vals[_k] = _m["value"]


# --------------------------------------------------------------------------- response builders


def wear_split(day: Day) -> dict[str, float]:
    if not day.has_data:
        return {
            "on": 0.0,
            "probable_on": 0.0,
            "off": 0.0,
            "unknown": r1((day.end - day.start) / 60),
        }
    probable = 22.0
    total = (NOW_TS - day.start) / 60 if day.i == TODAY else (day.end - day.start) / 60
    on = day.wear_min - probable
    off = r1(max(0.0, total - day.wear_min - 8))
    unknown = r1(max(0.0, total - on - probable - off))
    if day.i == TODAY:
        unknown += (day.end - NOW_TS) / 60
    return {"on": r1(on), "probable_on": probable, "off": off, "unknown": r1(unknown)}


def day_quality(day: Day) -> str:
    if not day.has_data:
        return "insufficient"
    if day.wear_min < 1200 or day.hr_cov < 90:
        return "low"
    return "ok" if day.hr_cov >= 95 else "low"


def hr_zones_for(day: Day) -> dict[str, Any] | None:
    if not day.has_data:
        return None
    zm = {k: 0.0 for k in ZONE_MIN["properties"]}
    for w in day.workouts:
        for k, x in w["zone_minutes"].items():
            zm[k] += x
    valid = day.wear_min * day.hr_cov / 100
    zm["below_zone"] = r1(valid - sum(zm[k] for k in zm if k not in ("below_zone", "unknown")))
    zm["unknown"] = r1((NOW_TS - day.start if day.i == TODAY else day.end - day.start) / 60 - valid)
    zm = {k: r1(x) for k, x in zm.items()}
    return {
        "scheme": "hrr_40_60_70_80_90",
        "hrmax": HRMAX,
        "hrrest": float(HRREST),
        "boundaries_bpm": [
            r1(HRREST + p * (HRMAX - HRREST)) for p in (0.4, 0.6, 0.7, 0.8, 0.9, 1.0)
        ],
        "minutes": zm,
    }


def insights_for(day: Day) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    ms = day.metrics
    for key, label, unit in (
        ("resting_hr_sleep", "Sleeping resting HR", "bpm"),
        ("ln_rmssd", "Nocturnal HRV (ln RMSSD)", ""),
        ("respiratory_rate_sleep", "Sleep respiratory rate", "breaths/min"),
    ):
        dev = ms[key]["deviation"]
        if dev and abs(dev["z"]) >= 1.0:
            d = "up" if dev["delta"] > 0 else "down"
            if key == "ln_rmssd":
                pct = round(100 * (math.exp(dev["delta"]) - 1))
                text = (
                    f"{label} is {abs(pct)}% {'above' if pct > 0 else 'below'} your 28-day median."
                )
            else:
                text = f"{label} is {abs(dev['delta']):.1f} {unit} {'above' if dev['delta'] > 0 else 'below'} your 28-day median."
            out.append({"id": f"ins-{key}", "metric_id": key, "direction": d, "text": text})
    sd_ = ms["sleep_duration_24h"]["value"]
    if sd_ is not None and sd_ < TARGET - 45:
        out.append(
            {
                "id": "ins-sleep",
                "metric_id": "sleep_duration_24h",
                "direction": "down",
                "text": f"Recorded sleep was {int(TARGET - sd_)} min below your {TARGET}-min target.",
            }
        )
    if day.workouts:
        w = day.workouts[0]
        out.append(
            {
                "id": "ins-workout",
                "metric_id": "trimp_integrated",
                "direction": None,
                "text": f"One exercise interval of {int(w['duration_min'])} min with average HR {w['avg_hr']:.0f} bpm.",
            }
        )
    return out[:4]


def profile_used() -> dict[str, Any]:
    return {
        "age_years": AGE,
        "sex": SEX,
        "hrmax": HRMAX,
        "hrmax_source": "tanaka",
        "hrrest": float(HRREST),
        "hrrest_source": "override",
        "sleep_target_min": TARGET,
    }


def day_summary(day: Day) -> dict[str, Any]:
    ms = day.metrics
    annotate_metrics(ms, AGE, SEX, (180.0, "2024-01-23 to 2024-01-29"))
    return {
        "date": iso(day.date),
        "timezone": TZ_NAME,
        "utc_offset_s": int(
            datetime(day.date.year, day.date.month, day.date.day, tzinfo=TZ)
            .utcoffset()
            .total_seconds()
        ),
        "start_ts": day.start,
        "end_ts": day.end,
        "duration_s": day.end - day.start,
        "complete": day.complete,
        "has_data": day.has_data,
        "computed_at": NOW_TS if day.i == TODAY else day.end + 1800,
        "method_version": METHOD_VERSION,
        "quality": day_quality(day),
        "wear": wear_split(day),
        "profile_used": profile_used(),
        "sleep": day.sleep_ref if day.has_data else None,
        "hr_zones": hr_zones_for(day),
        "workouts": day.workouts,
        "insights": insights_for(day) if day.has_data else [],
        "metrics": ms,
    }


def hr_series(day: Day, start: int, end: int, step: int) -> dict[str, Any]:
    full = synth_hr_day(day)
    t, b, lo, hi = [], [], [], []
    for s0 in range(start, end, step):
        vals = [x for x in full[s0 - day.start : s0 - day.start + step] if x is not None]
        t.append(s0)
        if step == 1:
            b.append(vals[0] if vals else None)
        elif len(vals) >= max(1, step // 2):
            b.append(r1(mean(vals)))
            lo.append(min(vals))
            hi.append(max(vals))
        else:
            b.append(None)
            lo.append(None)
            hi.append(None)
    pts: dict[str, Any] = {
        "t": t,
        "bpm": b,
        "min": lo if step > 1 else None,
        "max": hi if step > 1 else None,
    }
    return {
        "date": iso(day.date),
        "start_ts": start,
        "end_ts": end,
        "step_s": step,
        "agg": "none" if step == 1 else "mean",
        "points": pts,
    }


def rr_series(day: Day) -> dict[str, Any]:
    lr = random.Random(SEED + 99)
    sr = day.sleep_ref
    assert sr
    start = sr["onset_ts"] + 2 * 3600
    end = start + 1800
    t: list[int] = []
    rr: list[list[float]] = []
    art: list[list[bool]] = []
    phase = 0.0
    for s in range(start, end):
        phase += 2 * math.pi * 0.245
        n = 2 if lr.random() < 0.17 else 1
        recs, flags = [], []
        for _ in range(n):
            base = 60000 / (day.vals["resting_hr_sleep"] + 3)
            v = base + 45 * math.sin(phase) + lr.gauss(0, 18)
            bad = lr.random() < 0.012
            if bad:
                v *= lr.choice([0.55, 1.7])
            recs.append(round(v))
            flags.append(bad)
        t.append(s)
        rr.append([float(x) for x in recs])
        art.append(flags)
    return {
        "date": iso(day.date),
        "start_ts": start,
        "end_ts": end,
        "ordering_verified": True,
        "records": {"t": t, "rr_ms": rr, "artifact": art},
    }


def activity_series(day: Day) -> dict[str, Any]:
    lr = random.Random(SEED + 7)
    sr = day.sleep_ref
    assert sr
    t, act, wear = [], [], []
    wk = day.workouts[0] if day.workouts else None
    for m in range(1440):
        ts = day.start + m * 60
        t.append(ts)
        if (
            9 * 60 + 20 <= m < 9 * 60 + 25
            or 13 * 60 + 33 <= m < 13 * 60 + 45
            or 20 * 60 + 10 <= m < 20 * 60 + 50
        ):
            act.append(None)
            wear.append("off" if 20 * 60 + 10 <= m < 20 * 60 + 50 else "unknown")
            continue
        if sr["onset_ts"] <= ts < sr["final_awakening_ts"]:
            st = day.states[(ts - sr["onset_ts"]) // 60]
            a = (
                None
                if st == "unknown"
                else (lr.uniform(0.0, 0.8) if st == "sleep" else lr.uniform(3, 14))
            )
        elif wk and wk["start_ts"] <= ts < wk["end_ts"]:
            a = lr.uniform(10, 28)
        else:
            a = lr.uniform(0.2, 9) if lr.random() > 0.35 else lr.uniform(0, 1)
        act.append(None if a is None else r1(a))
        wear.append("on" if a is not None else "unknown")
    return {
        "date": iso(day.date),
        "start_ts": day.start,
        "end_ts": day.end,
        "step_s": 60,
        "t": t,
        "orientation_activity": act,
        "wear": wear,
    }


def sleep_night(day: Day) -> dict[str, Any]:
    lr = random.Random(SEED + 3)
    sr = day.sleep_ref
    assert sr
    t, hr, rm, rs = [], [], [], []
    rhr = day.vals["resting_hr_sleep"]
    for k, s0 in enumerate(range(sr["onset_ts"], sr["final_awakening_ts"], 300)):
        frac = k / ((sr["final_awakening_ts"] - sr["onset_ts"]) / 300)
        t.append(s0)
        wake = day.states[min(len(day.states) - 1, k * 5)] == "wake"
        hr.append(
            r1(rhr + 6 * math.exp(-4 * frac) + 4 * frac**3 + (6 if wake else 0) + lr.gauss(0, 0.7))
        )
        if wake or k < 6:
            rm.append(None)
            rs.append(None)
        else:
            rm.append(r1(day.vals["rmssd"] * (1 + 0.15 * math.sin(frac * 5)) + lr.gauss(0, 3)))
            rs.append(r1(day.vals["respiratory_rate_sleep"] + lr.gauss(0, 0.4)))
    nap = day.vals.get("nap_min", 0.0)
    naps = []
    if nap:
        n0 = local_ts(day.date, 14.3)
        naps = [{"start_ts": n0, "end_ts": n0 + int(nap * 60), "duration_min": nap}]
    return {
        "context": {
            "usual": {
                "date": iso(day.date),
                "from": iso(day.date - timedelta(days=28)),
                "to": iso(day.date - timedelta(days=1)),
                "excluded_habits": [],
                "excluded_nights": 0,
                "unknown_journal_nights": 0,
                "items": [],
            },
            "journal_date": (day.date - timedelta(days=1)).isoformat(),
            "habits": [],
            "excluded_habits": [],
            "comparison": {
                key: {
                    "value": None,
                    "median": None,
                    "difference": None,
                    "n": 0,
                    "quality": "insufficient",
                    "reason": "fewer than 3 comparable nights",
                }
                for key in (
                    "resting_hr_sleep",
                    "rmssd",
                    "total_sleep_time",
                    "wake_after_sleep_onset",
                    "respiratory_rate_sleep",
                )
            },
        },
        "date": iso(day.date),
        "timezone": TZ_NAME,
        "window": sr,
        "bed_time_ts": None,
        "epochs": {
            "start_ts": sr["onset_ts"],
            "step_s": 60,
            "states": day.states,
            "probability": [None] * len(day.states),
            "probabilities": [None] * len(day.states),
            "flags": [
                ["insufficient_signal"] if state == "unknown" else [] for state in day.states
            ],
        },
        "overnight": {"t": t, "hr_bpm": hr, "rmssd_ms": rm, "resp_rpm": rs},
        "naps": naps,
        "stages_supported": False,
        "experimental": True,
        "validation": None,
        "stage_summary": None,
        "flags": ["naps_may_be_missed", "no_validated_staging_model"],
        "limitations": [
            "Sleep/wake is inferred from wrist stillness and HR; it is an estimate.",
            "Estimated stages require installed PSG-trained weights and a measured evaluation; none is available in this fallback example.",
        ],
    }


def stage_agreement(counts: list[list[int]]) -> dict[str, Any]:
    """Arithmetic for an explicitly artificial confusion matrix (not model results)."""
    total = sum(map(sum, counts))
    rows = [sum(row) for row in counts]
    cols = [sum(row[j] for row in counts) for j in range(4)]
    accuracy = sum(counts[i][i] for i in range(4)) / total
    expected = sum(a * b for a, b in zip(rows, cols, strict=True)) / total**2
    groups = ((0,), (1, 2), (3,))
    collapsed = [[sum(counts[i][j] for i in a for j in b) for b in groups] for a in groups]
    acc3 = sum(collapsed[i][i] for i in range(3)) / total
    exp3 = sum(sum(collapsed[i]) * sum(row[i] for row in collapsed) for i in range(3)) / total**2
    stages = {}
    f1 = []
    for i, stage in enumerate(STAGES):
        tp = counts[i][i]
        fn, fp = rows[i] - tp, cols[i] - tp
        tn = total - tp - fn - fp
        stages[stage] = {
            "sensitivity": tp / rows[i],
            "specificity": tn / (tn + fp),
            "ppv": tp / cols[i],
            "reference_epochs": rows[i],
            "predicted_epochs": cols[i],
            "ci95": {key: None for key in ("sensitivity", "specificity", "ppv")},
        }
        f1.append(2 * tp / (2 * tp + fn + fp))
    return {
        "kappa_4class": (accuracy - expected) / (1 - expected),
        "kappa_3class": (acc3 - exp3) / (1 - exp3),
        "accuracy": accuracy,
        "accuracy_3class": acc3,
        "macro_f1": mean(f1),
        "stages": stages,
        "ci95": {
            key: None
            for key in ("kappa_4class", "kappa_3class", "accuracy", "accuracy_3class", "macro_f1")
        },
    }


def synthetic_stage_validation() -> dict[str, Any]:
    # Four identical invented subjects: each has 7 correct and 1 of each error per row.
    counts = [[28 if i == j else 4 for j in range(4)] for i in range(4)]
    shown = [row[:] for row in counts]
    shown[0][0] -= 4
    matrix5 = [row + [4 if i == 0 else 0] for i, row in enumerate(shown)]
    primary, displayed = stage_agreement(counts), stage_agreement(shown)
    groups = ((0,), (1, 2), (3,))
    collapsed = [[sum(counts[i][j] for i in a for j in b) for b in groups] for a in groups]
    ba = {
        "unit": "min",
        "n_nights": 4,
        "bias": 0.0,
        "loa_low": -1.96 * math.sqrt(200 / 3),
        "loa_high": 1.96 * math.sqrt(200 / 3),
        "proportional_bias_slope": None,
        "ci95": {key: None for key in ("bias", "loa_low", "loa_high", "proportional_bias_slope")},
        "loa_unavailable_reason": None,
    }
    return {
        "status": "synthetic",
        "agreement": "not_evaluated",
        "model_version": "synthetic-contract-example-not-a-model",
        "external_validation": None,
        "model_sha256": None,
        "dataset": "Synthetic example — not validation",
        "dataset_version": "synthetic_v1",
        "dataset_doi": "",
        "dataset_license": "MIT",
        "protocol": "leave_one_subject_out",
        "n_subjects": 4,
        "n_nights": 4,
        "n_epochs": 160,
        "eligible_epochs": 160,
        "displayed_epochs": 156,
        "excluded_nights": 0,
        "failed_thresholds": [
            "synthetic_not_validation",
            "fewer_than_20_subjects",
            "fewer_than_10_complete_nights",
        ],
        "domain_shift": "apple_watch_to_whoop_unvalidated",
        **{
            key: primary[key]
            for key in ("kappa_4class", "kappa_3class", "accuracy", "accuracy_3class", "stages")
        },
        "subject_mean": primary,
        "pooled": primary,
        "displayed_conditional": displayed,
        "displayed_sensitivity": {stage: shown[i][i] / 40 for i, stage in enumerate(STAGES)},
        "confusion_matrix": {
            "reference_order": list(STAGES),
            "prediction_order": list(STAGES),
            "counts": counts,
        },
        "displayed_confusion_matrix": {
            "reference_order": list(STAGES),
            "prediction_order": [*STAGES, "unknown"],
            "counts": matrix5,
        },
        "confusion_matrix_3class": collapsed,
        "bland_altman": {key: dict(ba) for key in (*STAGES, "tst", "waso")},
        "brier_score": None,
        "reliability_bins": [],
        "limitations": [
            "Entirely synthetic contract example. No participant data or learned model was used.",
            "Agreement values are arithmetic from invented matrices, not PSG validation.",
            "Bland–Altman examples use invented errors [-10, 0, 0, 10] minutes; CIs were not estimated.",
        ],
    }


def staged_sleep_night(day: Day) -> dict[str, Any]:
    night = sleep_night(day)
    binary = night["epochs"]["states"]
    states = []
    for i in range(2 * len(binary)):
        base = binary[i // 2]
        phase = i % 180
        states.append(
            base
            if base != "sleep"
            else "light"
            if phase < 60 or 100 <= phase < 120
            else "deep"
            if phase < 100
            else "rem"
        )
    probability: list[float | None] = []
    distributions: list[dict[str, float] | None] = []
    flags = []
    for i, stage in enumerate(states):
        if i == 100:
            states[i] = "unknown"
            probability.append(None)
            distributions.append(dict.fromkeys(STAGES, 0.25))
            flags.append(["low_stage_confidence"])
        elif i == 101 or stage == "unknown":
            states[i] = "unknown"
            probability.append(None)
            distributions.append(None)
            flags.append(["insufficient_signal"])
        else:
            probability.append(0.7)
            distributions.append({key: 0.7 if key == stage else 0.1 for key in STAGES})
            flags.append([])
    night.update(
        {
            "epochs": {
                "start_ts": night["epochs"]["start_ts"],
                "step_s": 30,
                "states": states,
                "probability": probability,
                "probabilities": distributions,
                "flags": flags,
            },
            "stages_supported": True,
            "validation": synthetic_stage_validation(),
            "stage_summary": None,
            "flags": ["synthetic_example", "domain_shift_unvalidated"],
            "limitations": [
                "Synthetic example — not validation. Stages and probabilities are invented for contract testing.",
                "PSG-trained Apple Watch models require new validation for WHOOP. No diagnosis.",
            ],
        }
    )
    known = 1 - states.count("unknown") / len(states)
    longest_unknown = max(
        (len(run) for run in "".join("?" if v == "unknown" else " " for v in states).split()),
        default=0,
    )
    if known >= 0.9 and longest_unknown <= 10:
        minutes = {stage: 0.5 * states.count(stage) for stage in (*STAGES, "unknown")}
        tst = sum(minutes[stage] for stage in STAGES[1:])
        onset = next((i for i, stage in enumerate(states) if stage in STAGES[1:]), None)

        def latency(stage: str) -> float | None:
            idx = next((i for i, value in enumerate(states) if value == stage), None)
            if idx is None or onset is None or "unknown" in states[: idx + 1]:
                return None
            return (idx - onset) * 0.5

        night["stage_summary"] = {
            "minutes": minutes,
            "percent_of_interval": {
                key: 100 * value / (0.5 * len(states)) for key, value in minutes.items()
            },
            "percent_of_estimated_sleep": {
                key: 100 * minutes[key] / tst if key != "wake" and tst else None for key in STAGES
            },
            "estimated_tst_min": tst,
            "known_stage_coverage_pct": known * 100,
            "unrepresented_seconds": 0,
            "deep_latency_min": latency("deep"),
            "rem_latency_min": latency("rem"),
            "descriptive_cycle_count": None,
        }
    return night


def validate_sleep_night(night: dict[str, Any]) -> list[str]:
    """Check cross-field hypnogram invariants beyond the structural schema DSL."""
    errors = []
    epochs = night["epochs"]
    if epochs is None:
        if night["stages_supported"] or night["stage_summary"] is not None:
            errors.append("absent epochs cannot support stages or a stage summary")
        return errors
    states = epochs["states"]
    if any(len(epochs[key]) != len(states) for key in ("probability", "probabilities", "flags")):
        return ["hypnogram array lengths differ"]
    staged = night["stages_supported"]
    if epochs["step_s"] != (30 if staged else 60):
        errors.append("hypnogram cadence disagrees with staging capability")
    allowed = {*STAGES, "unknown"} if staged else {"sleep", "wake", "unknown"}
    if set(states) - allowed:
        errors.append("hypnogram mixes binary and stage states")
    if staged and night["validation"] is None:
        errors.append("stages require an evaluation artifact")
    if not staged and night["stage_summary"] is not None:
        errors.append("binary fallback cannot carry a stage summary")
    if night["window"] is None:
        errors.append("hypnogram must be inside a sleep window")
    elif (
        epochs["start_ts"] < night["window"]["onset_ts"]
        or epochs["start_ts"] + len(states) * epochs["step_s"]
        > night["window"]["final_awakening_ts"]
    ):
        errors.append("hypnogram exceeds sleep window")
    for state, probability, distribution, flags in zip(
        states, epochs["probability"], epochs["probabilities"], epochs["flags"], strict=True
    ):
        if distribution is not None and not math.isclose(
            sum(distribution.values()), 1, abs_tol=1e-6
        ):
            errors.append("stage probabilities do not sum to one")
        if state == "unknown" and (probability is not None or not flags):
            errors.append("unknown epoch requires null chosen probability and a reason")
        if not staged and (probability is not None or distribution is not None):
            errors.append("binary fallback must not invent probabilities")
        if staged and state in STAGES:
            if (
                probability is None
                or distribution is None
                or probability < 0.5
                or not math.isclose(probability, distribution[state], abs_tol=1e-6)
            ):
                errors.append("known stage requires its posterior >=0.5")
        if (
            staged
            and state == "unknown"
            and distribution is not None
            and "low_stage_confidence" not in flags
        ):
            errors.append("abstention with probabilities requires low_stage_confidence")
    summary = night["stage_summary"]
    if summary is not None:
        for stage in (*STAGES, "unknown"):
            minutes = 0.5 * states.count(stage)
            if not math.isclose(summary["minutes"][stage], minutes, abs_tol=1e-6):
                errors.append("stage minutes disagree with epochs")
            if not math.isclose(
                summary["percent_of_interval"][stage],
                100 * minutes / (0.5 * len(states)),
                abs_tol=1e-6,
            ):
                errors.append("stage interval percentages disagree with epochs")
        if summary["known_stage_coverage_pct"] < 90:
            errors.append("stage summary coverage below 90 percent")
    validation = night["validation"]
    if validation is not None:
        for key in ("kappa_4class", "kappa_3class", "accuracy", "accuracy_3class", "stages"):
            if validation[key] != validation["subject_mean"][key]:
                errors.append("validation aliases disagree with subject means")
        for key, columns in (
            ("confusion_matrix", list(STAGES)),
            ("displayed_confusion_matrix", [*STAGES, "unknown"]),
        ):
            matrix = validation[key]
            if (
                matrix["reference_order"] != list(STAGES)
                or matrix["prediction_order"] != columns
                or len(matrix["counts"]) != 4
                or any(len(row) != len(columns) for row in matrix["counts"])
            ):
                errors.append("confusion matrix shape/order is invalid")
            if sum(map(sum, matrix["counts"])) != validation["eligible_epochs"]:
                errors.append("confusion matrix count disagrees with eligible epochs")
        if validation["status"] == "synthetic" and validation["agreement"] != "not_evaluated":
            errors.append("synthetic data cannot claim measured agreement")
    return errors


def trend(metric_id: str, days: int = 30) -> dict[str, Any]:
    row = next(r for r in CATALOGUE_ROWS if r[0] == metric_id)
    tf: Callable[[float], float] = math.log if metric_id == "rmssd" else (lambda x: x)
    inv: Callable[[float], float] = math.exp if metric_id == "rmssd" else (lambda x: x)
    floor = TREND_BASELINE_FLOOR.get(metric_id)
    idxs = list(range(N_DAYS - days, N_DAYS))
    pts = []
    for i in idxs:
        d = DAYS[i]
        m = d.metrics[metric_id]
        b = personal_baseline(i, metric_id, tf)
        lo = med = hi = None
        if b:
            half = max(1.4826 * b["mad"], floor if floor else 0.0)
            lo, med, hi = (round(inv(b["median"] + k), 2) for k in (-half, 0, half))
        pts.append(
            {
                "date": iso(d.date),
                "value": m["value"],
                "quality": m["quality"],
                "coverage_pct": m["coverage_pct"],
                "baseline_low": lo,
                "baseline_median": med,
                "baseline_high": hi,
            }
        )
    vals = [(p["date"], p["value"]) for p in pts if p["value"] is not None]
    prev = [DAYS[i].metrics[metric_id]["value"] for i in range(max(0, idxs[0] - days), idxs[0])]
    prev_v = [x for x in prev if x is not None]
    pm = r1(mean(prev_v)) if prev_v else None
    latest = vals[-1] if vals else (None, None)
    valid = sum(
        1 for i in range(N_DAYS - 29, N_DAYS - 1) if DAYS[i].vals.get(metric_id) is not None
    )
    ready = pts[-1]["baseline_median"] is not None
    return {
        "metric_id": metric_id,
        "name": row[1],
        "unit": row[3],
        "timezone": TZ_NAME,
        "from": pts[0]["date"],
        "to": pts[-1]["date"],
        "evidence": row[4],
        "reference": None if latest[1] is None else reference_for(metric_id, latest[1], AGE, SEX),
        "quality_latest": pts[-1]["quality"],
        "baseline": {
            "state": "ready" if ready else "calibrating",
            "valid_days": valid,
            "required_days": 14,
            "science_defined": metric_id in TREND_BASELINE_FLOOR,
            "method": "median_mad_28d",
            "floor": floor,
        },
        "summary": {
            "latest": latest[1],
            "latest_date": latest[0],
            "previous_period_mean": pm,
            "delta": None if pm is None or latest[1] is None else r1(latest[1] - pm),
            "days_with_data": len(vals),
            "days_total": days,
        },
        "points": pts,
    }


def parse_refs() -> dict[str, dict[str, Any]]:
    text = SCIENCE.read_text(encoding="utf-8")
    refs: dict[str, dict[str, Any]] = {}
    for block in re.split(r"\n\s*\n", text):
        m = re.match(
            r"(?:<a id=\"r\d+\"></a>\n)?\*\*(R\d+)\.\*\*\s*(.*)",
            block.strip(),
            re.DOTALL,
        )
        if not m:
            continue
        key, body = m.group(1), " ".join(m.group(2).split())
        ym = re.search(r"^(.*?)\((\d{4})\)\.?\s*\*([^*]+)\*", body)
        if not ym:
            continue
        doi = re.search(r"DOI:(10\.[^\]\s)]+)", body)
        refs[key] = {
            "key": key,
            "authors": ym.group(1).strip().rstrip(","),
            "year": int(ym.group(2)),
            "title": ym.group(3).strip().rstrip("."),
            "doi": doi.group(1) if doi else None,
        }
    return refs


def catalogue() -> dict[str, Any]:
    refs = parse_refs()
    items = []
    for (
        id_,
        name,
        group,
        unit,
        ev,
        maxq,
        method,
        inputs,
        vr,
        rkeys,
        lims,
    ) in CATALOGUE_ROWS:
        cites = []
        for k in rkeys:
            r = refs.get(k)
            if r is None:
                raise SystemExit(f"reference {k} for {id_} not found in docs/science.md")
            cites.append(r)
        items.append(
            {
                "id": id_,
                "name": name,
                "group": group,
                "unit": unit,
                "evidence": ev,
                "max_quality": maxq,
                "is_estimate": ev != "standard",
                "is_pulso_convention": ev == "convention",
                "method": method,
                "inputs": inputs,
                "valid_range": vr,
                "citations": cites,
                "limitations": lims,
                "method_version": METHOD_VERSION,
                "science_anchor": id_,
                "population_norm": POPULATION_NORMS.get(id_),
            }
        )
    return {
        "method_version": METHOD_VERSION,
        "disclaimer": "Pulso is not a medical device. Metrics are wellness estimates, not diagnoses.",
        "items": items,
    }


def quality_report() -> dict[str, Any]:
    days = []
    for d in DAYS:
        if not d.has_data:
            days.append(
                {
                    "date": iso(d.date),
                    "hours_of_data": 0.0,
                    "level": 0,
                    "wear_on_min": 0.0,
                    "wear_probable_on_min": 0.0,
                    "wear_off_min": 0.0,
                    "wear_unknown_min": 1440.0,
                    "hr_coverage_pct": 0.0,
                    "accel_coverage_pct": None,
                    "rr_coverage_pct": None,
                    "rr_artifact_pct": None,
                }
            )
            continue
        w = wear_split(d)
        hours = r1(d.wear_min * d.hr_cov / 100 / 60)
        level = 4 if hours >= 20 else 3 if hours >= 12 else 2 if hours >= 6 else 1
        days.append(
            {
                "date": iso(d.date),
                "hours_of_data": hours,
                "level": level,
                "wear_on_min": w["on"],
                "wear_probable_on_min": w["probable_on"],
                "wear_off_min": w["off"],
                "wear_unknown_min": w["unknown"],
                "hr_coverage_pct": d.hr_cov,
                "accel_coverage_pct": r1(d.hr_cov - 1.2) if d.i != SHORT_DAY else 36.0,
                "rr_coverage_pct": None,
                "rr_artifact_pct": d.metrics["rr_artifact_pct"]["value"],
            }
        )
    show = DAYS[SHOW]
    gaps = [
        (show.start + 20 * 3600 + 600, 2400, "non_wear"),
        (show.start + 13 * 3600 + 2000, 720, "missing_history"),
        (show.start + 9 * 3600 + 1210, 300, "missing_history"),
        (DAYS[MISSING_DAY].start, 86400, "missing_history"),
    ]
    gl = [
        {"start_ts": s, "end_ts": s + ln, "duration_s": ln, "kind": k}
        for s, ln, k in sorted(gaps, key=lambda g: -g[0])
    ]
    return {
        "timezone": TZ_NAME,
        "from": iso(DATES[0]),
        "to": iso(DATES[-1]),
        "days": days,
        "gaps": gl,
        "longest_gap_s": max(g[1] for g in gaps),
    }


def sync_world() -> dict[str, Any]:
    t0 = NOW_TS - 4 * 3600
    runs = []
    for k in range(10):
        s = t0 - k * 86400 * 1 - (k * 1117 % 3000)
        runs.append(
            {
                "id": 40 - k,
                "started_at": s,
                "finished_at": s + 140 + (k * 37) % 90,
                "outcome": "partial" if k == 6 else ("strap_not_found" if k == 8 else "success"),
                "ack": k != 6,
                "records_received": 52000 - k * 1900 if k != 8 else 0,
                "records_committed": 52000 - k * 1900
                if k not in (6, 8)
                else (31000 if k == 6 else 0),
                "error": "Strap connection lost after 31000 records."
                if k == 6
                else ("Strap not found in range." if k == 8 else None),
                "note": None,
            }
        )
    return {"runs": runs}


# --------------------------------------------------------------------------- fixtures

FixtureSpec = tuple[str, str, Any]


def history_fixtures() -> list[FixtureSpec]:
    """History responses computed by the real backend over 400 invented days."""
    sys.path.insert(0, str(ROOT / "src"))
    from pulso import pipeline
    from pulso.api import history, queries
    from pulso.store import connect

    rng = random.Random(SEED + 15)
    conn = connect(":memory:")
    conn.execute("UPDATE profile SET timezone = ? WHERE id = 1", (TZ_NAME,))
    base = {
        "resting_hr_sleep": (58.0, 2.0),
        "rmssd": (48.0, 6.0),
        "total_sleep_time": (430.0, 40.0),
        "sleep_maintenance_efficiency": (90.0, 3.0),
        "daily_strain": (10.0, 3.0),
        "mvpa_minutes": (38.0, 15.0),
        "readiness_score": (64.0, 12.0),
        "resting_hr_daytime": (66.0, 3.0),
        "autonomic_load_still": (35.0, 8.0),
        "hr_coverage_pct": (88.0, 6.0),
        "wear_minutes": (1300.0, 60.0),
    }
    for back in range(399, -1, -1):
        day = NOW_LOCAL.date() - timedelta(days=back)
        midnight = int(datetime(day.year, day.month, day.day, tzinfo=TZ).timestamp())
        free = day.weekday() >= 5
        onset = midnight + int(rng.gauss(30 if free else -40, 20) * 60)
        wake = onset + int(rng.gauss(470 if free else 440, 25) * 60)
        metrics: dict[str, Any] = {
            key: {"value": None if back == 3 else round(rng.gauss(mean, spread), 2)}
            for key, (mean, spread) in base.items()
        }
        metrics["sleep_midpoint"] = {
            "value": ((onset + wake) / 2 - midnight) / 60 % 1440,
            "start_ts": onset,
            "end_ts": wake,
        }
        for key in history.HISTORY_IDS:
            metrics.setdefault(key, {"value": None})
        conn.execute(
            "INSERT INTO daily_metrics (date, family, metrics, quality, computed_at)"
            " VALUES (?, 'day', ?, '{}', 0)",
            (
                day.isoformat(),
                json.dumps({"has_data": back != 3, "end_ts": midnight + 86400, "metrics": metrics}),
            ),
        )
    ctx = queries.Context(conn, pipeline.Capabilities(), now=NOW_TS)
    month = history.resolve(ctx, "30d", None, None)
    export = {
        "from": month.first.isoformat(),
        "to": month.last.isoformat(),
        "timezone": TZ_NAME,
        "days": [
            {k: v for k, v in row.items() if k != "date"} for row in history.export_rows(ctx, month)
        ],
    }
    out: list[FixtureSpec] = [
        ("history_overview", "HistoryOverview", history.overview(ctx, month)),
        (
            "history_patterns",
            "HistoryPatterns",
            history.patterns(ctx, history.resolve(ctx, "90d", None, None)),
        ),
        (
            "history_detail",
            "HistoryDetail",
            history.metric_detail(ctx, "resting_hr_sleep", history.resolve(ctx, "90d", None, None)),
        ),
        ("history_export", "HistoryExport", export),
    ]
    for kind in ("week", "month"):
        data = history.overview(ctx, history.report_range(ctx, kind, None))
        out.append((f"report_{kind}", "HistoryOverview", data))
    conn.close()
    return out


def fixtures() -> list[FixtureSpec]:
    show, today, miss = DAYS[SHOW], DAYS[TODAY], DAYS[MISSING_DAY]
    runs = sync_world()["runs"]
    wk = show.workouts[0]
    idle = {
        "state": "idle",
        "progress_pct": None,
        "current": None,
        "last_success_at": runs[0]["finished_at"],
        "sync_overdue": False,
        "hours_since_complete_sync": None,
        "sync_freshness_reason": "no_complete_sync",
        "sync_alert": None,
        "history": runs,
        "collection": {
            "name": "Test strap",
            "sync_overdue": False,
            "hours_since_complete_sync": None,
            "sync_freshness_reason": "no_complete_sync",
            "sync_alert": None,
            "pending_since": None,
            "last_success_at": None,
            "last_attempt_at": None,
            "last_attempt_outcome": None,
            "watch_running": False,
            "watch_reason": "Not configured",
            "next_sync": None,
            "schedule_reason": "Not configured",
            "battery_pct": None,
            "battery_observed_at": None,
            "battery_reason": "No supported battery observation retained",
            "backlog_pages": None,
            "backlog_reason": "Page count at last range request; not a current measurement",
            "coverage_utc": [],
        },
    }
    running_run = {
        "id": 41,
        "started_at": NOW_TS,
        "finished_at": None,
        "outcome": "running",
        "ack": True,
        "records_received": 18432,
        "records_committed": 17920,
        "error": None,
        "note": None,
    }
    running = {**idle, "state": "running", "progress_pct": 36.5, "current": running_run}
    out: list[FixtureSpec] = [
        (
            "health",
            "Health",
            {
                "status": "ok",
                "version": "0.1.0",
                "schema_version": 1,
                "method_version": METHOD_VERSION,
                "api_version": 1,
            },
        ),
        ("profile", "Profile", PROFILE),
        (
            "profile_update_request",
            "ProfileUpdate",
            {k: v for k, v in PROFILE.items() if k != "updated_at"},
        ),
        (
            "devices",
            "DeviceList",
            {
                "devices": [
                    {
                        "id": "device-1",
                        "name": "WHOOP 5.0",
                        "model": "WHOOP 5.0",
                        "firmware": "50.44.1.0",
                        "firmware_reason": None,
                        "battery_received_ms": runs[0]["finished_at"] * 1000,
                        "battery_source": "Event",
                        "battery_quality": "historical",
                        "battery_reason": "Stored observation; current charge is unknown.",
                        "battery_pct": 63.0,
                        "battery_read_at": runs[0]["finished_at"],
                        "first_seen": local_ts(FIRST_DAY, 9.4),
                        "last_seen": runs[0]["finished_at"],
                        "last_sync_at": runs[0]["finished_at"],
                        "first_data_ts": local_ts(FIRST_DAY) - 3 * 3600,
                        "last_data_ts": NOW_TS - 4 * 3600 - 240,
                    }
                ]
            },
        ),
        (
            "device_research",
            "Research",
            {"items": [], "next_before": None, "limitation": "Synthetic empty research view."},
        ),
        (
            "device_timeline",
            "DeviceTimeline",
            {
                "device_id": "device-1",
                "items": [],
                "states": {"charging": None, "wear": None, "pack": None, "live": None},
                "limitation": "No synthetic transitions.",
            },
        ),
        ("device_ledger", "DeviceLedger", {"attempts": []}),
        ("sync_status_idle", "SyncStatus", idle),
        ("sync_status_running", "SyncStatus", running),
        ("sync_request", "SyncRequest", {"ack": True}),
        (
            "import_result",
            "ImportResult",
            {
                "import_id": 3,
                "filename": "export-sample.sqlite",
                "format": "noop_sqlite",
                "records_read": 128400,
                "records_inserted": 126110,
                "records_duplicate": 2280,
                "records_rejected": 10,
                "first_ts": local_ts(FIRST_DAY) - 7200,
                "last_ts": local_ts(FIRST_DAY, 30),
                "started_at": NOW_TS - 900,
                "finished_at": NOW_TS - 871,
                "days_recomputed": [iso(d) for d in DATES[:3]],
            },
        ),
        (
            "data_info",
            "DataInfo",
            {
                "path": "~/.local/share/pulso/pulso.db",
                "size_bytes": 214958080,
                "hr_records": 2487600,
                "rr_records": 2364100,
                "raw_records": 2491000,
                "first_ts": local_ts(FIRST_DAY) - 3 * 3600,
                "last_ts": NOW_TS - 4 * 3600 - 240,
                "days_with_data": N_DAYS - 1,
                "schema_version": 1,
            },
        ),
        (
            "days",
            "DayList",
            {
                "timezone": TZ_NAME,
                "from": iso(DATES[0]),
                "to": iso(DATES[-1]),
                "days": [
                    {
                        "date": iso(d.date),
                        "has_data": d.has_data,
                        "complete": d.complete,
                        "wear_minutes": d.wear_min,
                        "hr_coverage_pct": d.hr_cov,
                        "readiness_score": d.metrics["readiness_score"]["value"],
                        "daily_strain": d.metrics["daily_strain"]["value"],
                        "sleep_duration_min": d.metrics["sleep_duration_24h"]["value"],
                        "quality": day_quality(d),
                    }
                    for d in DAYS
                ],
            },
        ),
        (f"day_{iso(show.date)}", "DaySummary", day_summary(show)),
        (f"day_{iso(today.date)}", "DaySummary", day_summary(today)),
        (f"day_{iso(miss.date)}", "DaySummary", day_summary(miss)),
        (
            f"day_{iso(DAYS[SHORT_DAY].date)}",
            "DaySummary",
            day_summary(DAYS[SHORT_DAY]),
        ),
        ("hr_day_60s", "HrSeries", hr_series(show, show.start, show.end, 60)),
        (
            "hr_workout_1hz",
            "HrSeries",
            hr_series(show, wk["start_ts"] - 600, wk["start_ts"] + 3000, 1),
        ),
        ("rr_night_window", "RrSeries", rr_series(show)),
        ("activity_day", "ActivitySeries", activity_series(show)),
        ("stress_day", "StressStrip", stress_strip(show)),
        ("stress_hidden", "StressStrip", stress_strip(DAYS[9])),
        (
            "sessions_day",
            "ActivitySessions",
            {
                "date": iso(show.date),
                "reasons": [],
                "items": [
                    {
                        "id": "auto-%s-%s" % (w["start_ts"], w["end_ts"]),
                        "origin": "automatic",
                        "confirmed": False,
                        "sport": None,
                        "context_conflict": False,
                        "suggested_sport": {
                            "label": "walking",
                            "probability": 0.72,
                            "model_version": "activity_type_lr_v1",
                            "evidence": "experimental",
                        }
                        if k == 0
                        else None,
                        "start_ts": w["start_ts"],
                        "end_ts": w["end_ts"],
                        "duration_min": w["duration_min"],
                        "strain": mv(
                            "session_strain",
                            min(21, 21 * math.log1p(w["trimp_integrated"] / 20) / math.log(16)),
                            "low",
                        ),
                        "load": mv("trimp_integrated", w["trimp_integrated"], "low"),
                        "strain_estimate": mv(
                            "session_strain_estimate",
                            r1(min(21.0, 0.78115 * (w["duration_min"] * 0.9) ** 0.40855)),
                            "low",
                        ),
                        "zones": {
                            "scheme": "hrr_40_60_70_80_90",
                            "hrrest": HRREST,
                            "hrmax": HRMAX,
                            "boundaries_bpm": [
                                HRREST + p * (HRMAX - HRREST) for p in (0.4, 0.6, 0.7, 0.8, 0.9, 1)
                            ],
                            "minutes": w["zone_minutes"],
                        },
                        "zone_quality": "low",
                        "zone_reasons": [],
                    }
                    for k, w in enumerate(show.workouts)
                ],
            },
        ),
        (
            "sleep_plan_2024-01-29",
            "SleepPlan",
            {
                "date": "2024-01-29",
                "timezone": TZ_NAME,
                "wake_date": "2024-01-30",
                "bedtime_ts": int(datetime(2024, 1, 29, 21, 40, tzinfo=TZ).timestamp()),
                "wake_ts": int(datetime(2024, 1, 30, 7, tzinfo=TZ).timestamp()),
                "habitual_wake_min": 420,
                "need_min": 540,
                "latency_min": 20,
                "wake_nights": 5,
                "latency_nights": 5,
                "consistency": 70,
                "quality": "low",
                "evidence": "convention",
                "reason": "Habitual wake minus adjusted sleep target and median measured onset latency.",
            },
        ),
        (f"sleep_{iso(show.date)}", "SleepNight", sleep_night(show)),
        ("sleep_stages_synthetic", "SleepNight", staged_sleep_night(show)),
        ("metrics_catalogue", "MetricCatalogue", catalogue()),
        (
            "metric_readiness_score",
            "MetricInfo",
            next(i for i in catalogue()["items"] if i["id"] == "readiness_score"),
        ),
        ("quality", "QualityReport", quality_report()),
        (
            "error_ack_required",
            "ApiError",
            {
                "error": {
                    "code": "ack_required",
                    "message": "POST /api/sync requires an explicit boolean field 'ack'.",
                    "details": None,
                }
            },
        ),
    ]
    for mid in TREND_IDS:
        out.append((f"trend_{mid}", "Trend", trend(mid)))
    out.append(("trend_readiness_score_7d", "Trend", trend("readiness_score", 7)))
    from pulso.api.journal import LIMITATION, WHY, association

    out.extend(
        [
            (
                "journal",
                "Journal",
                {
                    "date": show.date.isoformat(),
                    "from": (show.date - timedelta(days=89)).isoformat(),
                    "to": show.date.isoformat(),
                    "timezone": TZ_NAME,
                    "why": WHY,
                    "limitation": LIMITATION,
                    "items": [
                        {
                            "id": 1,
                            "name": "Evening walk",
                            "answer": None,
                            "amount": None,
                            "unit": None,
                            "association": association([], []),
                        }
                    ],
                },
            ),
            ("habit_create_request", "HabitCreate", {"name": "Evening walk"}),
            ("habit_answer_request", "HabitAnswer", {"answer": True, "amount": None, "unit": None}),
        ]
    )
    from pulso.store import alarms as alarm_store
    from pulso.store import connect

    alarm_conn = connect(":memory:")
    alarm_conn.execute("UPDATE profile SET timezone=? WHERE id=1", (TZ_NAME,))
    alarm_now = NOW_LOCAL.timestamp()
    alarm_store.add(
        alarm_conn, "06:45", days=("mon", "tue", "wed", "thu", "fri"), label="Work", now=alarm_now
    )
    alarm_store.add(alarm_conn, "09:30", days=("sat", "sun"), duration_s=30, now=alarm_now)
    alarm_store.add(
        alarm_conn, "05:30", once_date="2024-02-02", label="Flight", enabled=False, now=alarm_now
    )
    first = alarm_store.next_due(alarm_conn, alarm_now)
    assert first is not None
    alarm_store.record_armed(alarm_conn, first, alarm_now)
    out.extend(
        [
            ("alarms", "AlarmList", alarm_store.view(alarm_conn, alarm_now)),
            (
                "alarm_write_request",
                "AlarmWrite",
                {
                    "time": "06:45",
                    "days": ["mon", "tue", "wed", "thu", "fri"],
                    "once_date": None,
                    "label": "Work",
                    "duration_s": 30,
                    "enabled": True,
                    "snooze_minutes": 9,
                    "snooze_repeats": 0,
                },
            ),
            (
                "alarm_action",
                "AlarmAction",
                {"ok": True, "outcome": "ok", "message": "Confirmed by the strap."},
            ),
        ]
    )
    alarm_conn.close()
    from pulso.api.cycle import view as cycle_view
    from pulso.api.queries import Context
    from pulso.pipeline import Capabilities
    from pulso.store import connect
    from pulso.store.cycle import save as save_cycle

    conn = connect(":memory:")
    conn.execute("UPDATE profile SET timezone=? WHERE id=1", (TZ_NAME,))
    save_cycle(conn, "2024-01-29", 3)
    context = Context(conn, Capabilities(), now=int(NOW_LOCAL.timestamp()))
    out.extend(
        [
            ("cycle_log", "CycleLog", cycle_view(context, date(2024, 1, 29))),
            ("cycle_update_request", "CycleUpdate", {"cycle_day": 3}),
        ]
    )
    conn.close()
    return out + health_fixtures() + history_fixtures()


def health_fixtures() -> list[tuple[str, str, Any]]:
    """Obviously invented events and records."""
    identity = "00000000-0000-4000-8000-00000000000"
    noon = int(datetime(2024, 1, 30, 12, tzinfo=TZ).timestamp())
    event = {
        "kind": "company",
        "habit_id": None,
        "start_ts": noon,
        "end_ts": noon + 3600,
        "note": "Synthetic example",
    }
    blank: dict[str, Any] = dict.fromkeys(RECORD_FIELDS)
    vaccine = {
        **blank,
        "kind": "vaccine",
        "name": "Example vaccine",
        "source": "Synthetic card",
        "information_date": "2024-01-15",
        "verification": "documented",
        "vaccine_status": "pending",
        "next_dose_date": "2024-03-01",
    }
    visit = {
        **blank,
        "kind": "visit",
        "name": "Example check-up",
        "source": "Synthetic note",
        "information_date": "2024-01-20",
        "verification": "self_reported",
        "visit_ts": int(datetime(2024, 2, 12, 9, tzinfo=TZ).timestamp()),
    }
    records = [
        {"id": identity + "2", **vaccine, "revision": 1},
        {"id": identity + "3", **visit, "revision": 1},
    ]
    stored = {"id": identity + "1", **event, "revision": 1}
    return [
        (
            "day_events",
            "DayEvents",
            {"date": "2024-01-30", "timezone": TZ_NAME, "items": [stored]},
        ),
        ("day_event_create_request", "DayEventCreate", stored),
        ("day_event_update_request", "DayEventUpdate", stored),
        ("health_records", "HealthRecordList", {"items": records, "total": len(records)}),
        ("health_record_create_request", "HealthRecordCreate", records[0]),
        ("health_record_update_request", "HealthRecordUpdate", records[0]),
        ("health_agenda", "HealthAgenda", {"pending_vaccines": 1, "next_visits": [records[1]]}),
    ]


ENDPOINT_PATHS = [
    "GET /api/alarms",
    "POST /api/alarms",
    "PUT /api/alarms/{id}",
    "DELETE /api/alarms/{id}",
    "POST /api/alarms/test",
    "POST /api/alarms/sync",
    "GET /api/cycle/{date}",
    "PUT /api/cycle/{date}",
    "DELETE /api/cycle/{date}",
    "GET /api/journal/{date}",
    "GET /api/journal/{date}/events",
    "POST /api/day-events",
    "PUT /api/day-events/{id}",
    "DELETE /api/day-events/{id}",
    "GET /api/health-records",
    "POST /api/health-records",
    "PUT /api/health-records/{id}",
    "DELETE /api/health-records/{id}",
    "GET /api/health-records/agenda",
    "POST /api/journal/{date}/habits",
    "PUT /api/journal/{date}/habits/{habit}",
    "GET /api/health",
    "GET /api/profile",
    "PUT /api/profile",
    "GET /api/devices",
    "GET /api/sync/status",
    "POST /api/sync",
    "POST /api/import",
    "GET /api/data",
    "DELETE /api/data",
    "GET /api/days",
    "GET /api/days/{date}",
    "GET /api/days/{date}/hr",
    "GET /api/days/{date}/rr",
    "GET /api/days/{date}/activity",
    "GET /api/days/{date}/stress",
    "GET /api/days/{date}/sleep",
    "GET /api/trends/{metric_id}",
    "GET /api/metrics",
    "GET /api/metrics/{metric_id}",
    "GET /api/quality",
    "GET /api/history",
    "GET /api/history/patterns",
    "GET /api/history/metrics/{metric_id}",
    "GET /api/history/export.csv",
    "GET /api/history/export.json",
    "GET /api/reports/{kind}",
]

BEGIN, END = (
    "<!-- schemas:begin (generated; edit tests/fixtures/gen_api_fixtures.py) -->",
    "<!-- schemas:end -->",
)


def main() -> int:
    specs = fixtures()
    failures = 0
    for name, schema, data in specs:
        errs = validate(data, ref(schema))
        if not errs and schema == "SleepNight":
            errs = validate_sleep_night(data)
        if errs:
            failures += 1
            print(f"FAIL {name} ({schema}):", *errs[:6], sep="\n  ", file=sys.stderr)
    # negative checks: the validator must reject broken data
    bad = json.loads(json.dumps(specs[1][2]))
    bad["extra"] = 1
    del bad["theme"]
    assert len(validate(bad, ref("Profile"))) == 2, (
        "validator failed to flag extra and missing fields"
    )
    assert validate({"ack": "yes"}, ref("SyncRequest")), "validator accepted a non-boolean ack"
    stage_example = staged_sleep_night(DAYS[SHOW])
    for mutate in (
        lambda v: v["epochs"]["probability"].pop(),
        lambda v: v["epochs"].update(step_s=60),
        lambda v: v["epochs"]["states"].__setitem__(0, "sleep"),
        lambda v: v["epochs"]["probabilities"].__setitem__(0, dict.fromkeys(STAGES, 0.7)),
        lambda v: v["epochs"]["probability"].__setitem__(0, 0.1),
        lambda v: v.update(validation=None),
        lambda v: v["validation"].update(agreement="meets_targets"),
    ):
        broken = json.loads(json.dumps(stage_example))
        mutate(broken)
        assert validate_sleep_night(broken), "validator accepted inconsistent staging data"
    assert validate(False, TRUE), "validator accepted experimental=false"
    assert validate(1.01, PROB), "validator accepted probability >1"
    assert validate(-0.01, PROB), "validator accepted negative probability"
    assert validate("sleep", ref("SleepStage")), "binary sleep is not a sleep stage"
    if failures:
        return 1
    doc = DOC.read_text(encoding="utf-8")
    assert BEGIN in doc and END in doc, "docs/api.md is missing the schema markers"
    for ep in ENDPOINT_PATHS:
        assert ep in doc, f"docs/api.md does not document {ep}"
    FIX_DIR.mkdir(parents=True, exist_ok=True)
    for old in FIX_DIR.glob("*.json"):
        old.unlink()
    for name, _schema, data in specs:
        (FIX_DIR / f"{name}.json").write_text(
            json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    (FIX_DIR / "index.json").write_text(
        json.dumps({name: schema for name, schema, _ in specs}, indent=1) + "\n",
        encoding="utf-8",
    )
    (API_DIR / "types.ts").write_text(emit_ts(), encoding="utf-8")
    (API_DIR / "schemas.json").write_text(
        json.dumps(SCHEMAS, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    head, rest = doc.split(BEGIN)
    _, tail = rest.split(END)
    DOC.write_text(head + BEGIN + "\n\n" + emit_md() + "\n" + END + tail, encoding="utf-8")
    print(
        f"OK: {len(specs)} fixtures validated against {len(SCHEMAS)} schemas; wrote types.ts, schemas.json, docs/api.md schema block"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
