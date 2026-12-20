"""Render aggregate-only combined-cohort evaluation; never render restricted rows."""

# ruff: noqa: E501
# Report tables and scientific prose are intentionally long.
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.dreamt.prepare import OUTPUT


def estimate(row: dict[str, Any]) -> str:
    if row.get("value") is None:
        return "unavailable"
    text = f"{row['value']:.4f}"
    interval = row.get("ci95")
    if interval:
        text += f" [{interval['low']:.4f}, {interval['high']:.4f}]"
    return text


def render(data: dict[str, Any]) -> str:
    lines = [
        "## Model v2 (Walch + DREAMT)",
        "",
        "Evaluation completed 2026-12-20. **Indirect validation**, not WHOOP validation.",
        "",
        "DREAMT v2.2.0 (Wang et al., DOI 10.13026/3f7y-2d80) and Walch sleep-accel "
        "1.0.0 (DOI 10.13026/hmhs-py35; method paper DOI 10.1093/sleep/zsz180). "
        "Five subject-held-out folds in each cohort, DREAMT stratified by AHI. "
        "Seed 20261220 fixes subject shuffling; each fold trains on the other four folds "
        "of both cohorts. No hyperparameter search, test-fold scaling or outcome-driven exclusions.",
        "",
        "Candidate: the unchanged 32 §6.6 HR/motion/elapsed-window features, training-only "
        "standardization, multinomial logistic regression with L2=1 and natural-prevalence "
        "loss (all epoch weights 1), followed by v1's learned transition HMM and decoder. "
        "The baseline uses balanced loss. Optimization, zero initialization and all solver "
        "settings are reused from v1; its deterministic fit seed is 20261218. "
        "This tests a combined change of cohort and loss, not their separate causal effects.",
        "",
        "WHOOP's schema stores 1 Hz HR, gravity-dominated gx/gy/gz in g, skin temperature "
        "and record-indexed history R-R words (rr_ms, unix, idx); pipeline.load_rr retrieves sleep-period "
        "records; this does not verify beat timing or physiological ordering. Only HR and motion have supported counterparts in both training cohorts. "
        "E4 supplied vendor HR and averaged one-second axes feed shared adapters; Apple "
        "uses its HR and averaged 20/50 Hz axes. Temperature is absent from Walch and excluded. "
        "EDA, BVP, ECG, respiration, identity, demographics and AHI are not inference inputs. "
        "Elapsed time starts at the supplied interval boundary, never PSG-derived sleep onset; "
        "centered windows and within-night normalization are retrospective signal operations.",
        "",
        "**R-R variant and gain: unavailable.** An actual E4 pulse interval in seconds would "
        "map dimensionally to WHOOP rr_ms by multiplying by 1000, but pulse intervals and "
        "WHOOP interval estimates have different detection/artifact processes. DREAMT's "
        "held/resampled IBI runs lack beat-event times and repeated equal intervals; they "
        "cannot support beat-to-beat HRV. Walch has no IBI stream. No beats were manufactured "
        "and HR variation is not labelled HRV. Only the without-R-R candidate was fitted.",
        "",
        "Pre-registration was written before fitting outside the repository to "
        "dreamt-derived/model-v2-preregistered.json, with a SHA256 sidecar and code, cache, "
        "manifest and frozen-model fingerprints. Per-subject folds, exclusions, fits and "
        "evaluation remain external; no DREAMT-fitted parameters or traces are published. "
        f"Registration SHA256: `{data['preregistration_sha256']}`.",
        "",
        "Unchanged DPREP and night/epoch gates precede scoring. Primary metrics use "
        "eligible recognized PSG epochs and Viterbi labels before confidence abstention. "
        "Unknown reference labels affect scoring only, never HMM continuity. REM/deep "
        "bias is predicted minus reference minutes on that matched scored mask, not "
        "whole-night duration agreement. Displayed matrices below include unknown in the "
        "fifth column; display still requires posterior ≥0.50. Probability calibration "
        "and automatic-window transfer have not been established.",
        "",
        "DREAMT baseline is the frozen bundled v1. For Walch, that artifact has seen all "
        "subjects and is not a held-out comparator: the unchanged v1 training recipe is "
        "refitted on the other four Walch folds. Both Walch candidates therefore hold "
        "out the same subjects. This is a new matched five-fold comparison, not the "
        "original v1 LOSO estimate. V2 also sees only training-fold DREAMT subjects.",
        "",
        "CIs are paired percentile 95% subject-bootstrap intervals, 2,000 draws, seed "
        "20261220. Pooled metrics sum confusion cells; duration biases average subjects. "
        "Resampling is separately within each cohort or AHI stratum. Cross-validation "
        "training-set overlap and sensor-transfer error are not captured by these CIs. "
        f"Released: 100 DREAMT and 31 Walch subjects; admitted: "
        f"{data['dreamt']['n_subjects']} DREAMT and {data['walch']['n_subjects']} Walch. "
        f"Total preparation/night exclusions across cohorts: {data['exclusions']}. "
        "DREAMT preparation excludes off-grid annotations; Walch exclusions follow the "
        "original night coverage/eligibility gates. This selected subset is not all released nights.",
        "",
    ]
    for name, result in [("DREAMT", data["dreamt"]), ("Walch", data["walch"])] + [
        ("DREAMT AHI " + group, result) for group, result in data["by_ahi"].items()
    ]:
        lines += [f"### {name}", ""]
        if result["n_subjects"] < 2:
            lines += ["Unavailable: fewer than two subjects.", ""]
            continue
        lines += [
            f"Subjects: {result['n_subjects']}; scored epochs: {result['v2']['scored_epochs']:,}.",
            "",
            "| Metric | v1 [95% CI] | v2 [95% CI] |",
            "| --- | --- | --- |",
        ]
        for key in (
            "kappa_4class",
            "accuracy",
            "wake_f1",
            "light_f1",
            "deep_f1",
            "rem_f1",
            "sleep_sensitivity",
            "sleep_specificity",
        ):
            lines += [
                f"| {key} | {estimate(result['v1']['metrics'][key])} | {estimate(result['v2']['metrics'][key])} |"
            ]
        for stage in ("rem", "deep"):
            lines += [
                f"| {stage} bias (min, matched mask) | {estimate(result['v1']['bias_min'][stage])} | {estimate(result['v2']['bias_min'][stage])} |"
            ]
        lines += [
            "",
            "Paired pooled κ difference (v2 - v1): " + estimate(result["kappa_difference"]) + ".",
            "",
        ]
        for method in ("v1", "v2"):
            lines += [
                f"{method} displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.",
                "",
                "```text",
            ]
            lines += [
                " ".join(str(int(c)) for c in row) for row in result[method]["displayed_confusion"]
            ]
            lines += ["```", ""]
    lines += [
        "### Promotion decision",
        "",
        "Ship rule: DREAMT pooled held-out κ improves by ≥0.05 over frozen v1, "
        "paired difference CI excludes zero on the positive side, AND Walch "
        "held-out κ declines by no more than 0.02. All conditions must pass.",
        "",
        "Result: **" + ("PASS" if data["ship"] else "FAIL — no runtime model shipped") + "**.",
        "",
        "Clinical apnea burden, E4/Apple-to-WHOOP sensor differences, cohort size, "
        "PSG recording wake margins versus automatic runtime windows, and selection "
        "by signal gates limit generalization. The candidate was fixed after earlier "
        "v1 DREAMT results were known; this is internal held-out development evidence, "
        "not an untouched independent confirmatory cohort. No medical or diagnostic claim follows.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    data = json.loads((OUTPUT / "model-v2-aggregate.json").read_text())
    path = Path(__file__).resolve().parents[2] / "docs/sleep-staging-validation.md"
    text = path.read_text().split("\n## Model v2 (Walch + DREAMT)")[0].rstrip()
    path.write_text(text + "\n\n" + render(data))
