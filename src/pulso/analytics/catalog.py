"""Metric catalogue registry: the machine-readable metadata of docs/science.md."""

from typing import Any

METHOD_VERSION = (
    "intermittent-exercise-v1_"
    "science_v2_history_rr_v1_thermal_c_v1_spo2_v1_stress_v1_whoop_scores_v1"
    "_sleep_target_fallback_v1_sleep_gap_v1"
)
DISCLAIMER = "Pulso is not a medical device. Metrics are wellness estimates, not diagnoses."

_REFERENCES: dict[str, tuple[str, int, str, str | None]] = {
    "CSD": (
        "Carney CE, Buysse DJ, Ancoli-Israel S, Edinger JD, Krystal AD, Lichstein KL, Morin CM",
        2012,
        "The Consensus Sleep Diary: Standardizing Prospective Sleep Self-Monitoring",
        "10.5665/sleep.1642",
    ),
    "R01": (
        (
            "Task Force of the European Society of Cardiology and the North American Society "
            "of Pacing and Electrophysiology"
        ),
        1996,
        (
            "Heart rate variability: standards of measurement, physiological interpretation "
            "and clinical use"
        ),
        "10.1161/01.CIR.93.5.1043",
    ),
    "R02": (
        "Shaffer F, Ginsberg JP",
        2017,
        "An Overview of Heart Rate Variability Metrics and Norms",
        "10.3389/fpubh.2017.00258",
    ),
    "R03": (
        "Karlsson M, Hörnsten R, Rydberg A, Wiklund U",
        2012,
        (
            "Automatic filtering of outliers in RR intervals before analysis of heart rate "
            "variability in Holter recordings: a comparison with carefully edited data"
        ),
        "10.1186/1475-925X-11-2",
    ),
    "R04": (
        "Lipponen JA, Tarvainen MP",
        2019,
        (
            "A robust algorithm for heart rate variability time series artefact correction "
            "using novel beat classification"
        ),
        "10.1080/03091902.2019.1640306",
    ),
    "R05": (
        "Tanaka H, Monahan KD, Seals DR",
        2001,
        "Age-predicted maximal heart rate revisited",
        "10.1016/S0735-1097(00",
    ),
    "R06": (
        "Gulati M, Shaw LJ, Thisted RA, Black HR, Bairey Merz CN, Arnsdorf MF",
        2010,
        (
            "Heart rate response to exercise stress testing in asymptomatic women: the St. "
            "James Women Take Heart Project"
        ),
        "10.1161/CIRCULATIONAHA.110.939249",
    ),
    "R07": (
        "Karvonen MJ, Kentala E, Mustala O",
        1957,
        "The effects of training on heart rate; a longitudinal study",
        None,
    ),
    "R08": (
        "Cole CR, Blackstone EH, Pashkow FJ, Snader CE, Lauer MS",
        1999,
        "Heart-rate recovery immediately after exercise as a predictor of mortality",
        "10.1056/NEJM199910283411804",
    ),
    "R12": (
        "Charlton PH, Bonnici T, Tarassenko L, Clifton DA, Beale R, Watkinson PJ",
        2016,
        (
            "An assessment of algorithms to estimate respiratory rate from the "
            "electrocardiogram and photoplethysmogram"
        ),
        "10.1088/0967-3334/37/4/610",
    ),
    "R13": (
        (
            "Charlton PH, Birrenkott DA, Bonnici T, Pimentel MAF, Johnson AEW, Alastruey J, "
            "Tarassenko L, Watkinson PJ, Beale R, Clifton DA"
        ),
        2018,
        ("Breathing Rate Estimation From the Electrocardiogram and Photoplethysmogram: A Review"),
        "10.1109/RBME.2017.2763681",
    ),
    "R14": (
        (
            "van Hees VT, Sabia S, Anderson KN, Denton SJ, Oliver J, Catt M, Abell JG, "
            "Kivimäki M, Trenell MI, Singh-Manoux A"
        ),
        2015,
        ("A Novel, Open Access Method to Assess Sleep Duration Using a Wrist-Worn Accelerometer"),
        "10.1371/journal.pone.0142533",
    ),
    "R15": (
        "van Hees VT et al.",
        2018,
        "Estimating sleep parameters using an accelerometer without sleep diary",
        "10.1038/s41598-018-31266-z",
    ),
    "R17": (
        "Walch O, Huang Y, Forger D, Goldstein C",
        2019,
        (
            "Sleep stage prediction with raw acceleration and photoplethysmography heart rate"
            " data derived from a consumer wearable device"
        ),
        "10.1093/sleep/zsz180",
    ),
    "R18": (
        (
            "Phillips AJK, Clerx WM, O'Brien CS, Sano A, Barger LK, Picard RW, Lockley SW, "
            "Klerman EB, Czeisler CA"
        ),
        2017,
        (
            "Irregular sleep/wake patterns are associated with poorer academic performance "
            "and delayed circadian and sleep/wake timing"
        ),
        "10.1038/s41598-017-03171-4",
    ),
    "R19": (
        "Watson NF et al.",
        2015,
        (
            "Recommended Amount of Sleep for a Healthy Adult: A Joint Consensus Statement of "
            "the American Academy of Sleep Medicine and Sleep Research Society"
        ),
        "10.5665/sleep.4716",
    ),
    "R20": (
        "van Hees VT et al.",
        2013,
        (
            "Separating Movement and Gravity Components in an Acceleration Signal and "
            "Implications for the Assessment of Human Daily Physical Activity"
        ),
        "10.1371/journal.pone.0061691",
    ),
    "R21": (
        "Bull FC et al.",
        2020,
        ("World Health Organization 2020 guidelines on physical activity and sedentary behaviour"),
        "10.1136/bjsports-2020-102955",
    ),
    "R22": (
        (
            "Garber CE, Blissmer B, Deschenes MR, Franklin BA, Lamonte MJ, Lee IM, Nieman DC,"
            " Swain DP; American College of Sports Medicine"
        ),
        2011,
        (
            "Quantity and quality of exercise for developing and maintaining "
            "cardiorespiratory, musculoskeletal, and neuromotor fitness in apparently healthy"
            " adults: guidance for prescribing exercise"
        ),
        "10.1249/MSS.0b013e318213fefb",
    ),
    "R23": (
        "Morton RH, Fitz-Clarke JR, Banister EW",
        1990,
        "Modeling human performance in running",
        "10.1152/jappl.1990.69.3.1171",
    ),
    "R24": (
        "Borresen J, Lambert MI",
        2008,
        "Quantifying training load: a comparison of subjective and objective methods",
        "10.1123/ijspp.3.1.16",
    ),
    "R26": (
        "Impellizzeri FM, Tenan MS, Kempton T, Novak A, Coutts AJ",
        2020,
        "Acute:Chronic Workload Ratio: Conceptual Issues and Fundamental Pitfalls",
        "10.1123/ijspp.2019-0864",
    ),
    "R27": (
        (
            "Keytel LR, Goedecke JH, Noakes TD, Hiilloskorpi H, Laukkanen R, van der Merwe L,"
            " Lambert EV"
        ),
        2005,
        ("Prediction of energy expenditure from heart rate monitoring during submaximal exercise"),
        "10.1080/02640410470001730089",
    ),
    "R28": (
        "Mifflin MD, St Jeor ST, Hill LA, Scott BJ, Daugherty SA, Koh YO",
        1990,
        "A new predictive equation for resting energy expenditure in healthy individuals",
        "10.1093/ajcn/51.2.241",
    ),
    "R29": (
        "Uth N, Sørensen H, Overgaard K, Pedersen PK",
        2004,
        (
            "Estimation of VO2max from the ratio between HRmax and HRrest—the Heart Rate "
            "Ratio Method"
        ),
        "10.1007/s00421-003-0988-y",
    ),
    "R30": (
        "Plews DJ, Laursen PB, Kilding AE, Buchheit M",
        2012,
        (
            "Heart rate variability in elite triathletes, is variation in variability the key"
            " to effective training? A case comparison"
        ),
        "10.1007/s00421-012-2354-4",
    ),
    "R31": (
        "Plews DJ, Laursen PB, Stanley J, Kilding AE, Buchheit M",
        2013,
        (
            "Training adaptation and heart rate variability in elite endurance athletes: "
            "opening the door to effective monitoring"
        ),
        "10.1007/s40279-013-0071-8",
    ),
    "R32": (
        "Buchheit M",
        2014,
        "Monitoring training status with HR measures: do all roads lead to Rome?",
        "10.3389/fphys.2014.00073",
    ),
    "R33": ("Cornelissen G", 2014, "Cosinor-based rhythmometry", "10.1186/1742-4682-11-16"),
    "R34": (
        "Witting W, Kwa IH, Eikelenboom P, Mirmiran M, Swaab DF",
        1990,
        ("Alterations in the circadian rest-activity rhythm in aging and Alzheimer's disease"),
        "10.1016/0006-3223(90",
    ),
    "R35": (
        "Mishra T et al.",
        2020,
        "Pre-symptomatic detection of COVID-19 from smartwatch data",
        "10.1038/s41551-020-00640-6",
    ),
    "R36": (
        "Radin JM, Wineinger NE, Topol EJ, Steinhubl SR",
        2020,
        (
            "Harnessing wearable device data to improve state-level real-time surveillance of"
            " influenza-like illness in the USA: a population-based study"
        ),
        "10.1016/S2589-7500(19",
    ),
}

# id, name, group, unit, evidence, max_quality, method, inputs, valid range, references, limits
_ROWS: tuple[tuple[Any, ...], ...] = (
    (
        "wear_minutes",
        "Wear time",
        "quality",
        "min",
        "convention",
        "ok",
        (
            "Seconds with wear_state on or probable_on divided by 60; confirmed, probable, "
            "unknown and off minutes are reported separately."
        ),
        ("wear_state",),
        "0 to the length of the local day",
        (),
        (
            "Pulso convention: observed wear states, "
            "not total actual wear when history is missing.",
            "Probable-on is inferred from valid HR only.",
        ),
    ),
    (
        "hr_coverage_pct",
        "HR coverage",
        "quality",
        "%",
        "convention",
        "ok",
        (
            "100 * valid worn HR seconds / elapsed requested seconds; the denominator "
            "includes non-wear and missing history."
        ),
        (
            "hr",
            "wear_state",
        ),
        "0-100",
        ("R01",),
        ("Availability indicator, not accuracy.",),
    ),
    (
        "rr_coverage_pct",
        "RR time coverage",
        "quality",
        "%",
        "convention",
        "ok",
        (
            "History R-R: cleaned RR time (300-2000 ms, step < 200 ms) over elapsed time, "
            "times 100. Live runs only: union length of accepted RR intervals over the window."
        ),
        ("rr",),
        "0-100",
        ("R03",),
        (
            "Null when beat timing is unverified.",
            "Overlap is a protocol flag, not extra coverage.",
        ),
    ),
    (
        "rr_artifact_pct",
        "RR artifact share",
        "quality",
        "%",
        "convention",
        "ok",
        (
            "100 * removed intervals / original intervals: history R-R by the range and step "
            "filter, live runs by the RR artifact mask."
        ),
        ("rr",),
        "0-100",
        (
            "R03",
            "R04",
        ),
        ("Not a diagnosed ectopic burden.",),
    ),
    (
        "signal_quality_score",
        "Signal quality score",
        "quality",
        "points",
        "convention",
        "ok",
        (
            "HR coverage percentage for HR; for RR 100 * (accepted interval-union duration / "
            "window) * (accepted / original)."
        ),
        (
            "hr",
            "rr",
        ),
        "0-100",
        ("R01",),
        (
            (
                "Reproducible availability indicator, not ECG signal-to-noise or probability "
                "of accuracy."
            ),
        ),
    ),
    (
        "hr_min",
        "Minimum HR",
        "heart_rate",
        "bpm",
        "standard",
        "ok",
        "Minimum accepted 1 Hz sample in the interval; at least 60 valid seconds.",
        ("hr",),
        "25-240 accepted",
        ("R01",),
        ("Sensitive to optical artifacts; not resting HR.",),
    ),
    (
        "hr_avg",
        "Average HR",
        "heart_rate",
        "bpm",
        "standard",
        "ok",
        "Mean of accepted 1 Hz samples; at least 60 valid seconds.",
        ("hr",),
        "25-240 accepted",
        ("R01",),
        ("Averages only observed seconds, not gaps.",),
    ),
    (
        "hr_max",
        "Maximum observed HR",
        "heart_rate",
        "bpm",
        "standard",
        "ok",
        "Maximum accepted 1 Hz sample; at least 60 valid seconds.",
        ("hr",),
        "25-240 accepted",
        ("R01",),
        ("Not physiological maximum HR or a safe exercise limit.",),
    ),
    (
        "resting_hr_sleep",
        "Resting HR (sleep)",
        "heart_rate",
        "bpm",
        "experimental",
        "low",
        (
            "Median of per-window medians over non-overlapping 5-min windows inside the main "
            "sleep window (all minutes sleep, >=90% HR coverage, no gap >10 s, still wrist); "
            "at least 6 windows."
        ),
        (
            "hr",
            "sleep_wake_epoch",
            "orientation_activity",
        ),
        "25-120",
        ("R32",),
        (
            "Sleep is not controlled waking rest.",
            "The lowest nightly sample is never substituted.",
        ),
    ),
    (
        "resting_hr_daytime",
        "Quiet waking HR",
        "heart_rate",
        "bpm",
        "experimental",
        "low",
        (
            "Median HR of qualifying 5-min windows outside sleep, 30 min after exercise "
            "excluded, >=90% HR/motion coverage."
        ),
        (
            "hr",
            "orientation_activity",
        ),
        "25-120",
        ("R32",),
        ("Posture, caffeine and stress shift it; never mixed with the sleep series.",),
    ),
    (
        "hrmax_estimate",
        "Maximum HR estimate",
        "heart_rate",
        "bpm",
        "validated_elsewhere",
        "ok",
        (
            "Tanaka: 208 - 0.7 * age (age 18-81); optional Gulati: 206 - 0.88 * age; a user "
            "override replaces both."
        ),
        (
            "profile.birth_date",
            "profile.hrmax_override",
        ),
        "about 130-200",
        (
            "R05",
            "R06",
        ),
        (
            "Substantial individual prediction error.",
            "Never derived from a daily maximum.",
        ),
    ),
    (
        "rmssd",
        "RMSSD (nocturnal)",
        "hrv",
        "ms",
        "validated_elsewhere",
        "low",
        (
            "Median over the main sleep window of 5-min RMSSD; each window uses successive "
            "300-2000 ms history R-R pairs with |difference| < 200 ms (>=10 pairs); >=6 "
            "windows. Method of LeonardSEO wearable5.0."
        ),
        (
            "rr",
            "sleep_window",
        ),
        ">=0; commonly 5-200",
        (
            "R01",
            "R02",
            "R50",
        ),
        (
            "Pulse-derived HRV estimate from optical data, not ECG.",
            "External validation: one WHOOP 5.0 owner, 31 nights, 1.69 ms from WHOOP's HRV "
            "(r 0.91); not a clinical validation.",
            "Affected by respiration, ectopy and optical errors.",
        ),
    ),
    (
        "ln_rmssd",
        "ln RMSSD",
        "hrv",
        "ln(ms)",
        "validated_elsewhere",
        "low",
        "ln(RMSSD / 1 ms); RMSSD = 0 gives null (zero_variability).",
        ("rmssd",),
        "often 1.6-5.3",
        (
            "R30",
            "R31",
            "R50",
        ),
        ("Same limits as RMSSD.",),
    ),
    (
        "sdnn",
        "SDNN (nocturnal)",
        "hrv",
        "ms",
        "experimental",
        "low",
        (
            "Median over the RMSSD windows of the sample standard deviation (n-1) of cleaned "
            "history R-R intervals."
        ),
        (
            "rr",
            "rr_artifact_mask",
        ),
        "often 5-200",
        (
            "R01",
            "R02",
        ),
        ("Five-minute SDNN is not interchangeable with 24-hour SDNN.",),
    ),
    (
        "pnn50",
        "pNN50 (nocturnal)",
        "hrv",
        "%",
        "experimental",
        "low",
        (
            "Median over the RMSSD windows of 100 * count(|x_j - x_i| > 50 ms) / number of "
            "successive pairs (strict >)."
        ),
        (
            "rr",
            "rr_artifact_mask",
        ),
        "0-100",
        (
            "R01",
            "R02",
        ),
        ("Strongly age and breathing dependent.",),
    ),
    (
        "respiratory_rate_sleep",
        "Respiratory rate (sleep)",
        "respiration",
        "breaths/min",
        "validated_elsewhere",
        "low",
        (
            "Per 60 s of beat time, the f^2-weighted DFT peak (0.1-0.5 Hz) of the 4-Hz "
            "resampled, detrended, Hann-windowed R-R tachogram; nightly median of >=10 "
            "windows in the main sleep window. Method of LeonardSEO wearable5.0."
        ),
        (
            "rr",
            "sleep_window",
        ),
        "6-30 detectable",
        (
            "R12",
            "R13",
            "R50",
        ),
        (
            "Estimated from respiratory sinus arrhythmia, not airflow.",
            "External validation: one WHOOP 5.0 owner, 31 nights, 0.17 breaths/min from "
            "WHOOP's value (r 0.86); not a clinical validation.",
        ),
    ),
    (
        "sleep_window",
        "Main sleep window",
        "sleep",
        "unix s",
        "experimental",
        "low",
        (
            "Onset and final awakening of the main sleep period estimated from wrist "
            "orientation change (axis-free adaptation of the van Hees angle method) and HR "
            "corroboration. Quiet runs may bridge up to 5 min of missing raw motion/wear "
            "with a bounded filter halo (Pulso convention); unknown time is not sleep."
        ),
        (
            "accel",
            "hr",
        ),
        "up to 14 h",
        (
            "R14",
            "R15",
        ),
        (
            "No bed-time diary: time in bed is unknown.",
            "Quiet wake can be classified as sleep.",
            "Short missing-gap continuity is a Pulso convention, not validated on PSG.",
            "Adapted method: uses the angle between successive gravity directions because the "
            "strap's axis orientation is unknown; published accuracy figures do not transfer.",
        ),
    ),
    (
        "sleep_wake_epoch",
        "Sleep/wake epochs",
        "sleep",
        "state",
        "experimental",
        "low",
        (
            "One-minute labels sleep, wake or unknown from sustained wrist inactivity (>=5 "
            "min of orientation change <=5 deg) and HR <= 60th percentile + 5 bpm. No stages."
        ),
        (
            "accel",
            "hr",
        ),
        "sleep | wake | unknown",
        (
            "R14",
            "R17",
        ),
        (
            "Experimental sleep stages use a separate model with low agreement "
            "and no WHOOP PSG validation.",
            "Naps outside candidate windows may be missed.",
        ),
    ),
    (
        "total_sleep_time",
        "Total sleep time",
        "sleep",
        "min",
        "experimental",
        "low",
        "Sum of sleep-labelled minutes inside the main sleep window.",
        (
            "sleep_wake_epoch",
            "sleep_window",
        ),
        "0-840",
        ("R14",),
        ("Immobility-based estimate.",),
    ),
    (
        "sleep_onset_latency",
        "Sleep onset latency",
        "sleep",
        "min",
        "experimental",
        "low",
        "(onset - bed_time) / 60; requires an explicitly supplied bed time.",
        (
            "sleep_window",
            "diary.bed_time",
        ),
        ">=0",
        ("CSD", "R14"),
        ("Unsupported without a bed-time entry.",),
    ),
    (
        "wake_after_sleep_onset",
        "Wake after sleep onset",
        "sleep",
        "min",
        "experimental",
        "low",
        "Wake minutes in [onset, final awakening).",
        ("sleep_wake_epoch",),
        ">=0",
        ("R14",),
        ("Unknown minutes widen the range.",),
    ),
    (
        "sleep_efficiency",
        "Sleep efficiency (time in bed)",
        "sleep",
        "%",
        "experimental",
        "low",
        (
            "100 * main-night TST minutes / elapsed bed-to-rise minutes; "
            "needs both diary boundaries."
        ),
        (
            "sleep_wake_epoch",
            "diary.bed_time",
            "diary.rise_time",
        ),
        "0-100",
        ("CSD", "R14"),
        ("Unsupported without a diary entry; see sleep_maintenance_efficiency.",),
    ),
    (
        "sleep_maintenance_efficiency",
        "Sleep maintenance efficiency",
        "sleep",
        "%",
        "experimental",
        "low",
        ("100 * sleep minutes in [onset, final awakening) / elapsed minutes of that interval."),
        (
            "sleep_wake_epoch",
            "sleep_window",
        ),
        "0-100",
        ("R14",),
        ("Not the same as time-in-bed efficiency.",),
    ),
    (
        "sleep_midpoint",
        "Sleep midpoint",
        "sleep",
        "min since local midnight",
        "experimental",
        "low",
        (
            "onset + (final awakening - onset) / 2, shown as local clock time; value is "
            "minutes after local midnight of the wake-up day."
        ),
        ("sleep_window",),
        "0-1440",
        ("R14",),
        ("Interval midpoint, not the median sleep minute.",),
    ),
    (
        "sleep_duration_24h",
        "Sleep duration (24 h)",
        "sleep",
        "min",
        "experimental",
        "low",
        (
            "Sleep minutes in the noon-to-noon accounting interval ending at noon of the "
            "wake-up day, each minute once, naps included."
        ),
        ("sleep_wake_epoch",),
        "0 to interval length",
        (
            "R14",
            "R19",
        ),
        ("Requires >=90% known labels.",),
    ),
    (
        "sleep_regularity_index",
        "Sleep regularity index",
        "sleep",
        "points",
        "validated_elsewhere",
        "low",
        (
            "200 * A / N - 100 over minute pairs 24 h apart in a trailing 7 x 24 h window (A "
            "= equal labels, N = known pairs)."
        ),
        ("sleep_wake_epoch",),
        "-100 to 100",
        ("R18",),
        (
            "Regularity of timing, not adequacy of duration.",
            "Needs >=5 of 6 adjacent day pairs with >=80% paired minutes.",
        ),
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
        (
            "Sum of 0.5**k * max(target - main-night TST[d-1-k], 0), k=0..6; "
            "all seven prior nights required."
        ),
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
        "Personal target + min(decayed sleep debt, 60 min); base target until debt is available.",
        ["sleep_target", "sleep_debt"],
        "420-600",
        [],
        [
            "Pulso convention, not WHOOP-equivalent or measured biological need.",
            "Sleep classification uncertainty propagates; "
            "base target used until debt is available.",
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
            "Sleep classification uncertainty propagates; "
            "base target used until debt is available.",
        ],
    ),
    (
        "sleep_window_efficiency",
        "Sleep efficiency (window-based estimate)",
        "sleep",
        "%",
        "convention",
        "low",
        (
            "100 * known sleep duration / elapsed detected window duration; >=90% known, "
            "no unknown run >5 min, at least one sleep minute; "
            "boundary minutes weighted by overlap."
        ),
        ["sleep_wake_epoch", "sleep_window"],
        "0-100",
        [],
        [
            (
                "Pulso convention: detected window is not time in bed; quiet wake "
                "inflates efficiency."
            ),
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
        (
            "sleep_duration_24h",
            "profile.sleep_target_min",
        ),
        "0-100",
        ("R19",),
        ("Pulso convention; not stages, quality or biological need.",),
    ),
    (
        "sleep_shortfall_7d",
        "Sleep shortfall (7 days)",
        "sleep",
        "min",
        "convention",
        "low",
        (
            "sum over the last 7 completed days of max(0, target - sleep_duration_24h); all "
            "seven days required."
        ),
        (
            "sleep_duration_24h",
            "profile.sleep_target_min",
        ),
        "0-3780",
        ("R19",),
        ("Not a physiological sleep-debt model; surplus does not repay a deficit.",),
    ),
    (
        "moderate_activity_minutes",
        "Moderate activity",
        "activity",
        "min",
        "experimental",
        "ok",
        ("Minutes with HR reserve fraction 0.40 <= r < 0.60 over eligible observed seconds."),
        (
            "hr",
            "profile.hrmax",
            "profile.hrrest",
        ),
        "0 to observed duration",
        ("R22",),
        (("HR rises with heat, stress, illness and medication; low-HR strength work is missed."),),
    ),
    (
        "vigorous_activity_minutes",
        "Vigorous activity",
        "activity",
        "min",
        "experimental",
        "ok",
        "Minutes with HR reserve fraction 0.60 <= r <= 1.00.",
        (
            "hr",
            "profile.hrmax",
            "profile.hrrest",
        ),
        "0 to observed duration",
        ("R22",),
        ("Same limits as moderate activity.",),
    ),
    (
        "mvpa_minutes",
        "Moderate-to-vigorous minutes",
        "activity",
        "min",
        "experimental",
        "ok",
        "moderate + vigorous minutes, no double weighting.",
        (
            "moderate_activity_minutes",
            "vigorous_activity_minutes",
        ),
        ">=0",
        (
            "R21",
            "R22",
        ),
        ("Null (not zero) when the day is incomplete.",),
    ),
    (
        "sedentary_proxy_minutes",
        "Low-motion waking time",
        "activity",
        "min",
        "experimental",
        "low",
        ("Waking minutes with orientation activity <= 1 deg and median reserve fraction < 0.40."),
        (
            "sleep_wake_epoch",
            "orientation_activity",
            "hr",
        ),
        "0 to waking minutes",
        (
            "R20",
            "R21",
        ),
        ("Wrist data cannot tell sitting from quiet standing.",),
    ),
    (
        "trimp_integrated",
        "Integrated HR load",
        "load",
        "AU",
        "experimental",
        "low",
        (
            "sum over accepted seconds of (1/60) * r_t * a * exp(b * r_t); male a = 0.64, b ="
            " 1.92; female a = 0.86, b = 1.67."
        ),
        (
            "hr",
            "profile.sex",
            "profile.hrmax",
            "profile.hrrest",
        ),
        ">=0",
        (
            "R23",
            "R24",
        ),
        ("Pulso adaptation of the Banister TRIMP; not comparable with other products.",),
    ),
    (
        "session_strain",
        "Session strain (Pulso convention)",
        "load",
        "points",
        "convention",
        "low",
        "min(21, 21 * ln(1 + L / 20) / ln(16)); L is session integrated TRIMP.",
        ("trimp_integrated",),
        "0-21",
        (),
        (
            "Pulso convention: 300 AU anchor; not additive or comparable to daily strain.",
            "HR-based estimate, not muscular load; inherits session coverage gates.",
        ),
    ),
    (
        "daily_strain",
        "Strain (Pulso convention)",
        "load",
        "points",
        "convention",
        "low",
        "min(21, 21 * ln(1 + L / 20) / ln(1 + 500 / 20)) with L = trimp_integrated.",
        ("trimp_integrated",),
        "0-21",
        (
            "R23",
            "R24",
        ),
        (
            "500 AU is a display anchor chosen by Pulso, not a physiological maximum.",
            "Needs >=20 h wear and >=90% HR coverage; otherwise observed-portion only.",
        ),
    ),
    (
        "acute_chronic_workload_ratio",
        "Acute:chronic workload ratio",
        "load",
        "ratio",
        "convention",
        "low",
        "mean(L[d-6..d]) / mean(L[d-34..d-7]); needs 35 complete calendar days.",
        ("trimp_integrated",),
        ">=0",
        ("R26",),
        (
            "No safe zone or injury-risk meaning is implied.",
            "Ratio artifacts are documented in the literature.",
        ),
    ),
    (
        "resting_energy_expenditure",
        "Resting energy expenditure",
        "energy",
        "kcal/day",
        "validated_elsewhere",
        "ok",
        "Mifflin-St Jeor: 10 * kg + 6.25 * cm - 5 * age + s (s = 5 male, -161 female).",
        ("profile",),
        "about 800-3000",
        ("R28",),
        ("Predicts REE, not measured BMR.",),
    ),
    (
        "exercise_energy_gross",
        "Exercise energy (gross)",
        "energy",
        "kcal",
        "experimental",
        "low",
        (
            "Keytel model without VO2max, summed over eligible exercise seconds (male kJ/min "
            "= -55.0969 + 0.6309 * HR + 0.1988 * kg + 0.2017 * age)."
        ),
        (
            "hr",
            "profile",
        ),
        ">=0",
        ("R27",),
        (
            "Estimate for steady aerobic exercise at 57-90% HRmax only.",
            "Not total daily energy expenditure.",
        ),
    ),
    (
        "vo2max_hr_ratio",
        "VO2max estimate (HR ratio)",
        "fitness",
        "mL/kg/min",
        "validated_elsewhere",
        "low",
        "15.3 * HRmax / HRrest.",
        (
            "profile.hrmax",
            "profile.hrrest",
        ),
        "display range 15-90",
        ("R29",),
        (
            "Validated in 46 well-trained men; other adults are extrapolation.",
            "Not measured aerobic capacity.",
        ),
    ),
    (
        "ln_rmssd_deviation",
        "HRV deviation",
        "recovery",
        "ln(ms)",
        "convention",
        "low",
        (
            "ln RMSSD today minus the mean of >=5 valid nights in the preceding 7 days; "
            "percent difference = 100 * (exp(delta) - 1)."
        ),
        ("ln_rmssd",),
        "unbounded",
        (
            "R30",
            "R31",
        ),
        ("Smallest-worthwhile-change band is a Pulso convention.",),
    ),
    (
        "resting_hr_deviation",
        "Resting HR deviation",
        "recovery",
        "bpm",
        "convention",
        "low",
        (
            "Sleep resting HR today minus the mean of >=5 prior sleep values in the preceding"
            " 7 days."
        ),
        ("resting_hr_sleep",),
        "signed",
        ("R32",),
        ("Never mixed with daytime resting HR.",),
    ),
    (
        "readiness_score",
        "Readiness (Pulso convention)",
        "recovery",
        "points",
        "convention",
        "low",
        (
            "0.50 * hrv_component + 0.20 * rhr_component + 0.30 * sleep_component, with "
            "component = clip(70 +/- 15 * z, 0, 100)."
        ),
        (
            "ln_rmssd",
            "resting_hr_sleep",
            "sleep_component",
        ),
        "0-100",
        (
            "R19",
            "R30",
            "R31",
            "R32",
        ),
        (
            ("All constants and weights are design choices, not an outcome-validated model."),
            "Does not detect overtraining or prescribe rest.",
        ),
    ),
    (
        "unusual_pattern_flag",
        "Unusual pattern flag",
        "recovery",
        "flag",
        "experimental",
        "low",
        (
            "True when RHR, lnRMSSD and respiratory rate all deviate from the 28-day baseline"
            " (z thresholds and minimum deltas) on two consecutive days."
        ),
        (
            "resting_hr_sleep",
            "ln_rmssd",
            "respiratory_rate_sleep",
        ),
        "true | false | unknown",
        (
            "R35",
            "R36",
        ),
        (
            ("Never a diagnosis; sleep, exercise, alcohol and stress also move these signals."),
            "Unknown is not reassurance.",
        ),
    ),
    (
        "hr_cosinor_mesor",
        "24 h HR mesor",
        "circadian",
        "bpm",
        "standard",
        "ok",
        (
            "Intercept M of the cosinor fit HR(t) = M + b cos(2 pi t / 24) + c sin(2 pi t / "
            "24) over 288 five-minute bins."
        ),
        ("hr",),
        "25-240",
        ("R33",),
        ("Daily activity, exercise and sleep mask endogenous phase.",),
    ),
    (
        "hr_cosinor_amplitude",
        "24 h HR amplitude",
        "circadian",
        "bpm",
        "standard",
        "ok",
        "sqrt(b^2 + c^2), half peak-to-trough.",
        ("hr",),
        ">=0, often 0-30",
        ("R33",),
        ("No health cutoff.",),
    ),
    (
        "hr_cosinor_acrophase",
        "24 h HR peak time",
        "circadian",
        "h",
        "standard",
        "low",
        "(atan2(c, b) mod 2 pi) * 24 / (2 pi): local hour of the fitted peak.",
        ("hr",),
        "[0, 24)",
        ("R33",),
        ("Withheld (weak_rhythm) when amplitude < 1 bpm or R^2 < 0.10.",),
    ),
    (
        "interdaily_stability",
        "Interdaily stability",
        "circadian",
        "ratio",
        "validated_elsewhere",
        "low",
        (
            "N * sum_h (mean_h - mean)^2 / (p * D) over hourly activity means across the "
            "trailing 7 complete days."
        ),
        ("orientation_activity",),
        "0-1",
        ("R34",),
        ("Not a sleep-stage or fragmentation index.",),
    ),
    (
        "intradaily_variability",
        "Intradaily variability",
        "circadian",
        "ratio",
        "validated_elsewhere",
        "low",
        (
            "N * sum (x_i - x_(i-1))^2 / ((N - 1) * D) over consecutive hourly means in the "
            "trailing 7 days."
        ),
        ("orientation_activity",),
        ">=0, often 0-2",
        ("R34",),
        ("Hourly wrist activity only.",),
    ),
    (
        "hr_zone_minutes",
        "Minutes per HR zone",
        "heart_rate",
        "min",
        "convention",
        "ok",
        (
            "Minutes of accepted HR in Karvonen reserve buckets below_zone, zone_1 [0.5,0.6) "
            "... zone_5 [0.9,1.0], above_reference, plus an unknown bucket."
        ),
        (
            "hr",
            "profile.hrmax",
            "profile.hrrest",
        ),
        "0 to observed duration",
        (
            "R07",
            "R22",
        ),
        ("Pulso's five zone labels are a convention, not lactate or ventilatory zones.",),
    ),
    (
        "heart_rate_recovery_60s",
        "HR recovery after exercise (60 s)",
        "heart_rate",
        "bpm",
        "experimental",
        "low",
        ("median(HR[t0-5, t0)) - median(HR[t0+55, t0+65)) after an identifiable exercise stop t0."),
        (
            "hr",
            "orientation_activity",
        ),
        "commonly 0-80, negative kept",
        ("R08",),
        (("Do not apply the published mortality cutoff or any prognosis to passive data."),),
    ),
    (
        "wear_state",
        "Wear state",
        "quality",
        "state",
        "convention",
        "ok",
        (
            "Per-second on, probable_on, off or unknown from decoded on/off events; valid HR "
            "alone gives probable_on."
        ),
        (
            "events",
            "hr",
        ),
        "categorical",
        ("R01",),
        ("Motionless sleep never implies off.",),
    ),
    (
        "rr_artifact_mask",
        "RR artifact mask",
        "quality",
        "flag",
        "validated_elsewhere",
        "ok",
        (
            "Interval-level detection of implausible or ectopic-like beats following "
            "published artifact-correction methods."
        ),
        ("rr",),
        "per interval",
        (
            "R03",
            "R04",
        ),
        ("Requires verified interval ordering.",),
    ),
)

_REFERENCES["R48"] = (
    "Krauchi K, Wirz-Justice A",
    1994,
    (
        "Circadian rhythm of heat production, heart rate, and skin and "
        "core temperature under unmasking conditions in men"
    ),
    "10.1152/ajpregu.1994.267.3.R819",
)

_ROWS = (
    *_ROWS,
    (
        "skin_temperature_index",
        "Skin temperature (sleep)",
        "respiration",
        "°C",
        "validated_elsewhere",
        "low",
        (
            "Mean of worn F73/100 °C readings (5-45 °C) in the completed main sleep window; "
            ">=1800 seconds and >=70% window coverage."
        ),
        ["F73 raw word", "wear_state", "sleep_window"],
        "5-45 °C; usually 31-36",
        ["R48", "R50"],
        [
            "Wrist skin-sensor reading, not core temperature; not fever detection.",
            (
                "External validation: one WHOOP 5.0 owner, 29 nights, 0.10 °C from WHOOP's "
                "skin temperature (r 0.89); no reference thermometer."
            ),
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
        (
            "Nightly skin temperature minus median of prior 14 calendar nights; minimum 7 "
            "valid nights, excluding today."
        ),
        ["skin_temperature_index", "prior 14 nights"],
        "-15 to +15 °C",
        ["R48"],
        [
            "Pulso convention baseline; not fever detection or a diagnosis.",
            "Environment, fit, sensor drift and experimental sleep boundaries affect changes.",
            (
                "Physiology context: Krauchi and Wirz-Justice 1994, DOI "
                "10.1152/ajpregu.1994.267.3.R819; not validation of this deviation."
            ),
        ],
    ),
)


_REFERENCES["R49"] = (
    "Kim HG, Cheon EJ, Bai DS, Lee YH, Koo BH",
    2018,
    "Stress and Heart Rate Variability: A Meta-Analysis and Review of the Literature",
    "10.30773/pi.2017.08.17",
)

_ROWS = (
    *_ROWS,
    (
        "autonomic_load_still",
        "Autonomic load while still",
        "recovery",
        "points",
        "convention",
        "low",
        (
            "Per 300-s still waking window: score = 0.5*min(max(0, median HR - sleep RHR)/30, 1)"
            " + 0.5*min(max(0, lnRMSSD baseline - ln RMSSD)/ln 2, 1); levels at 0.25/0.50/0.75;"
            " daily value = 100 * mean score; needs >=3 scored windows and >=50% of still windows."
        ),
        ["hr", "orientation", "wear_state", "live_rr", "resting_hr_sleep", "ln_rmssd_baseline_7d"],
        "0-100 points; window levels Low, Moderate, Elevated, High",
        ["R49", "R01", "R02"],
        [
            "Pulso convention, not WHOOP-equivalent; not psychological stress or a diagnosis.",
            "Awake HR and RMSSD normally differ from sleep; Moderate can be a usual waking state.",
            (
                "Posture, caffeine, heat, illness, speaking and recent exercise move both terms;"
                " needs live RR."
            ),
        ],
    ),
)


_REFERENCES["R50"] = (
    "LeonardSEO",
    2026,
    (
        "wearable5.0: WHOOP 5.0 / MG BLE protocol findings, FINDINGS.md sections 8, 12, 13 "
        "and 18 (MIT License)"
    ),
    None,
)

_ROWS = (
    *_ROWS,
    (
        "spo2_sleep",
        "Blood oxygen (sleep)",
        "respiration",
        "%",
        "validated_elsewhere",
        "low",
        (
            "Mean over the main sleep window of the strap's own SpO2 windows (F82, 30 s every "
            "1200 s during sleep): per window the median of 70-100 values, >=5 valid seconds. "
            "Method of LeonardSEO wearable5.0."
        ),
        ["F82 raw byte", "sleep_window"],
        "70-100 %",
        ["R50"],
        [
            (
                "External validation: one WHOOP 5.0 owner, 31 nights, 0.72 % from WHOOP's value "
                "(r 0.81); not a clinical oximeter comparison."
            ),
            "Two nights of another strap moved opposite to the app value; unexplained.",
            "Not a diagnosis of sleep apnea or any respiratory condition.",
        ],
    ),
)

_APPROX = "Approximation of WHOOP's score, external single-subject validation (R50, one owner)."

_ROWS = (
    *_ROWS,
    (
        "day_strain_estimate",
        "Day strain (estimate)",
        "load",
        "points",
        "experimental",
        "low",
        (
            "DS-E: 0.78115 * L^0.40855, capped at 21, where L is the sum over minutes with mean "
            "HR >= 94 bpm of exp(0.065 * (HR - 100)). Calendar day; running value with flag "
            "day_in_progress while the day is unfinished."
        ),
        ["hr"],
        "0-21",
        ["R50"],
        [
            _APPROX,
            (
                "Out of sample on one owner: 5 of 21 cardio-only cycles within 0.3 points "
                "(mean error 0.47); all 30 cycles 7 within 0.3, mean 0.74, worst 1.77 on a "
                "muscular day. Strength work reads low."
            ),
            "Uses the strap's own HR scale (about 3 bpm above WHOOP's) and calendar days.",
        ],
    ),
    (
        "session_strain_estimate",
        "Session strain (estimate)",
        "load",
        "points",
        "experimental",
        "low",
        "The DS-E model applied to the minutes of one session; sessions cannot be added.",
        ["hr"],
        "0-21",
        ["R50"],
        [
            _APPROX,
            "The model was fitted on whole cycles; sessions are an extension, not validated.",
        ],
    ),
    (
        "sleep_need_estimate",
        "Sleep need (estimate)",
        "sleep",
        "min",
        "experimental",
        "low",
        (
            "Baseline (your sleep target) + debt (1/2 of the last scored sleep's shortfall, "
            "capped at 127.8 min) + recent-strain need (25995.162137 s^0.728090984 "
            "exp(0.167421361 s) ms, s = previous day's strain estimate) - nap sleep."
        ),
        ["sleep_target", "total_sleep_time", "day_strain_estimate"],
        ">=0",
        ["R50"],
        [
            _APPROX,
            (
                "Rule settled against WHOOP's API on one owner: shortfall and cap exact on 31 of "
                "31 nights; 9.3 min mean error chained from WHOOP's own previous need (28 "
                "nights, 18 within 15 min)."
            ),
            "Pulso replaces WHOOP's learned baseline with your sleep target and chains from its "
            "own earlier needs, so that accuracy does not carry over.",
            "Debt share 1/2 versus 9/14 is open in the source; 1/2 is used.",
        ],
    ),
    (
        "sleep_performance_estimate",
        "Sleep performance (estimate)",
        "sleep",
        "%",
        "experimental",
        "low",
        (
            "SP-C2: 94.81929 - 4.67893 x^-2.88390 + 0.23588 (consistency - 80), x = asleep / "
            "need, clipped to 0-100; consistency is not available and counts as 80."
        ),
        ["total_sleep_time", "sleep_need_estimate"],
        "0-100",
        ["R50"],
        [
            _APPROX,
            (
                "Leave-one-out on WHOOP's own need: 25 of 31 nights within 2 points, mean 1.60; "
                "14 of 17 frozen nights within 2, the misses all high."
            ),
            "With Pulso's own need estimate and asleep time the error is larger.",
        ],
    ),
    (
        "recovery_estimate",
        "Recovery (estimate)",
        "recovery",
        "%",
        "experimental",
        "low",
        (
            "REC-L: 100 / (1 + e^-z), z = 1.57883 + 2.45494 ln(HRV / B) + 0.20044 (sleep "
            "performance - mean) / 10 - 0.11481 (resting HR - mean); B and the means come from "
            "your earlier nights. First 3 nights calibrating. Bands 67-100 green, 34-66 "
            "yellow, 0-33 red."
        ),
        ["rmssd", "resting_hr_sleep", "sleep_performance_estimate"],
        "0-100",
        ["R50"],
        [
            _APPROX,
            (
                "Fails on new nights: leave-one-out 5 of 27 nights within 3 points (mean error "
                "7.36); on 9 unseen nights 1 was within 3 and 8 ran high."
            ),
            "Treat as a rough, usually optimistic estimate; Pulso's own HRV and RHR baselines "
            "replace the owner's personal constants.",
        ],
    ),
)


# Metric id -> population norm table (``analytics/norms``) whose measurement context matches.
# Short-term RMSSD (Nunan) is awake and supine; nightly RMSSD from a wrist is not comparable,
# so ``rmssd`` has no entry and shows no population band. Steps are not collected.
POPULATION_NORMS: dict[str, str] = {
    "resting_hr_sleep": "resting_heart_rate_bpm",
    "respiratory_rate_sleep": "nocturnal_respiratory_rate_per_min",
    "vo2max_hr_ratio": "vo2max_ml_kg_min",
    "mvpa_minutes": "mvpa_moderate_equiv_min_per_week",
}


def _info(row: tuple[Any, ...]) -> dict[str, Any]:
    (metric_id, name, group, unit, evidence, max_quality, method, inputs, valid, refs, limits) = row
    citations = [
        dict(zip(("key", "authors", "year", "title", "doi"), (key, *_REFERENCES[key]), strict=True))
        for key in refs
    ]
    return {
        "id": metric_id,
        "name": name,
        "group": group,
        "unit": unit,
        "evidence": evidence,
        "max_quality": max_quality,
        "is_estimate": evidence != "standard",
        "is_pulso_convention": evidence == "convention",
        "method": method,
        "inputs": list(inputs),
        "valid_range": valid,
        "citations": citations,
        "limitations": list(limits),
        "method_version": METHOD_VERSION,
        "science_anchor": metric_id,
        "population_norm": POPULATION_NORMS.get(metric_id),
    }


CATALOGUE: dict[str, dict[str, Any]] = {row[0]: _info(row) for row in _ROWS}

_NOT_DAILY = frozenset(
    {
        "session_strain",
        "session_strain_estimate",
        "sleep_window",
        "sleep_wake_epoch",
        "hr_zone_minutes",
        "heart_rate_recovery_60s",
        "wear_state",
        "rr_artifact_mask",
    }
)
DAILY_IDS: tuple[str, ...] = tuple(i for i in CATALOGUE if i not in _NOT_DAILY)
