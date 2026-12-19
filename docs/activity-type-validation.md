# Activity-type classifier: validation on PPG-DaLiA

Status: experimental. Model: `src/pulso/analytics/models/activity_type_v1.json`, inference:
`src/pulso/analytics/activity_type.py` (pure numpy). Wired into the sessions API as `suggested_sport` for automatic, unlabelled sessions (science.md §19).
Reproduce: `tools/activity_type/` (`run.py extract|build|train [--save]`, run with `python -I`).

## Dataset

PPG-DaLiA (Reiss, Indlekofer, Schmidt), UCI Machine Learning Repository #495, 15 subjects,
about 2.5 h each, wrist (Empatica E4) and chest (RespiBAN) sensors, daily-life activities.
Licence: **CC BY 4.0**, as stated on https://archive.ics.uci.edu/dataset/495/ppg+dalia
(checked 2026-12-18). Archive downloaded to `.cache/datasets/ppg_dalia/` (git-ignored).

Citation: Reiss, A., Indlekofer, I., Schmidt, P., Van Laerhoven, K. (2019). *Deep PPG:
Large-Scale Heart Rate Estimation with Convolutional Neural Networks.* Sensors 19(14), 3079.
DOI 10.3390/s19143079. Dataset DOI: 10.24432/C53890. (The paper citation is from memory,
not re-checked online; the dataset DOI and licence were read from the UCI page.)

Handling of the untrusted archive: only `.pkl`/`.zip` members were extracted (path-escape
check) into a new directory. The official per-subject format is a Python 2 pickle, so
`tools/activity_type/dalia.py` loads it with a restricted unpickler that resolves only numpy
array-reconstruction helpers and builtin containers; anything else raises (verified with a
test pickle that tried `os.system`). Scripts ran with `python -I`.

## Labels

DaLiA activity ids mapped to five classes; windows whose majority label covers <90 % of the
60 s, and transient periods, are dropped.

| Class | DaLiA activities |
|---|---|
| rest | sitting, working, driving, lunch break |
| walking | walking |
| cycling | cycling |
| stairs | stairs |
| sport_other | table soccer (the only sport-like activity in DaLiA) |

## Features (12, 60 s windows, 30 s step)

Only what Pulso has. Wrist ACC (32 Hz, already in g) is averaged per second into a 1 Hz
vector, standing in for Pulso's 1 Hz gravity vector. No raw 32 Hz information is used.
Motion (8): mean and 90th-percentile direction change between consecutive seconds, ENMO-like
`mean(max(|v|-1,0))`, mean `||v|-1|`, std of `|v|`, mean step `|Δv|`, total std, fraction of
seconds with `|Δv|` > 0.1 g. HR (4): mean, std, slope (bpm/min), range. Heart rate is 1 Hz,
derived from ECG R-peaks (median of beats within ±4 s). Motion features are axis-free
(angles and magnitudes), because Pulso's axes are unverified. Pulso's motion class is not
used (DaLiA has no equivalent).

## Model and evaluation

Multinomial logistic regression (numpy/scipy L-BFGS, standardised inputs, balanced class
weights, L2 = 1.0, not tuned). No new dependency. Leave-one-subject-out (LOSO), 15 folds,
pooled predictions. 2,964 windows (50 % overlap, so about half as many independent ones):
rest 2142, walking 292, cycling 208, stairs 193, sport_other 129. Subject 6 has no walking
windows (recording gaps).

| Model | macro-F1 | accuracy | rest | walking | cycling | stairs | sport_other |
|---|---|---|---|---|---|---|---|
| majority class | 0.168 | 0.723 | 0.839 | 0 | 0 | 0 | 0 |
| HR only | 0.417 | 0.602 | 0.772 | 0.450 | 0.353 | 0.396 | 0.114 |
| motion only | 0.657 | 0.797 | 0.895 | 0.650 | 0.756 | 0.552 | 0.433 |
| **HR + motion** | **0.693** | 0.803 | 0.883 | 0.719 | 0.742 | 0.703 | 0.416 |

Per-subject macro-F1 (mean ± sd over subjects, present classes only): HR-only 0.405 ± 0.146,
motion-only 0.664 ± 0.066, full 0.711 ± 0.139.

Confusion matrix, full model (rows true, columns predicted):

| | rest | walking | cycling | stairs | sport_other |
|---|---|---|---|---|---|
| rest | 1735 | 71 | 59 | 21 | 256 |
| walking | 24 | 215 | 12 | 35 | 6 |
| cycling | 6 | 3 | 178 | 20 | 1 |
| stairs | 4 | 17 | 20 | 148 | 4 |
| sport_other | 18 | 0 | 3 | 4 | 104 |

Among the 822 active windows (non-rest), 645 (78 %) get the right active class and 52 (6 %)
are called rest. The main error is rest → sport_other (256 windows, 12 % of rest): desk work
and meals include arm movement that looks like table soccer.

## Limitations

- **Domain shift.** Features come from the mean of raw 32 Hz E4 accelerometer samples. WHOOP's
  1 Hz gravity stream may be filtered differently, has a different wrist position, and axes
  are unverified. Absolute-magnitude features (ENMO-like, step size) may scale differently;
  the HR features also depend on fitness and on the E4 study population.
- **Thin and narrow classes.** sport_other is a single activity (table soccer) from 15
  subjects. It does not represent running, gym or ball sports. Cycling was indoor/outdoor
  daily-life cycling; stairs and walking were short bouts.
- **Small and homogeneous cohort:** 15 subjects, one protocol, scripted order; the 1 Hz
  sampling cannot see walking cadence (about 2 Hz).
- **Labels:** "rest" mixes sitting, work, driving and lunch; Pulso rest windows may differ.
- **No external validation** on WHOOP data. The LOSO numbers are optimistic for Pulso.
- Hyperparameters were fixed, not tuned, so LOSO is not selection-biased, but it also is not
  optimised.

## Recommendation

Ship as an **experimental** sport suggestion for automatic sessions only: sessions already
detected as active (so the rest class and its 12 % false-sport rate do not matter), shown as
"looks like walking/cycling/stairs", never as a label that overwrites a user choice, with
the probability and the disclosure that it is trained on E4 data. Do not use for
`sport_other` as a named sport, and do not use it to detect activity from rest.
Before enabling by default, collect Pulso sessions with known activity labels and check
(a) feature distributions against DaLiA and (b) the same confusion matrix; if macro-F1 on
that data is clearly below 0.5, remove it.
