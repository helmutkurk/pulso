"""Render aggregate-only sleep-window results; no participant files are read."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.dreamt.prepare import OUTPUT

HEADING = "## Sleep window vs PSG (DREAMT)"
NAMES = {
    "tst_min": "TST (min)",
    "sol_proxy_min": "SOL proxy (min)",
    "waso_min": "WASO (min)",
    "efficiency_proxy_pct": "Efficiency proxy (percentage points)",
    "start_min": "Window start vs PSG sleep onset (min)",
    "end_min": "Window end vs PSG final awakening (min)",
}


def estimate(row: dict[str, Any], key: str, precision: int = 2) -> str:
    value = row[key]
    if value is None:
        return "unavailable"
    bounds = row["ci95"][key]
    text = f"{value:.{precision}f}"
    if bounds:
        text += f" [{bounds['low']:.{precision}f}, {bounds['high']:.{precision}f}]"
    return text


def render(data: dict[str, Any]) -> str:
    all_rows = data["all"]
    binary = all_rows["binary"]
    lines = [
        HEADING,
        "",
        "Completed 2026-12-20. **Indirect validation** on DREAMT v2.2.0 "
        "(Wang et al., [DOI 10.13026/3f7y-2d80](https://doi.org/10.13026/3f7y-2d80)), "
        "a clinical, apnea-heavy Empatica E4 population. This does not establish WHOOP accuracy.",
        "",
        "### Protocol, inputs and estimands",
        "",
        "`tools/dreamt/validate_window.py` registered `window-preregistered.json` beside the "
        "external cache before computing results. Every admitted subject is held out: no fitting, "
        "parameter search or test-set tuning. The evaluator checks code, manifest and NPZ hashes. "
        "The original registration and evaluation are retained as `*.initial.json`: after the "
        "first run, an amendment only clarified Python types and Optional narrowing. The rerun "
        "is numerically identical; no statistical rule, input or threshold changed.",
        "",
        f"Final registration SHA256: `{data['preregistration_sha256']}`.",
        "",
        "Inputs use DPREP's complete recording including preparation, one-second acceleration "
        "in g and supplied E4 HR cleaned by the same `clean_hr` as `pipeline.py`. No IBI "
        "reconstruction or alternate activity-count model is used. Wear is an availability "
        "proxy (finite cleaned HR and all three axes), not measured wear state. All recordings "
        "use the partial-day branch. Relative recording zero anchors the minute grid because "
        "absolute clock/noon alignment is unavailable. The final incomplete minute is padded "
        "unknown; no missing seconds are interpolated. No synthetic daytime observations or "
        "filter padding are fabricated.",
        "",
        "Unchanged production functions: `find_sleep_window`, `epoch_orientation_changes`, "
        "`sleep_wake_minutes(..., allow_partial=True)` with main window plus naps, and "
        "`account_sleep`. Their coverage gates, lower-bound TST/WASO and minute/boundary "
        "quantization are retained. Date selection in the pipeline cannot be tested without "
        "absolute time. This evaluates the recording-length partial-day path, not a 24 h detector.",
        "",
        "PSG W is wake; N1/N2/N3/R are sleep; unscored epochs stay unknown. Reference TST is "
        "all sleep in the complete scored PSG interval. WASO counts wake between first and last "
        "sleep, excluding terminal wake. Window start/end are compared with first PSG sleep "
        "start and last PSG sleep end, **not lights-out/out-of-bed**. These are different "
        "constructs: a rest opportunity window may legitimately precede sleep onset. Automatic "
        "accounting uses the whole detected main window, which may include preparation outside "
        "PSG; TST differences therefore include boundary-selection and classification errors. "
        "They are not a matched-PSG-mask comparison.",
        "",
        "True SOL and time-in-bed efficiency are unavailable: no verified diary/lights-out or "
        "rise times. Conditional **proxies** pass PSG recording start/end to `account_sleep` "
        "as bed/rise inputs; reference SOL is first PSG sleep minus recording start, and "
        "efficiency is PSG TST/recording duration. These proxies do not validate intention to "
        "sleep or the app's diary workflow. Missing prerequisites remain null, never zero.",
        "",
        "For epoch agreement, each 30 s PSG epoch takes the production minute label at its "
        "midpoint. PSG labels are never rounded or majority-voted. This mapping retains the "
        "minute rule's lower resolution and unknowns; adjacent PSG epochs are not independent. "
        "All admitted recordings enter binary scoring, including the no-main-window recording "
        "(nap/outside-window labels follow production behavior). Sensitivity = detected sleep / "
        "known PSG sleep; specificity = detected wake / known PSG wake, conditional on known "
        "predictions. Coverage includes the abstention denominator.",
        "",
        "Differences are Pulso minus PSG. Mean bias, MAE and descriptive limits of agreement "
        "(LoA = bias ±1.96 * sample SD, ddof=1) follow "
        "[Altman & Bland (1983), DOI 10.2307/2987937](https://doi.org/10.2307/2987937) and "
        "[Bland & Altman (1986), DOI 10.1016/S0140-6736(86)90837-8]"
        "(https://doi.org/10.1016/S0140-6736(86)90837-8). Brackets below are 95% percentile "
        "confidence intervals from 2,000 resamples of **subjects**, fixed seed 20261220, "
        "separately within each stratum. No epoch bootstrap. LoA assume approximately "
        "homogeneous, normal differences; skew, censoring and domain shift weaken that "
        "interpretation. They are not individual clinical guarantees or acceptance thresholds. "
        "Empty/singleton groups have no sampling CI; singleton LoA are unavailable.",
        "",
        "### Coverage and unavailable results",
        "",
        f"Released {data['released_subjects']} subjects; DPREP excluded "
        f"{data['preparation_excluded']}; admitted {all_rows['subjects']}. "
        f"Main windows: {all_rows['windows']}/{all_rows['subjects']}; one `no_main_candidate`. "
        "All 97 returned partial-mode flags, including the failed main candidate. Four "
        "admitted recordings have incomplete PSG reference, so whole-night paired metrics "
        "are unavailable; 92 have both a main window and complete reference. TST and WASO "
        "are available in production accounting for 96, paired against complete PSG for 92. "
        "Conditional SOL/efficiency each have 38 paired results. Predicted onset precedes "
        "the proxy bed time in 56 recordings (`bed_after_sleep_onset` / "
        "`diary_does_not_enclose_sleep`); one has no main candidate, and two further "
        "recordings lack complete reference. Overlapping exclusions are not additive.",
        "",
        f"Recognized PSG epochs: {sum(sum(r) for r in binary['confusion']):,}; "
        f"known predictions: {sum(sum(r[:2]) for r in binary['confusion']):,}; "
        f"unknown: {sum(r[2] for r in binary['confusion']):,}. "
        "Only recognized epochs enter binary scoring; duration agreement additionally "
        "requires a complete reference and the unchanged accounting gates.",
        "",
        "### Duration and boundary agreement",
        "",
        "Each cell is estimate [95% CI]. Start <0 means earlier; end >0 means later. "
        "Efficiency differences are percentage points; all other differences are minutes.",
        "",
    ]
    for group, result in [("All admitted", all_rows), *data["by_ahi"].items()]:
        if not result["subjects"]:
            continue
        lines += [
            f"#### AHI {group}" if group != "All admitted" else "#### All admitted",
            "",
            "| Metric | Paired n | Bias | MAE | Lower LoA | Upper LoA |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for name, row in result["metrics"].items():
            cells = " | ".join(estimate(row, k) for k in ("bias", "mae", "loa_low", "loa_high"))
            lines.append(f"| {NAMES[name]} | {row['n']} | {cells} |")
        lines.append("")
    lines += [
        "AHI missing: no admitted subjects; all estimates unavailable.",
        "",
        "### Epoch sleep/wake agreement",
        "",
        "Rates are epoch-pooled with subject bootstrap CIs. Group boundaries are "
        "<5, [5,15), [15,30), ≥30 events/hour.",
        "",
        "| AHI | Subjects/windows | Sleep sensitivity | Sleep specificity | Coverage |",
        "| --- | --- | --- | --- | --- |",
    ]
    for group, result in [("All", all_rows), *data["by_ahi"].items()]:
        rates = result["binary"]
        values = " | ".join(
            estimate(rates, k, 4) for k in ("sleep_sensitivity", "sleep_specificity", "coverage")
        )
        lines.append(f"| {group} | {result['subjects']} / {result['windows']} | {values} |")
    lines += [
        "",
        "Pooled counts (PSG rows wake/sleep; prediction columns wake/sleep/unknown):",
        "",
        "```text",
        *[" ".join(str(v) for v in row) for row in binary["confusion"]],
        "```",
        "",
        "Class-specific known-prediction coverage: PSG sleep "
        f"{estimate(binary, 'sleep_class_coverage', 4)}, PSG wake "
        f"{estimate(binary, 'wake_class_coverage', 4)}.",
        "",
        "### Interpretation and limits",
        "",
        "Small average TST bias masks wide individual errors; it is not evidence of accurate "
        "sleep accounting. WASO is overestimated and window starts precede PSG sleep onset "
        "substantially. The median-based partial-window feature can merge quiet preparation "
        "and wake into a long rest opportunity, while the stricter five-minute consecutive "
        "inactivity rule calls interrupted sleep wake. These mechanisms can coexist: false "
        "sleep outside PSG can offset missed sleep within PSG. This is an explanation "
        "consistent with the frozen rules and proxy failures, not a causal decomposition. "
        "No correction was fitted or shipped; see the dated proposal in `decisions.md`.",
        "",
        "Selection by reference completeness, diary proxies and production gates changes "
        "the paired populations. SOL/efficiency results apply only to the selected 38 nights; "
        "neither is true diary-based validation. Preparation is not scored wake, and sleep "
        "outside PSG is unverifiable. No event beyond recording bounds can be assessed. "
        "Relative clock alignment, availability wear proxy, E4 vendor HR/filtering, 1 Hz "
        "resampling, clinical apnea burden and absence of WHOOP+PSG pairs limit transfer. "
        "No diagnosis, device promotion or threshold update follows. Runtime/UI are unchanged.",
        "",
        "Restricted per-subject results and registrations stay in `dreamt-derived/`; "
        "`window-aggregate.json` contains aggregates only. Reproduce with "
        "`tools/dreamt/README.md`; synthetic tests are in `tests/test_dreamt_window.py`.",
    ]
    return "\n".join(lines) + "\n"


def replace_section(report: Path, heading: str, section: str) -> None:
    """Replace one generated ``## `` section in place, preserving every later section."""
    text = report.read_text()
    if heading in text:
        before, _, after = text.partition(heading)
        next_section = after.find("\n## ")
        report.write_text(before + section + (after[next_section:] if next_section >= 0 else ""))
    else:
        report.write_text(text.rstrip() + "\n\n" + section)


def main() -> None:
    report = Path(__file__).resolve().parents[2] / "docs/sleep-staging-validation.md"
    replace_section(
        report, HEADING, render(json.loads((OUTPUT / "window-aggregate.json").read_text()))
    )


if __name__ == "__main__":
    main()
