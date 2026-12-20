"""Render aggregate-only DREAMT stage results; never publish participant records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.dreamt.prepare import OUTPUT, write_json
from tools.dreamt.stage_f1 import complete_f1

HEADING = "## External validation: DREAMT"


def estimate(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if value is None:
        return "unavailable"
    interval = row.get("ci95", {}).get(key)
    text = f"{value:.4f}"
    if interval:
        text += f" [{interval['low']:.4f}, {interval['high']:.4f}]"
    return text


def render(data: dict[str, Any]) -> str:
    t = data["totals"]
    lines = [
        HEADING,
        "",
        "Frozen-model evaluation completed 2026-12-20; "
        "**indirect validation**, not WHOOP validation.",
        "",
        "Source: Wang, Yang, Shetty & Dunn (2026), DREAMT v2.2.0, "
        "[DOI 10.13026/3f7y-2d80](https://doi.org/10.13026/3f7y-2d80). "
        "Original study: [Wang et al. (2024), PMLR 248:380-396]"
        "(https://proceedings.mlr.press/v248/wang24a.html). "
        "PhysioNet platform: [Pollard et al. (2026), DOI 10.1038/s44360-026-00096-z]"
        "(https://doi.org/10.1038/s44360-026-00096-z).",
        "",
        "### Registered method and inputs",
        "",
        "The current bundled `sleep_stage_lr_hmm_v1` was evaluated unchanged: no refit, "
        "threshold search, feature change or test-set model selection. All DREAMT subjects "
        "were external to its Apple Watch training data. The protocol was written before "
        "inference to `dreamt-derived/stages-preregistered.json`, outside the repository. "
        "Evaluation checks code, specification, model, manifest and cache hashes. "
        "Per-subject confusion matrices, metrics, exclusions and coverage remain in "
        "`stages-evaluation-with-f1.json` beside the restricted data; only aggregates appear here.",
        "",
        f"Model artifact SHA256: `{data['model_sha256']}`. "
        f"Registration file SHA256: `{data['preregistration_sha256']}`.",
        "",
        "DPREP's one-second E4 acceleration vectors (axes divided by 64 to g) feed the "
        "unchanged five-second median/norm/orientation-change adapter and 32 features in "
        "science.md §6.6. The model does **not** consume activity counts. The supplied "
        "1 Hz E4 HR, already derived from BVP by the device, feeds the unchanged bounded "
        "HR adapter. No new BVP peak detector is introduced. Held/resampled IBI cannot "
        "recover beat events or RMSSD; neither is a model input. Unsupported values stay "
        "missing. E4 resampling/filtering is not established as equivalent to Apple or WHOOP.",
        "",
        "Bounds are DPREP's full PSG interval, including initial/terminal wake, aligned "
        "to its first non-preparation annotation, keeping complete 30-second epochs. "
        "Shared filters are recomputed inside those bounds. PSG maps W→wake, N1/N2→light, "
        "N3→deep, R→REM; unknown labels are excluded from scoring only. Inference never "
        "uses stage labels, onset or AHI. Recording availability is a wear proxy.",
        "",
        "DPREP excludes <4 h recognized PSG, off-grid transitions and structural failures. "
        "Primary results additionally require **all frozen runtime night gates**, including "
        "original-HR coverage; scoring uses eligible, recognized epochs and Viterbi labels. "
        "Displayed results further apply the unchanged posterior ≥0.50 gate. This is "
        "conditional classifier agreement, not validation of the automatic sleep window. "
        "A diagnostic below includes night-gate failures and is not deployed performance.",
        "",
        "Intervals are percentile 95% subject-bootstrap confidence intervals (2,000 draws, "
        "seed 20261220), never independent-epoch resampling. Pooled metrics sum confusion "
        "cells; subject means weight each defined subject metric equally. Undefined values "
        "remain unavailable. Sleep sensitivity equals wake specificity; sleep specificity "
        "equals wake sensitivity. Confusion among sleep stages is not a binary error. "
        "AHI groups use <5, [5,15), [15,30), ≥30 events/hour; no tuning within groups.",
        "",
        "### Coverage and exclusions",
        "",
        f"Released: {t['released_subjects']} subjects, {t['released_epochs']:,} full epochs. "
        f"DPREP excluded {t['preparation_excluded_subjects']} subjects; "
        f"{t['candidate_epochs']:,} epochs remained. Frozen night gates excluded another "
        f"{t['night_gate_excluded_subjects']} subjects; {t['admitted_subjects']} passed "
        f"({t['admitted_epochs']:,} epochs). Primary scored: {t['primary_scored_epochs']:,}; "
        f"displayed and scored: {t['displayed_scored_epochs']:,}.",
        "",
        "Exclusion reason counts overlap: "
        + json.dumps({"preparation": t["preparation_reasons"], "night": t["night_gate_reasons"]}),
        "",
    ]
    if t["primary_scored_epochs"]:
        lines += [
            f"Primary scored / released epochs = "
            f"{t['primary_scored_epochs'] / t['released_epochs']:.2%}; "
            f"displayed / primary scored = "
            f"{t['displayed_scored_epochs'] / t['primary_scored_epochs']:.2%}. "
            "Agreement on displayed epochs must be read with this abstention denominator.",
            "",
        ]
    for label, result in (("Primary", data["primary"]), ("Displayed subset", data["displayed"])):
        lines += [f"### {label} agreement", ""]
        if not result["n_subjects"]:
            lines += ["Unavailable: no subjects passed the frozen gates.", ""]
            continue
        lines += [
            "| Metric | Epoch pooled [95% CI] | Subject mean [95% CI] |",
            "| --- | --- | --- |",
        ]
        for key in ("kappa_4class", "accuracy", "macro_f1"):
            lines.append(
                f"| {key} | {estimate(result['pooled'], key)} | "
                f"{estimate(result['subject_mean'], key)} |"
            )
        for stage in ("wake", "light", "deep", "rem"):
            lines.append(
                f"| {stage} F1 | {estimate(result['pooled']['stages'][stage], 'f1')} | "
                f"{estimate(result['subject_mean']['stages'][stage], 'f1')} |"
            )
        for label2, key in (
            ("Wake sensitivity / sleep specificity", "sensitivity"),
            ("Wake specificity / sleep sensitivity", "specificity"),
        ):
            lines.append(
                f"| {label2} | {estimate(result['pooled']['stages']['wake'], key)} | "
                f"{estimate(result['subject_mean']['stages']['wake'], key)} |"
            )
        lines += [
            "",
            "Confusion matrix: reference rows and predicted columns in wake/light/deep/REM order.",
            "",
            "```text",
        ]
        lines.extend(" ".join(str(v) for v in row) for row in result["counts"])
        lines += ["```", ""]
    if data["displayed_confusion_with_unknown"] is not None:
        lines += [
            "Displayed confusion including abstentions (fifth column = unknown):",
            "",
            "```text",
        ]
        lines.extend(
            " ".join(str(v) for v in row) for row in data["displayed_confusion_with_unknown"]
        )
        lines += ["```", ""]
    lines += [
        "### AHI strata (primary, epoch pooled)",
        "",
        "| AHI | Candidate / admitted subjects | Scored epochs | κ [95% CI] | Accuracy [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    for group, row in data["by_ahi"].items():
        p = row["primary"]
        lines.append(
            f"| {group} | {row['candidate_subjects']} / {p['n_subjects']} | "
            f"{p.get('n_epochs', 0)} | {estimate(p.get('pooled', {}), 'kappa_4class')} | "
            f"{estimate(p.get('pooled', {}), 'accuracy')} |"
        )
    for group, row in data["by_ahi"].items():
        p = row["primary"]
        if not p["n_subjects"]:
            continue
        lines += [
            "",
            f"AHI {group}: pooled F1 [95% CI]: "
            + "; ".join(
                f"{stage} {estimate(p['pooled']['stages'][stage], 'f1')}"
                for stage in ("wake", "light", "deep", "rem")
            )
            + ". "
            + f"Sleep sensitivity {estimate(p['pooled']['stages']['wake'], 'specificity')}; "
            f"sleep specificity {estimate(p['pooled']['stages']['wake'], 'sensitivity')}.",
        ]
    d = data["diagnostic_failed_night_gates_included"]
    lines += ["", "### Diagnostic and interpretation", ""]
    if d["n_subjects"]:
        lines += [
            f"Prespecified diagnostic including night-gate failures: {d['n_subjects']} subjects, "
            f"{d['n_epochs']:,} eligible scored epochs; κ "
            f"{estimate(d['pooled'], 'kappa_4class')}, accuracy "
            f"{estimate(d['pooled'], 'accuracy')}. "
            "This does not bypass product gates or justify displaying failed nights.",
            "",
        ]
    lines += [
        "DREAMT is an apnea-heavy clinical E4 cohort; sensor, population and recording-boundary "
        "domain shifts limit transfer. These results cannot establish WHOOP PSG accuracy, "
        "calibrate WHOOP probabilities, validate wear detection, or diagnose a disorder. "
        "Gate-based exclusions and confidence abstention select easier observations; "
        "conditional agreement does not represent the entire cohort. Small AHI strata "
        "have uncertain generalization; a singleton empirical bootstrap cannot estimate "
        "between-subject uncertainty. No clinical acceptance claim or model promotion "
        "follows from this evaluation. Existing UI/API disclosure remains accurate: Apple "
        "training/testing, experimental low agreement, WHOOP unvalidated, confidence uncalibrated. "
        "No runtime or UI change was needed.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    report = complete_f1(json.loads((OUTPUT / "stages-evaluation.json").read_text()))
    write_json(OUTPUT / "stages-evaluation-with-f1.json", report)
    data = report["aggregate"]
    write_json(OUTPUT / "stages-aggregate-with-f1.json", data)
    target = Path(__file__).resolve().parents[2] / "docs/sleep-staging-validation.md"
    existing = target.read_text().split("\n" + HEADING, 1)[0].rstrip()
    target.write_text(existing + "\n\n" + render(data))


if __name__ == "__main__":
    main()
