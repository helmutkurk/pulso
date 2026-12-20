"""Render only aggregate DREAMT degradation results into public documentation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.dreamt.degrade import DRAWS, LEVELS, TOLERANCES
from tools.dreamt.prepare import OUTPUT, external_directory
from tools.dreamt.report_window import replace_section

REPO = Path(__file__).resolve().parents[2]
HEADING = "## DREAMT missing-block degradation (IDEA-16)"


def number(value: float | None) -> str:
    return "unavailable" if value is None else f"{value:.2f}"


def interval(point: dict[str, Any], key: str) -> str:
    value = number(point[key])
    bounds = point["ci95"][key]
    return value if bounds is None else f"{value} [{number(bounds[0])}, {number(bounds[1])}]"


def render(data: dict[str, Any]) -> str:
    original = data["curves"]["all"]
    at90 = {name: points[1] for name, points in original.items()}
    only_identity = all(p["confirmed_proposal"] == 100 for p in data["proposals"].values())
    identity_result = (
        "Every metric selected and confirmed only the 100% identity control. "
        "No tested additional dropout level satisfied the predeclared criterion."
        if only_identity
        else "See the metric-specific threshold decisions below."
    )
    lines = [
        HEADING,
        "",
        "Completed 2026-12-20. **Indirect validation**, DREAMT v2.2.0, Wang et al., "
        "[DOI 10.13026/3f7y-2d80](https://doi.org/10.13026/3f7y-2d80). "
        "The clinical, apnea-heavy Empatica E4 cohort is not a WHOOP validation cohort.",
        "",
        "### Frozen experiment and missing-reference limits",
        "",
        "`tools/dreamt/degrade.py` preregistered code/input hashes, seed 20261220, "
        "subject split, error budgets and selection rules before computing results. "
        "The split randomly assigns half of all DPREP-admitted subjects to discovery "
        "and half to confirmation before signal-quality exclusions. No fitting or "
        "test-set tuning. Subjects in confirmation are held out from threshold selection; "
        "the all-subject/AHI curves are descriptive. Earlier units already inspected this "
        "cohort, so confirmation is internal, not a new untouched external dataset.",
        "",
        "A transparent post-start amendment corrected the dropout application to preserve "
        "native single-channel observations outside joint support; the initial run was "
        "stopped before reading degradation outcomes and all results were recomputed. "
        "The split, seed, tolerances and decision rule were unchanged. A bounds dictionary "
        "also received a type annotation. Initial registration/progress remain external.",
        "",
        f"Released: {data['released']}; admitted with ≥90% joint finite raw HR/XYZ "
        f"whole-recording support: {data['eligible']}; excluded: {data['excluded']}. "
        "Eligibility does not depend on PSG sleep labels or observed degradation errors. "
        "Each metric additionally requires a finite original shipped output. "
        "All unavailable baseline outputs are excluded from that metric's paired "
        "denominator, not assigned zero error.",
        "",
        "**RMSSD and respiratory rate: unavailable (0 eligible beat-event recordings).** "
        "DPREP verified that E4 IBI values are held resampled runs, not beat events. "
        "Neither true beat coverage nor adjacent interval differences can be recovered; "
        "integrating intervals or treating changes as beats would manufacture evidence. "
        "The shipped RMSSD/RSA respiration functions therefore cannot be evaluated. "
        "E4 IBI is itself an imperfect PPG reference even in an event-form export. "
        "No respiratory waveform is retained in this derived cache. No thresholds for "
        "these metrics can be learned here; preserve existing gates.",
        "",
        f"For each subject, {DRAWS} Monte Carlo draws at each retained-support level "
        "100, 90, 80, 70, 60, 50, 40 and 30%. A random circular phase partitions "
        "the recording into 300-second blocks, sampled without replacement; "
        "the last block is truncated to retain the exact rounded number of originally "
        "joint-supported seconds. Paired HR and accelerometer removal models common "
        "capture loss. Native gaps remain unknown. Coverage is relative to original "
        "joint support, not a promise of absolute wall-time completeness: absolute "
        "support is baseline support times retained fraction. 100% means the original "
        "imperfect recording. It is repeated 50 times as a zero-error control.",
        "",
        "Shipped `clean_hr`, `find_sleep_window`, `epoch_orientation_changes`, "
        "`sleep_wake_minutes(allow_partial=True)`, `account_sleep`, "
        "`orientation_vectors` and `resting_hr_sleep` recompute the full pipeline "
        "after every mask. Recording time is preserved, including preparation; "
        "final partial minutes pad unknown. Finite cleaned HR/XYZ is an availability "
        "wear proxy, not verified wear. PSG recording bounds supply conditional "
        "bed/rise proxies only; SOL and efficiency are not true diary-based estimates.",
        "",
        "Errors are absolute changes from each subject's original Pulso output, "
        "not errors against PSG or physiological truth. Conditional median and p90 "
        "use only available outputs, with equal draws per subject before abstention. "
        "Unconditional p90 ranks unavailable outputs as infinite error; unavailable "
        "in that column means no finite bound, not missing analysis. 95% percentile "
        "CIs use 2,000 whole-subject bootstrap resamples, preserving all 50 draws. "
        "Null CI endpoints mean unbounded error or no finite observations; groups "
        "with fewer than two baseline subjects have no CI. Monte Carlo draws are "
        "not independent participants.",
        "",
        "### Main result",
        "",
        f"{data['eligible'] * DRAWS * len(LEVELS):,} subject-by-draw conditions were evaluated "
        "(including repeated identity controls). " + identity_result,
        "",
        "The 100% identity control necessarily has zero paired error; it does not "
        "establish a useful new sufficiency threshold or require 100% wall-time coverage.",
        "",
        f"At 90% retained support, RHR had {original['resting_hr_bpm'][0]['subjects']} "
        f"original-output eligible subjects and availability "
        f"{100 * at90['resting_hr_bpm']['availability']:.2f}%; conditional p90 change "
        f"was {number(at90['resting_hr_bpm']['p90'])} bpm. "
        f"TST availability was {100 * at90['tst_min']['availability']:.2f}%, "
        f"with conditional median/p90 changes {number(at90['tst_min']['median'])}/"
        f"{number(at90['tst_min']['p90'])} min. WASO median/p90 changes were "
        f"{number(at90['waso_min']['median'])}/{number(at90['waso_min']['p90'])} min. "
        "Small RHR errors among survivors do not justify relaxing its existing gate. "
        "Full curves, denominators and CIs follow.",
        "",
        "### Error budgets and threshold proposals",
        "",
        "These tolerances are **Pulso's own conventions**, chosen before evaluation, "
        "not clinical standards. A threshold needs ≥10 baseline-eligible discovery "
        "subjects, ≥90% output availability and unconditional p90 within tolerance "
        "at the chosen level and every higher level. Confirmation must satisfy "
        "the same rule at that frozen level. CIs describe uncertainty; selection "
        "uses the registered point estimate, not its upper confidence limit.",
        "",
        "| Metric | Tolerance | Discovery minimum % | "
        "Confirmation minimum % | Confirmed proposal % |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for name, proposal in data["proposals"].items():
        lines.append(
            f"| {name} | {proposal['tolerance']:g} | "
            f"{proposal['discovery_minimum']} | {proposal['confirmation_minimum']} | "
            f"{proposal['confirmed_proposal']} |"
        )
    lines += [
        "",
        "`None` means no supported proposal, including insufficient subject count. "
        "A 100% proposal supports no added dropout tolerance. No shipped constant is "
        "changed: whole-recording retained joint support is not the existing "
        "five-minute RHR HR-coverage gate, interval HR/motion gate, or accounting "
        "known-label gate. These inputs and denominators are not interchangeable. "
        "Retain 90% HR/≤10-s gaps/≥6 quiet windows for sleep RHR; retain "
        "80% interval coverage with ≥6-h partial wear, 90% candidate coverage "
        "and accounting ≥90% known labels/≤5-min unknown gaps. "
        "Owner proposal: collect an independent WHOOP cohort with genuine beat "
        "events and verified wear, preregister dropout lengths and metric-specific "
        "denominators, then test any new gate before adoption.",
        "",
        "### Curves and subject uncertainty",
        "",
        "Availability is a fraction of baseline-eligible subject times draw pairs. "
        "Error units: bpm for resting HR, minutes for durations/boundaries, "
        "percentage points for efficiency. Brackets are 95% subject CIs. "
        "The all-subject tables are descriptive; discovery and held-out "
        "confirmation are provided separately.",
        "",
    ]
    for group, metrics in data["curves"].items():
        lines += [f"#### {group}", ""]
        for name in TOLERANCES:
            points = metrics[name]
            if points[0]["subjects"] < 2:
                lines += [f"**{name}** — fewer than two eligible subjects; values suppressed.", ""]
                continue
            lines += [
                f"**{name}** — {points[0]['subjects']} baseline-eligible subjects.",
                "",
                "| Retained % | Availability [CI] | Median absolute error [CI] | "
                "p90 absolute error [CI] | p90 including abstention [CI] |",
                "| ---: | ---: | ---: | ---: | ---: |",
            ]
            for point in points:
                lines.append(
                    f"| {point['coverage']} | "
                    + " | ".join(
                        interval(point, key)
                        for key in ("availability", "median", "p90", "p90_including_abstention")
                    )
                    + " |"
                )
            lines.append("")
    lines += [
        "### Interpretation and provenance",
        "",
        "**Mechanism (post-hoc review diagnostic, 2026-12-20, not preregistered).** "
        "The curves measure sensitivity to gap *length*, not to retained fraction. "
        "One joint HR/accelerometer gap at the midpoint of each baseline main window "
        "(96 recordings) left the window unchanged at 5 to 20 s; at 25 s it moved 45 and "
        "removed 2 windows; at 30, 60, 120 and 300 s it moved 94 and removed 2, with median "
        "absolute TST change 173 to 178 min. Cause: the gap makes the centered five-minute "
        "motion feature unknown, which ends the quiet run; `find_sleep_window` merges "
        "runs only when ≥90% of the in-between epochs are known, so a gap consisting "
        "only of unknown epochs never merges. The window then shrinks to the longest "
        "remaining ≥3 h segment, or disappears. Every degraded level contains many "
        "300-s blocks and therefore fails. This is shipped behavior that predates the "
        "study and applies to WHOOP motion gaps too; changing it needs its own "
        "registered study (see decisions.md).",
        "",
        "Five-minute common random losses are one mechanism only. Motion-correlated "
        "PPG dropout, systematic nonwear, longer outages, clock errors, raw optical "
        "quality, and daytime missingness may behave differently. Full-recording "
        "functions can abstain as soon as wear-hour/gap gates fail; low conditional "
        "error in the remaining outputs does not establish sufficiency. "
        "Sleep windows can move under dropout, changing their physiological sample. "
        "Native sensor error, quiet-wake bias and E4-to-WHOOP transfer are outside "
        "the paired error estimate. See also the PSG agreement report in "
        "[sleep-staging-validation.md](sleep-staging-validation.md).",
        "",
        f"Registration SHA256: `{data['preregistration_sha256']}`. "
        "Reproduce with `python -m tools.dreamt.degrade preregister`, then "
        "`python -m tools.dreamt.degrade evaluate`, then "
        "`python -m tools.dreamt.report_degradation` (under `uv run`, BLAS threads=1). "
        "Registration is exclusive-create and evaluation rejects hash mismatches. "
        "Per-subject errors and registration stay in external "
        "`dreamt-derived/degradation-*.json`; the report reads only "
        "`degradation-aggregate.json`. No participant values or fitted model "
        "parameters are copied to the repository.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=OUTPUT)
    args = parser.parse_args()
    data = json.loads((external_directory(args.cache) / "degradation-aggregate.json").read_text())
    report = REPO / "docs/data-completeness.md"
    replace_section(report, HEADING, render(data))


if __name__ == "__main__":
    main()
