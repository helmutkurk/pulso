# Experimental sleep-stage validation

Measured subject-held-out results; no WHOOP+PSG validation or medical-grade claim.

Status: **evaluated; low_agreement**. Evaluation: 2026-12-18T09:58:17.429808+00:00.
Frozen science §6.6 SHA256: `65ab3e3cec14561aff7982d37a83297409bcc4756592db22adff1711246d200a`.
Model SHA256 (canonical JSON excluding digest fields): `26ca217833faede428f5e275efe1a7d2362f4d985b255d47339da2828cbee346`.

## Reproduction

Python 3.13, locked project environment; CPU float64 and one BLAS thread. No fold tuning, feature selection, threshold search, or probability calibration.

```bash
uv sync --frozen
uv run python -m tools.sleep_stages.download
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.sleep_stages.validate
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 uv run python -m tools.sleep_stages.train
```

This execution used `--root /tmp/pulso-datasets/sleep-accel-1.0.0` because the managed sandbox denied writing the default cache. Data and per-epoch outputs stayed outside the repository. Downloader verifies every source file against the HTTPS PhysioNet SHA256 manifest; ingestion verifies them again. Steps are intentionally unused.

Only aggregate metrics are printed below. Per-epoch held-out arrays and full machine-readable evaluation are written beside the dataset outside the repo. Ordinal subject keys denote deterministic sorted-file fold membership; no participant traces/features are published.

## Evidence and limitations

- Experimental estimate — low agreement unless all prespecified targets pass. Not a diagnosis or a medical device.
- Internal subject-held-out Apple Watch evaluation does not validate WHOOP. Different PPG sampling/filtering, wrist vectors, wear detection and firmware remain unvalidated domain shifts.
- The small single-laboratory sample excludes sleep apnea and REM behaviour disorder. Demographic subgroup metadata are not supplied in the selected streams; no subgroup validity is inferred.
- Training intervals include PSG recording wake margins; runtime uses an automatic main sleep window. This boundary-selection shift changes elapsed-time features; the sleep-window detector and its 16-hour gate are not validated here.
- HR variation is not beat-to-beat HRV. There is no EEG/EOG/EMG, respiratory input, clinical diagnosis, or WHOOP+PSG external validation. Quiet wake and N2/N3 overlap may cause substantial error.
- Probabilities are uncalibrated model marginals; high confidence does not establish medical certainty. Abstention raises conditional agreement only by reducing coverage.
- Gates exclude nights and epochs before scoring. Complete-night duration agreement can be unavailable; observed-mask differences and bounds are not whole-night agreement.
- Bootstrap intervals describe subject sampling in this small dataset, not sensor-transfer error or clinical generalization. Robustness perturbations are not independent clinical validation.

## Denominators and exclusions

Released subjects: 31; evaluated: 12; excluded: 19. Total epochs (including excluded intervals): 27211; eligible: 10983; displayed: 10490. Eligible/total = 40.362%; displayed/eligible = 95.511%.

Night gates apply before fitting/scoring; unknown PSG codes are unscored and break sequences. HMM runs also break at signal gaps. Initial/terminal wake stays in label-recording bounds. No labels enter features, learned normalization or held-out predictions (apart from scoring masks that break unscored runs). Runtime also demands original worn-HR coverage and verified physical semantics; dataset availability is only a wear proxy.

## Primary, unsmoothed and displayed agreement

All accuracy/sensitivity/specificity/PPV values are fractions. Rows are PSG; columns predictions in wake/light/deep/rem order (three-class wake/nrem/rem). Pooled and equal-subject means are separate. Each scalar includes contributing subject/epoch counts, null undefined values and valid/invalid subject-bootstrap counts. Bootstrap: 2000 PCG64 subject draws, seed 20261218; percentile 95% CIs.

## Measured agreement summary

| Primary endpoint | Equal-subject mean (95% CI) | Pooled (95% CI) |
|---|---|---|
| accuracy | 0.551399 (0.477398, 0.609242) | 0.562233 (0.503862, 0.612560) |
| kappa_4class | 0.356703 (0.271876, 0.433347) | 0.374694 (0.312973, 0.435469) |
| accuracy_3class | 0.713780 (0.648297, 0.765285) | 0.723664 (0.671762, 0.768702) |
| kappa_3class | 0.435835 (0.347256, 0.524084) | 0.448392 (0.363046, 0.532410) |

Only 12/31 subjects passed frozen gates. Eligible/total coverage is 40.36%; displayed/eligible is 95.51%, and displayed/total is 38.55%.
Primary complete-night duration pairs: 1; displayed complete-night duration pairs: 0. Fewer than two pairs cannot estimate limits of agreement; these are null, not zero. Missing duration agreement fails acceptance.

### Coverage with released-subject bootstrap

```json
{
  "displayed_fraction_of_eligible": 0.95511244650824,
  "displayed_fraction_of_eligible_ci95": {
    "high": 0.964750248657892,
    "low": 0.9444780386208181,
    "valid_replicates": 2000
  },
  "displayed_fraction_of_total": 0.3855058616000882,
  "displayed_fraction_of_total_ci95": {
    "high": 0.538215733212834,
    "low": 0.22484361182078855,
    "valid_replicates": 2000
  },
  "eligible_fraction": 0.40362353459997796,
  "eligible_fraction_ci95": {
    "high": 0.561714660612223,
    "low": 0.2345539622234536,
    "valid_replicates": 2000
  },
  "n_epochs": 27211,
  "n_subjects": 31
}
```

### Primary HMM before abstention

```json
{
  "counts": [
    [
      478,
      137,
      84,
      152
    ],
    [
      645,
      3059,
      1580,
      1237
    ],
    [
      102,
      193,
      1106,
      41
    ],
    [
      195,
      357,
      85,
      1532
    ]
  ],
  "counts_3class": [
    [
      478,
      221,
      152
    ],
    [
      747,
      5938,
      1278
    ],
    [
      195,
      442,
      1532
    ]
  ],
  "per_subject": [
    {
      "accuracy": 0.49616648411829134,
      "accuracy_3class": 0.6911281489594743,
      "deep.ppv": 0.0,
      "deep.sensitivity": null,
      "deep.specificity": 0.8028477546549836,
      "kappa_3class": 0.30018537343778035,
      "kappa_4class": 0.13932528085973203,
      "light.ppv": 0.7339246119733924,
      "light.sensitivity": 0.4962518740629685,
      "light.specificity": 0.5121951219512195,
      "macro_f1": 0.39483889616756956,
      "rem.ppv": 0.3760330578512397,
      "rem.sensitivity": 0.5260115606936416,
      "rem.specificity": 0.7959459459459459,
      "wake.ppv": 0.775,
      "wake.sensitivity": 0.4246575342465753,
      "wake.specificity": 0.9892857142857143
    },
    {
      "accuracy": 0.6161087866108786,
      "accuracy_3class": 0.7416317991631799,
      "deep.ppv": 0.4805194805194805,
      "deep.sensitivity": 0.7816901408450704,
      "deep.specificity": 0.8525798525798526,
      "kappa_3class": 0.46091538363194706,
      "kappa_4class": 0.4311304525474541,
      "light.ppv": 0.9055374592833876,
      "light.sensitivity": 0.4752136752136752,
      "light.specificity": 0.921832884097035,
      "macro_f1": 0.5673869076683569,
      "rem.ppv": 0.4973958333333333,
      "rem.sensitivity": 0.8681818181818182,
      "rem.specificity": 0.7377717391304348,
      "wake.ppv": 0.2647058823529412,
      "wake.sensitivity": 1.0,
      "wake.specificity": 0.9736008447729673
    },
    {
      "accuracy": 0.6712765957446809,
      "accuracy_3class": 0.8638297872340426,
      "deep.ppv": 0.36741214057507987,
      "deep.sensitivity": 0.9126984126984127,
      "deep.specificity": 0.7567567567567568,
      "kappa_3class": 0.7174353121315881,
      "kappa_4class": 0.5401509082676581,
      "light.ppv": 0.9198717948717948,
      "light.sensitivity": 0.5394736842105263,
      "light.specificity": 0.9387254901960784,
      "macro_f1": 0.6709043742552637,
      "rem.ppv": 0.7596153846153846,
      "rem.sensitivity": 0.9753086419753086,
      "rem.specificity": 0.9357326478149101,
      "wake.ppv": 0.6635514018691588,
      "wake.sensitivity": 0.5916666666666667,
      "wake.specificity": 0.9560975609756097
    },
    {
      "accuracy": 0.5801047120418849,
      "accuracy_3class": 0.6785340314136126,
      "deep.ppv": 0.4774193548387097,
      "deep.sensitivity": 0.8505747126436781,
      "deep.specificity": 0.9066820276497696,
      "kappa_3class": 0.41298428271098203,
      "kappa_4class": 0.37657908445659966,
      "light.ppv": 0.7852941176470588,
      "light.sensitivity": 0.48545454545454547,
      "light.specificity": 0.8197530864197531,
      "macro_f1": 0.5319943465501822,
      "rem.ppv": 0.5875,
      "rem.sensitivity": 0.6416382252559727,
      "rem.specificity": 0.8006042296072508,
      "wake.ppv": 0.17857142857142858,
      "wake.sensitivity": 1.0,
      "wake.specificity": 0.8763440860215054
    },
    {
      "accuracy": 0.459375,
      "accuracy_3class": 0.7541666666666667,
      "deep.ppv": 0.19135802469135801,
      "deep.sensitivity": 0.96875,
      "deep.specificity": 0.5451388888888888,
      "kappa_3class": 0.4012764101954256,
      "kappa_4class": 0.2819683612985789,
      "light.ppv": 0.8841698841698842,
      "light.sensitivity": 0.38294314381270905,
      "light.specificity": 0.9171270718232044,
      "macro_f1": 0.4623765770916085,
      "rem.ppv": 0.9701492537313433,
      "rem.sensitivity": 0.3987730061349693,
      "rem.specificity": 0.9974905897114178,
      "wake.ppv": 0.36486486486486486,
      "wake.sensitivity": 0.5242718446601942,
      "wake.specificity": 0.8903150525087514
    },
    {
      "accuracy": 0.5540816326530612,
      "accuracy_3class": 0.8153061224489796,
      "deep.ppv": 0.08812260536398467,
      "deep.sensitivity": 0.41818181818181815,
      "deep.specificity": 0.7427027027027027,
      "kappa_3class": 0.664942076044435,
      "kappa_4class": 0.37627618268090846,
      "light.ppv": 0.7740585774058577,
      "light.sensitivity": 0.3351449275362319,
      "light.specificity": 0.8738317757009346,
      "macro_f1": 0.5548669713043379,
      "rem.ppv": 0.6799007444168734,
      "rem.sensitivity": 0.9042904290429042,
      "rem.specificity": 0.8094534711964549,
      "wake.ppv": 0.7922077922077922,
      "wake.sensitivity": 0.8714285714285714,
      "wake.specificity": 0.9824175824175824
    },
    {
      "accuracy": 0.25274725274725274,
      "accuracy_3class": 0.45054945054945056,
      "deep.ppv": 0.3932038834951456,
      "deep.sensitivity": 0.5192307692307693,
      "deep.specificity": 0.6794871794871795,
      "kappa_3class": 0.1655799168636401,
      "kappa_4class": 0.0667526874512991,
      "light.ppv": 0.3333333333333333,
      "light.sensitivity": 0.01507537688442211,
      "light.specificity": 0.9827089337175793,
      "macro_f1": 0.1852664620884478,
      "rem.ppv": null,
      "rem.sensitivity": 0.0,
      "rem.specificity": 1.0,
      "wake.ppv": 0.16314199395770393,
      "wake.sensitivity": 0.7012987012987013,
      "wake.specificity": 0.4093816631130064
    },
    {
      "accuracy": 0.5373134328358209,
      "accuracy_3class": 0.6300639658848614,
      "deep.ppv": 0.6047904191616766,
      "deep.sensitivity": 0.7829457364341085,
      "deep.specificity": 0.9184177997527813,
      "kappa_3class": 0.3393950587466435,
      "kappa_4class": 0.3496226427151831,
      "light.ppv": 0.8705035971223022,
      "light.sensitivity": 0.41509433962264153,
      "light.specificity": 0.8985915492957747,
      "macro_f1": 0.524550680219005,
      "rem.ppv": 0.30151843817787416,
      "rem.sensitivity": 0.9455782312925171,
      "rem.specificity": 0.5929203539823009,
      "wake.ppv": 0.6875,
      "wake.sensitivity": 0.27848101265822783,
      "wake.specificity": 0.9883585564610011
    },
    {
      "accuracy": 0.5252100840336135,
      "accuracy_3class": 0.6607142857142857,
      "deep.ppv": 0.5793357933579336,
      "deep.sensitivity": 0.8674033149171271,
      "deep.specificity": 0.8521400778210116,
      "kappa_3class": 0.28577666700733045,
      "kappa_4class": 0.33304814160389357,
      "light.ppv": 0.7586206896551724,
      "light.sensitivity": 0.41796200345423146,
      "light.specificity": 0.7935656836461126,
      "macro_f1": 0.4996850191447699,
      "rem.ppv": 0.6262626262626263,
      "rem.sensitivity": 0.4397163120567376,
      "rem.specificity": 0.9543773119605425,
      "wake.ppv": 0.1482889733840304,
      "wake.sensitivity": 0.7647058823529411,
      "wake.specificity": 0.7513873473917869
    },
    {
      "accuracy": 0.6561844863731656,
      "accuracy_3class": 0.7547169811320755,
      "deep.ppv": 0.6714285714285714,
      "deep.sensitivity": 0.8245614035087719,
      "deep.specificity": 0.9118773946360154,
      "kappa_3class": 0.5134679217402487,
      "kappa_4class": 0.5076415692556059,
      "light.ppv": 0.8895705521472392,
      "light.sensitivity": 0.5034722222222222,
      "light.specificity": 0.9047619047619048,
      "macro_f1": 0.6386142250758151,
      "rem.ppv": 0.5340501792114696,
      "rem.sensitivity": 0.9430379746835443,
      "rem.specificity": 0.8366834170854272,
      "wake.ppv": 0.33093525179856115,
      "wake.sensitivity": 0.9387755102040817,
      "wake.specificity": 0.8972375690607735
    },
    {
      "accuracy": 0.7138263665594855,
      "accuracy_3class": 0.8102893890675241,
      "deep.ppv": 0.6230366492146597,
      "deep.sensitivity": 0.8380281690140845,
      "deep.specificity": 0.9089759797724399,
      "kappa_3class": 0.5859789255172726,
      "kappa_4class": 0.5560080631506529,
      "light.ppv": 0.7270916334661355,
      "light.sensitivity": 0.7668067226890757,
      "light.specificity": 0.700218818380744,
      "macro_f1": 0.690964061229846,
      "rem.ppv": 0.7215909090909091,
      "rem.sensitivity": 0.6135265700483091,
      "rem.specificity": 0.9325068870523416,
      "wake.ppv": 0.859375,
      "wake.sensitivity": 0.5092592592592593,
      "wake.specificity": 0.9890909090909091
    },
    {
      "accuracy": 0.5543933054393305,
      "accuracy_3class": 0.7144351464435147,
      "deep.ppv": 0.4945652173913043,
      "deep.sensitivity": 0.5796178343949044,
      "deep.specificity": 0.8836045056320401,
      "kappa_3class": 0.3820853329671449,
      "kappa_4class": 0.32193275869819665,
      "light.ppv": 0.8415841584158416,
      "light.sensitivity": 0.5448717948717948,
      "light.specificity": 0.8072289156626506,
      "macro_f1": 0.447523362586662,
      "rem.ppv": 0.2724458204334365,
      "rem.sensitivity": 1.0,
      "rem.specificity": 0.7292626728110599,
      "wake.ppv": 0.24444444444444444,
      "wake.sensitivity": 0.12643678160919541,
      "wake.specificity": 0.9608745684695051
    }
  ],
  "pooled": {
    "accuracy": 0.5622325412000364,
    "accuracy_3class": 0.7236638441227351,
    "ci95": {
      "accuracy": {
        "high": 0.6125604298358145,
        "low": 0.503862285360966,
        "valid_replicates": 2000
      },
      "accuracy_3class": {
        "high": 0.7687020958410721,
        "low": 0.6717617707047854,
        "valid_replicates": 2000
      },
      "kappa_3class": {
        "high": 0.5324102274959185,
        "low": 0.363045722053846,
        "valid_replicates": 2000
      },
      "kappa_4class": {
        "high": 0.43546927763461646,
        "low": 0.312972700312577,
        "valid_replicates": 2000
      },
      "macro_f1": {
        "high": 0.5861669747712205,
        "low": 0.4776833283680292,
        "valid_replicates": 2000
      }
    },
    "denominators": {
      "accuracy": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "accuracy_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10070,
        "n_subjects": 11
      },
      "deep.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_4class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "macro_f1": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10437,
        "n_subjects": 11
      },
      "rem.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      }
    },
    "kappa_3class": 0.44839210063000984,
    "kappa_4class": 0.37469428634882124,
    "macro_f1": 0.532195494018929,
    "stages": {
      "deep": {
        "ci95": {
          "ppv": {
            "high": 0.5203243718178011,
            "low": 0.2754769763035881,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8503445271072071,
            "low": 0.6695534510470341,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8722229383820164,
            "low": 0.7478922825416962,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.3873905429071804,
        "predicted_epochs": 2855,
        "reference_epochs": 1442,
        "sensitivity": 0.7669902912621359,
        "specificity": 0.8166858819830206
      },
      "light": {
        "ci95": {
          "ppv": {
            "high": 0.8611691912631289,
            "low": 0.7765996721949298,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.5330293199206189,
            "low": 0.4030586750601521,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8984329215443314,
            "low": 0.7821750032940578,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.8166043780032034,
        "predicted_epochs": 3746,
        "reference_epochs": 6521,
        "sensitivity": 0.4690998313142156,
        "specificity": 0.846033168982519
      },
      "rem": {
        "ci95": {
          "ppv": {
            "high": 0.6314513539432992,
            "low": 0.41046038024478476,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8269523338911162,
            "low": 0.5575971588599006,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9051973686664111,
            "low": 0.7659199652679233,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.5172180958811614,
        "predicted_epochs": 2962,
        "reference_epochs": 2169,
        "sensitivity": 0.7063162747810051,
        "specificity": 0.8377581120943953
      },
      "wake": {
        "ci95": {
          "ppv": {
            "high": 0.523802247034495,
            "low": 0.22672192727757087,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.6991109536246655,
            "low": 0.42678003191246866,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9600796260801321,
            "low": 0.8339676866347523,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.33661971830985915,
        "predicted_epochs": 1420,
        "reference_epochs": 851,
        "sensitivity": 0.5616921269095182,
        "specificity": 0.9070272404263718
      }
    }
  },
  "row_percentages": [
    [
      56.169212690951824,
      16.09870740305523,
      9.870740305522915,
      17.861339600470036
    ],
    [
      9.89112099371262,
      46.90998313142156,
      24.2294126667689,
      18.969483208096918
    ],
    [
      7.0735090152565885,
      13.384188626907074,
      76.69902912621359,
      2.8432732316227463
    ],
    [
      8.990318118948824,
      16.459197786998615,
      3.9188566159520515,
      70.63162747810051
    ]
  ],
  "row_percentages_3class": [
    [
      56.169212690951824,
      25.969447708578144,
      17.861339600470036
    ],
    [
      9.38088660052744,
      74.56988572146176,
      16.0492276780108
    ],
    [
      8.990318118948824,
      20.378054402950667,
      70.63162747810051
    ]
  ],
  "subject_mean": {
    "accuracy": 0.5513990115964555,
    "accuracy_3class": 0.713780481223139,
    "ci95": {
      "accuracy": {
        "high": 0.6092422553918734,
        "low": 0.4773983065246153,
        "valid_replicates": 2000
      },
      "accuracy_3class": {
        "high": 0.7652854449027667,
        "low": 0.6482968272363997,
        "valid_replicates": 2000
      },
      "kappa_3class": {
        "high": 0.5240843051372504,
        "low": 0.34725550049992393,
        "valid_replicates": 2000
      },
      "kappa_4class": {
        "high": 0.4333465012165193,
        "low": 0.2718764195457269,
        "valid_replicates": 2000
      },
      "macro_f1": {
        "high": 0.579820124953226,
        "low": 0.43266112866909484,
        "valid_replicates": 2000
      }
    },
    "denominators": {
      "accuracy": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "accuracy_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10070,
        "n_subjects": 11
      },
      "deep.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_4class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "macro_f1": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10437,
        "n_subjects": 11
      },
      "rem.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      }
    },
    "kappa_3class": 0.4358352217495365,
    "kappa_4class": 0.3567030110821469,
    "macro_f1": 0.5140809902818221,
    "stages": {
      "deep": {
        "ci95": {
          "ppv": {
            "high": 0.5307540036369596,
            "low": 0.29274727063025496,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8523710661032391,
            "low": 0.6553087188057102,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8689515805681184,
            "low": 0.7480910080792464,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.41426601166982535,
        "predicted_epochs": 2855,
        "reference_epochs": 1442,
        "sensitivity": 0.7585165738062496,
        "specificity": 0.8134342433612017
      },
      "light": {
        "ci95": {
          "ppv": {
            "high": 0.8535663992830744,
            "low": 0.6868144612927681,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.5360793092197197,
            "low": 0.34219889772681406,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8991312993601563,
            "low": 0.7634971582275285,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.7852967007909499,
        "predicted_epochs": 3746,
        "reference_epochs": 6521,
        "sensitivity": 0.44814702583625365,
        "specificity": 0.8392117696377491
      },
      "rem": {
        "ci95": {
          "ppv": {
            "high": 0.696404039538739,
            "low": 0.45382020806898826,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8337107032813608,
            "low": 0.5082568223566695,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9102359030095147,
            "low": 0.774170304145213,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.5751329315567717,
        "predicted_epochs": 2962,
        "reference_epochs": 2169,
        "sensitivity": 0.6880052307804769,
        "specificity": 0.8435624388581738
      },
      "wake": {
        "ci95": {
          "ppv": {
            "high": 0.6056207776196879,
            "low": 0.3127879450220885,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.7915533000053235,
            "low": 0.48487463577781315,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9607348182233937,
            "low": 0.7842987116040772,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.4560489194542438,
        "predicted_epochs": 1420,
        "reference_epochs": 851,
        "sensitivity": 0.6442484803653679,
        "specificity": 0.8886992878807592
      }
    }
  }
}
```

### Unsmoothed argmax comparison

```json
{
  "counts": [
    [
      504,
      107,
      106,
      134
    ],
    [
      812,
      2773,
      1789,
      1147
    ],
    [
      124,
      206,
      1077,
      35
    ],
    [
      277,
      359,
      114,
      1419
    ]
  ],
  "counts_3class": [
    [
      504,
      213,
      134
    ],
    [
      936,
      5845,
      1182
    ],
    [
      277,
      473,
      1419
    ]
  ],
  "per_subject": [
    {
      "accuracy": 0.42606790799561883,
      "accuracy_3class": 0.6856516976998904,
      "deep.ppv": 0.0,
      "deep.sensitivity": null,
      "deep.specificity": 0.7360350492880613,
      "kappa_3class": 0.27395525655163994,
      "kappa_4class": 0.08288523509102863,
      "light.ppv": 0.6847290640394089,
      "light.sensitivity": 0.41679160419790107,
      "light.specificity": 0.4796747967479675,
      "macro_f1": 0.36760554745291885,
      "rem.ppv": 0.3548387096774194,
      "rem.sensitivity": 0.44508670520231214,
      "rem.specificity": 0.8108108108108109,
      "wake.ppv": 0.6938775510204082,
      "wake.sensitivity": 0.4657534246575342,
      "wake.specificity": 0.9821428571428571
    },
    {
      "accuracy": 0.5784518828451883,
      "accuracy_3class": 0.7311715481171548,
      "deep.ppv": 0.43137254901960786,
      "deep.sensitivity": 0.7746478873239436,
      "deep.specificity": 0.8218673218673219,
      "kappa_3class": 0.42977696288903844,
      "kappa_4class": 0.38404917783799786,
      "light.ppv": 0.86875,
      "light.sensitivity": 0.4752136752136752,
      "light.specificity": 0.8867924528301887,
      "macro_f1": 0.490392320389092,
      "rem.ppv": 0.5342465753424658,
      "rem.sensitivity": 0.7090909090909091,
      "rem.specificity": 0.8152173913043478,
      "wake.ppv": 0.10112359550561797,
      "wake.sensitivity": 1.0,
      "wake.specificity": 0.9155227032734953
    },
    {
      "accuracy": 0.648936170212766,
      "accuracy_3class": 0.8691489361702127,
      "deep.ppv": 0.3373860182370821,
      "deep.sensitivity": 0.8809523809523809,
      "deep.specificity": 0.7321867321867321,
      "kappa_3class": 0.7344596177431133,
      "kappa_4class": 0.5194199575503122,
      "light.ppv": 0.9280575539568345,
      "light.sensitivity": 0.4849624060150376,
      "light.specificity": 0.9509803921568627,
      "macro_f1": 0.664384765639246,
      "rem.ppv": 0.7523809523809524,
      "rem.sensitivity": 0.9753086419753086,
      "rem.specificity": 0.9331619537275064,
      "wake.ppv": 0.6747967479674797,
      "wake.sensitivity": 0.6916666666666667,
      "wake.specificity": 0.9512195121951219
    },
    {
      "accuracy": 0.5267015706806283,
      "accuracy_3class": 0.643979057591623,
      "deep.ppv": 0.4228571428571429,
      "deep.sensitivity": 0.8505747126436781,
      "deep.specificity": 0.8836405529953917,
      "kappa_3class": 0.3758337914781224,
      "kappa_4class": 0.3260325133182196,
      "light.ppv": 0.782608695652174,
      "light.sensitivity": 0.3927272727272727,
      "light.specificity": 0.8518518518518519,
      "macro_f1": 0.48697502258631165,
      "rem.ppv": 0.5481049562682215,
      "rem.sensitivity": 0.6416382252559727,
      "rem.specificity": 0.7658610271903323,
      "wake.ppv": 0.15527950310559005,
      "wake.sensitivity": 1.0,
      "wake.specificity": 0.853763440860215
    },
    {
      "accuracy": 0.4239583333333333,
      "accuracy_3class": 0.7645833333333333,
      "deep.ppv": 0.17953667953667954,
      "deep.sensitivity": 0.96875,
      "deep.specificity": 0.5081018518518519,
      "kappa_3class": 0.4307304785894206,
      "kappa_4class": 0.2545872203719201,
      "light.ppv": 0.8468468468468469,
      "light.sensitivity": 0.31438127090301005,
      "light.specificity": 0.9060773480662984,
      "macro_f1": 0.45089818089540024,
      "rem.ppv": 0.971830985915493,
      "rem.sensitivity": 0.4233128834355828,
      "rem.specificity": 0.9974905897114178,
      "wake.ppv": 0.3825503355704698,
      "wake.sensitivity": 0.5533980582524272,
      "wake.specificity": 0.8926487747957993
    },
    {
      "accuracy": 0.5193877551020408,
      "accuracy_3class": 0.7887755102040817,
      "deep.ppv": 0.09124087591240876,
      "deep.sensitivity": 0.45454545454545453,
      "deep.specificity": 0.7308108108108108,
      "kappa_3class": 0.6200547274024713,
      "kappa_4class": 0.33843289518379494,
      "light.ppv": 0.75,
      "light.sensitivity": 0.30978260869565216,
      "light.specificity": 0.866822429906542,
      "macro_f1": 0.5150588535586688,
      "rem.ppv": 0.662269129287599,
      "rem.sensitivity": 0.8283828382838284,
      "rem.specificity": 0.810930576070901,
      "wake.ppv": 0.6262626262626263,
      "wake.sensitivity": 0.8857142857142857,
      "wake.specificity": 0.9593406593406594
    },
    {
      "accuracy": 0.2326007326007326,
      "accuracy_3class": 0.4010989010989011,
      "deep.ppv": 0.36507936507936506,
      "deep.sensitivity": 0.4423076923076923,
      "deep.specificity": 0.6923076923076923,
      "kappa_3class": 0.11674961165913071,
      "kappa_4class": 0.048887262870375384,
      "light.ppv": 0.4,
      "light.sensitivity": 0.010050251256281407,
      "light.specificity": 0.9913544668587896,
      "macro_f1": 0.170170026052379,
      "rem.ppv": null,
      "rem.sensitivity": 0.0,
      "rem.specificity": 1.0,
      "wake.ppv": 0.1590909090909091,
      "wake.sensitivity": 0.7272727272727273,
      "wake.specificity": 0.36886993603411516
    },
    {
      "accuracy": 0.5405117270788913,
      "accuracy_3class": 0.6652452025586354,
      "deep.ppv": 0.5128205128205128,
      "deep.sensitivity": 0.7751937984496124,
      "deep.specificity": 0.8825710754017305,
      "kappa_3class": 0.38629321787036675,
      "kappa_4class": 0.3574852355009123,
      "light.ppv": 0.8695652173913043,
      "light.sensitivity": 0.411663807890223,
      "light.specificity": 0.8985915492957747,
      "macro_f1": 0.5309673790260288,
      "rem.ppv": 0.3316953316953317,
      "rem.sensitivity": 0.9183673469387755,
      "rem.specificity": 0.6561314791403287,
      "wake.ppv": 0.5333333333333333,
      "wake.sensitivity": 0.4050632911392405,
      "wake.specificity": 0.9674039580908033
    },
    {
      "accuracy": 0.47794117647058826,
      "accuracy_3class": 0.6228991596638656,
      "deep.ppv": 0.5182481751824818,
      "deep.sensitivity": 0.7845303867403315,
      "deep.specificity": 0.8287937743190662,
      "kappa_3class": 0.2365080712540044,
      "kappa_4class": 0.2821754539275658,
      "light.ppv": 0.75,
      "light.sensitivity": 0.37823834196891193,
      "light.specificity": 0.8042895442359249,
      "macro_f1": 0.4580491511932172,
      "rem.ppv": 0.6224489795918368,
      "rem.sensitivity": 0.4326241134751773,
      "rem.specificity": 0.9543773119605425,
      "wake.ppv": 0.11458333333333333,
      "wake.sensitivity": 0.6470588235294118,
      "wake.specificity": 0.7169811320754716
    },
    {
      "accuracy": 0.6016771488469602,
      "accuracy_3class": 0.7012578616352201,
      "deep.ppv": 0.6747572815533981,
      "deep.sensitivity": 0.8128654970760234,
      "deep.specificity": 0.9144316730523627,
      "kappa_3class": 0.4231405730192137,
      "kappa_4class": 0.4370982267631441,
      "light.ppv": 0.8481012658227848,
      "light.sensitivity": 0.4652777777777778,
      "light.specificity": 0.873015873015873,
      "macro_f1": 0.5777953392759076,
      "rem.ppv": 0.49606299212598426,
      "rem.sensitivity": 0.7974683544303798,
      "rem.specificity": 0.8391959798994975,
      "wake.ppv": 0.2303370786516854,
      "wake.sensitivity": 0.8367346938775511,
      "wake.specificity": 0.8486187845303867
    },
    {
      "accuracy": 0.6688102893890675,
      "accuracy_3class": 0.7813504823151125,
      "deep.ppv": 0.5308056872037915,
      "deep.sensitivity": 0.7887323943661971,
      "deep.specificity": 0.8748419721871049,
      "kappa_3class": 0.5450412334169952,
      "kappa_4class": 0.5045030025746174,
      "light.ppv": 0.7432432432432432,
      "light.sensitivity": 0.6932773109243697,
      "light.specificity": 0.75054704595186,
      "macro_f1": 0.6377324759311566,
      "rem.ppv": 0.7085714285714285,
      "rem.sensitivity": 0.5990338164251208,
      "rem.specificity": 0.9297520661157025,
      "wake.ppv": 0.5631067961165048,
      "wake.sensitivity": 0.5370370370370371,
      "wake.specificity": 0.9454545454545454
    },
    {
      "accuracy": 0.5387029288702929,
      "accuracy_3class": 0.700836820083682,
      "deep.ppv": 0.4657534246575342,
      "deep.sensitivity": 0.6496815286624203,
      "deep.specificity": 0.853566958698373,
      "kappa_3class": 0.33858595339408437,
      "kappa_4class": 0.3088714793667655,
      "light.ppv": 0.8507853403141361,
      "light.sensitivity": 0.5208333333333334,
      "light.specificity": 0.8283132530120482,
      "macro_f1": 0.441063983042883,
      "rem.ppv": 0.2560553633217993,
      "rem.sensitivity": 0.8409090909090909,
      "rem.specificity": 0.7523041474654378,
      "wake.ppv": 0.21212121212121213,
      "wake.sensitivity": 0.16091954022988506,
      "wake.specificity": 0.9401611047180668
    }
  ],
  "pooled": {
    "accuracy": 0.5256305198943823,
    "accuracy_3class": 0.7072748793590093,
    "ci95": {
      "accuracy": {
        "high": 0.5745440464706636,
        "low": 0.4700605348581357,
        "valid_replicates": 2000
      },
      "accuracy_3class": {
        "high": 0.7551563922579442,
        "low": 0.6521872092688691,
        "valid_replicates": 2000
      },
      "kappa_3class": {
        "high": 0.509390190102065,
        "low": 0.3373513162282237,
        "valid_replicates": 2000
      },
      "kappa_4class": {
        "high": 0.39788050228523475,
        "low": 0.274858956438112,
        "valid_replicates": 2000
      },
      "macro_f1": {
        "high": 0.5532486125127855,
        "low": 0.4497066659894217,
        "valid_replicates": 2000
      }
    },
    "denominators": {
      "accuracy": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "accuracy_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10070,
        "n_subjects": 11
      },
      "deep.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_4class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "macro_f1": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10437,
        "n_subjects": 11
      },
      "rem.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      }
    },
    "kappa_3class": 0.42328380917861225,
    "kappa_4class": 0.3370861598472163,
    "macro_f1": 0.50085835185818,
    "stages": {
      "deep": {
        "ci95": {
          "ppv": {
            "high": 0.47216942978081583,
            "low": 0.24539694726638347,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8233918962657281,
            "low": 0.6518870670797905,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8473715293254678,
            "low": 0.7193483815205202,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.34899546338302007,
        "predicted_epochs": 3086,
        "reference_epochs": 1442,
        "sensitivity": 0.746879334257975,
        "specificity": 0.789435069699193
      },
      "light": {
        "ci95": {
          "ppv": {
            "high": 0.8490412685471738,
            "low": 0.7615086328183829,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.48609168723944113,
            "low": 0.362776583431086,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8984382164428076,
            "low": 0.7874145382984303,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.8049346879535558,
        "predicted_epochs": 3445,
        "reference_epochs": 6521,
        "sensitivity": 0.4252415273731023,
        "specificity": 0.8493948901837741
      },
      "rem": {
        "ci95": {
          "ppv": {
            "high": 0.62453107968773,
            "low": 0.4149455154462944,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.7644188492363186,
            "low": 0.519276240436998,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9091696068601477,
            "low": 0.7899599457450962,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.5188299817184644,
        "predicted_epochs": 2735,
        "reference_epochs": 2169,
        "sensitivity": 0.6542185338865837,
        "specificity": 0.8506920807805763
      },
      "wake": {
        "ci95": {
          "ppv": {
            "high": 0.44799682304679056,
            "low": 0.1979633104764954,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.7108680004208834,
            "low": 0.4639726136383727,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9347829306099036,
            "low": 0.8049152209314723,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.29353523587652885,
        "predicted_epochs": 1717,
        "reference_epochs": 851,
        "sensitivity": 0.5922444183313749,
        "specificity": 0.8802803000394789
      }
    }
  },
  "row_percentages": [
    [
      59.22444183313748,
      12.573443008225617,
      12.45593419506463,
      15.746180963572268
    ],
    [
      12.452077902162245,
      42.52415273731023,
      27.43444257015795,
      17.589326790369576
    ],
    [
      8.599167822468793,
      14.285714285714286,
      74.68793342579751,
      2.4271844660194173
    ],
    [
      12.77086214845551,
      16.551406177962196,
      5.255878284923928,
      65.42185338865836
    ]
  ],
  "row_percentages_3class": [
    [
      59.22444183313748,
      25.029377203290245,
      15.746180963572268
    ],
    [
      11.754363933191009,
      73.40198417681778,
      14.843651889991209
    ],
    [
      12.77086214845551,
      21.807284462886123,
      65.42185338865836
    ]
  ],
  "subject_mean": {
    "accuracy": 0.5153123019521758,
    "accuracy_3class": 0.6963332092059761,
    "ci95": {
      "accuracy": {
        "high": 0.5712191701676472,
        "low": 0.4446327330941233,
        "valid_replicates": 2000
      },
      "accuracy_3class": {
        "high": 0.7518624199890583,
        "low": 0.6258855462600439,
        "valid_replicates": 2000
      },
      "kappa_3class": {
        "high": 0.49947567326611164,
        "low": 0.3166637755173457,
        "valid_replicates": 2000
      },
      "kappa_4class": {
        "high": 0.3934465852154801,
        "low": 0.23956070898416024,
        "valid_replicates": 2000
      },
      "macro_f1": {
        "high": 0.5459255770075195,
        "low": 0.40551287286860926,
        "valid_replicates": 2000
      }
    },
    "denominators": {
      "accuracy": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "accuracy_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "deep.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10070,
        "n_subjects": 11
      },
      "deep.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "kappa_4class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "light.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "macro_f1": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10437,
        "n_subjects": 11
      },
      "rem.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "rem.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      },
      "wake.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10983,
        "n_subjects": 12
      }
    },
    "kappa_3class": 0.4092607912723001,
    "kappa_4class": 0.32036897169638784,
    "macro_f1": 0.48259108708693416,
    "stages": {
      "deep": {
        "ci95": {
          "ppv": {
            "high": 0.48490292624781306,
            "low": 0.2670668229238026,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8334387515682717,
            "low": 0.6427764735562653,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8441424402979186,
            "low": 0.7214677855972428,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.377488142671667,
        "predicted_epochs": 3086,
        "reference_epochs": 1442,
        "sensitivity": 0.7438892484607031,
        "specificity": 0.7882629554138748
      },
      "light": {
        "ci95": {
          "ppv": {
            "high": 0.8405851700637029,
            "low": 0.6939949070812591,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.4862788754887531,
            "low": 0.30935392501198594,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9004836376292716,
            "low": 0.7631725608550439,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.7768906022722278,
        "predicted_epochs": 3445,
        "reference_epochs": 6521,
        "sensitivity": 0.4060999717419538,
        "specificity": 0.8406925836608318
      },
      "rem": {
        "ci95": {
          "ppv": {
            "high": 0.6903824582274364,
            "low": 0.4468122709659244,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.7639620872588331,
            "low": 0.46936618093143867,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9147541900186464,
            "low": 0.7956655468302732,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.567136854925321,
        "predicted_epochs": 2735,
        "reference_epochs": 2169,
        "sensitivity": 0.6342685771185381,
        "specificity": 0.855436111116402
      },
      "wake": {
        "ci95": {
          "ppv": {
            "high": 0.49742755925888776,
            "low": 0.2479133659593147,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.7860008889757772,
            "low": 0.5127358109463116,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9356305506905745,
            "low": 0.7542164664809298,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.37053858517326416,
        "predicted_epochs": 1717,
        "reference_epochs": 851,
        "sensitivity": 0.6592182123647305,
        "specificity": 0.8618439507092948
      }
    }
  }
}
```

### Displayed conditional agreement (coverage above)

```json
{
  "counts": [
    [
      465,
      123,
      81,
      151
    ],
    [
      618,
      2942,
      1498,
      1141
    ],
    [
      93,
      189,
      1074,
      33
    ],
    [
      178,
      335,
      85,
      1484
    ]
  ],
  "counts_3class": [
    [
      465,
      204,
      151
    ],
    [
      711,
      5703,
      1174
    ],
    [
      178,
      420,
      1484
    ]
  ],
  "per_subject": [
    {
      "accuracy": 0.4960182025028441,
      "accuracy_3class": 0.6928327645051194,
      "deep.ppv": 0.0,
      "deep.sensitivity": null,
      "deep.specificity": 0.800910125142207,
      "kappa_3class": 0.28655385642095504,
      "kappa_4class": 0.12633076286226477,
      "light.ppv": 0.7315436241610739,
      "light.sensitivity": 0.5061919504643962,
      "light.specificity": 0.48497854077253216,
      "macro_f1": 0.38760268868873404,
      "rem.ppv": 0.365296803652968,
      "rem.sensitivity": 0.49382716049382713,
      "rem.specificity": 0.806136680613668,
      "wake.ppv": 0.7631578947368421,
      "wake.sensitivity": 0.4084507042253521,
      "wake.specificity": 0.9888613861386139
    },
    {
      "accuracy": 0.637400228050171,
      "accuracy_3class": 0.7616875712656784,
      "deep.ppv": 0.502283105022831,
      "deep.sensitivity": 0.8270676691729323,
      "deep.specificity": 0.853494623655914,
      "kappa_3class": 0.49773932963588124,
      "kappa_4class": 0.46192270514623746,
      "light.ppv": 0.9024390243902439,
      "light.sensitivity": 0.4923954372623574,
      "light.specificity": 0.9202279202279202,
      "macro_f1": 0.5859386714075421,
      "rem.ppv": 0.5370919881305638,
      "rem.sensitivity": 0.8660287081339713,
      "rem.specificity": 0.7664670658682635,
      "wake.ppv": 0.2647058823529412,
      "wake.sensitivity": 1.0,
      "wake.specificity": 0.9711981566820277
    },
    {
      "accuracy": 0.6710526315789473,
      "accuracy_3class": 0.8651315789473685,
      "deep.ppv": 0.3639344262295082,
      "deep.sensitivity": 0.9173553719008265,
      "deep.specificity": 0.7547408343868521,
      "kappa_3class": 0.7238363934474661,
      "kappa_4class": 0.5423716056300335,
      "light.ppv": 0.918918918918919,
      "light.sensitivity": 0.5322896281800391,
      "light.specificity": 0.940149625935162,
      "macro_f1": 0.6725480913099652,
      "rem.ppv": 0.7707317073170732,
      "rem.sensitivity": 0.9753086419753086,
      "rem.specificity": 0.9373333333333334,
      "wake.ppv": 0.6698113207547169,
      "wake.sensitivity": 0.6016949152542372,
      "wake.specificity": 0.9559193954659949
    },
    {
      "accuracy": 0.5939597315436241,
      "accuracy_3class": 0.6845637583892618,
      "deep.ppv": 0.5174825174825175,
      "deep.sensitivity": 0.8604651162790697,
      "deep.specificity": 0.9146039603960396,
      "kappa_3class": 0.4299449182818846,
      "kappa_4class": 0.401423206604741,
      "light.ppv": 0.8110749185667753,
      "light.sensitivity": 0.48443579766536965,
      "light.specificity": 0.8473684210526315,
      "macro_f1": 0.5500889333174307,
      "rem.ppv": 0.5884244372990354,
      "rem.sensitivity": 0.6802973977695167,
      "rem.specificity": 0.7952,
      "wake.ppv": 0.18796992481203006,
      "wake.sensitivity": 1.0,
      "wake.specificity": 0.8757192174913694
    },
    {
      "accuracy": 0.4592274678111588,
      "accuracy_3class": 0.7532188841201717,
      "deep.ppv": 0.1957894736842105,
      "deep.sensitivity": 0.96875,
      "deep.specificity": 0.5430622009569378,
      "kappa_3class": 0.40501501618194835,
      "kappa_4class": 0.28495729332052616,
      "light.ppv": 0.8857142857142857,
      "light.sensitivity": 0.3773913043478261,
      "light.specificity": 0.9215686274509803,
      "macro_f1": 0.46447841078509533,
      "rem.ppv": 0.9696969696969697,
      "rem.sensitivity": 0.39751552795031053,
      "rem.specificity": 0.9974059662775616,
      "wake.ppv": 0.3698630136986301,
      "wake.sensitivity": 0.54,
      "wake.specificity": 0.8894230769230769
    },
    {
      "accuracy": 0.5630965005302226,
      "accuracy_3class": 0.8218451749734889,
      "deep.ppv": 0.06995884773662552,
      "deep.sensitivity": 0.3469387755102041,
      "deep.specificity": 0.7472035794183445,
      "kappa_3class": 0.679322468923889,
      "kappa_4class": 0.38615597789936523,
      "light.ppv": 0.7792207792207793,
      "light.sensitivity": 0.34285714285714286,
      "light.specificity": 0.8779904306220095,
      "macro_f1": 0.5554717326446188,
      "rem.ppv": 0.6946564885496184,
      "rem.sensitivity": 0.91,
      "rem.specificity": 0.8133748055987559,
      "wake.ppv": 0.8026315789473685,
      "wake.sensitivity": 0.8840579710144928,
      "wake.specificity": 0.982837528604119
    },
    {
      "accuracy": 0.24670433145009416,
      "accuracy_3class": 0.4369114877589454,
      "deep.ppv": 0.3865979381443299,
      "deep.sensitivity": 0.5033557046979866,
      "deep.specificity": 0.6884816753926701,
      "kappa_3class": 0.15819304896476769,
      "kappa_4class": 0.06327316348176601,
      "light.ppv": 0.3333333333333333,
      "light.sensitivity": 0.010416666666666666,
      "light.specificity": 0.9882005899705014,
      "macro_f1": 0.18071901745371133,
      "rem.ppv": null,
      "rem.sensitivity": 0.0,
      "rem.specificity": 1.0,
      "wake.ppv": 0.16314199395770393,
      "wake.sensitivity": 0.7105263157894737,
      "wake.specificity": 0.3912087912087912
    },
    {
      "accuracy": 0.5461624026696329,
      "accuracy_3class": 0.6407119021134594,
      "deep.ppv": 0.6097560975609756,
      "deep.sensitivity": 0.78125,
      "deep.specificity": 0.9169909208819714,
      "kappa_3class": 0.35538960505606376,
      "kappa_4class": 0.3618489386244656,
      "light.ppv": 0.8661710037174721,
      "light.sensitivity": 0.4251824817518248,
      "light.specificity": 0.8974358974358975,
      "macro_f1": 0.5305738938760833,
      "rem.ppv": 0.31336405529953915,
      "rem.sensitivity": 0.9444444444444444,
      "rem.specificity": 0.6052980132450331,
      "wake.ppv": 0.6875,
      "wake.sensitivity": 0.27848101265822783,
      "wake.specificity": 0.9878048780487805
    },
    {
      "accuracy": 0.5426966292134832,
      "accuracy_3class": 0.6775280898876405,
      "deep.ppv": 0.5843137254901961,
      "deep.sensitivity": 0.8713450292397661,
      "deep.specificity": 0.8525730180806675,
      "kappa_3class": 0.3000959035484314,
      "kappa_4class": 0.3509818676987028,
      "light.ppv": 0.780327868852459,
      "light.sensitivity": 0.43037974683544306,
      "light.specificity": 0.8011869436201781,
      "macro_f1": 0.5148061464508533,
      "rem.ppv": 0.6063829787234043,
      "rem.sensitivity": 0.4634146341463415,
      "rem.specificity": 0.9517601043024772,
      "wake.ppv": 0.1652542372881356,
      "wake.sensitivity": 0.9069767441860465,
      "wake.specificity": 0.7674144037780402
    },
    {
      "accuracy": 0.664079822616408,
      "accuracy_3class": 0.7638580931263859,
      "deep.ppv": 0.6813725490196079,
      "deep.sensitivity": 0.8475609756097561,
      "deep.specificity": 0.9119241192411924,
      "kappa_3class": 0.522013986849078,
      "kappa_4class": 0.5158792718332238,
      "light.ppv": 0.8938906752411575,
      "light.sensitivity": 0.5082266910420475,
      "light.specificity": 0.9070422535211268,
      "macro_f1": 0.6409067786895606,
      "rem.ppv": 0.5390334572490706,
      "rem.sensitivity": 0.9539473684210527,
      "rem.specificity": 0.8346666666666667,
      "wake.ppv": 0.3135593220338983,
      "wake.sensitivity": 0.9487179487179487,
      "wake.specificity": 0.9061413673232909
    },
    {
      "accuracy": 0.7147577092511013,
      "accuracy_3class": 0.8094713656387665,
      "deep.ppv": 0.6344086021505376,
      "deep.sensitivity": 0.8368794326241135,
      "deep.specificity": 0.9113428943937418,
      "kappa_3class": 0.5795317364083374,
      "kappa_4class": 0.5559030197280337,
      "light.ppv": 0.7267206477732794,
      "light.sensitivity": 0.7737068965517241,
      "light.specificity": 0.6959459459459459,
      "macro_f1": 0.6904499072365646,
      "rem.ppv": 0.7125748502994012,
      "rem.sensitivity": 0.601010101010101,
      "rem.specificity": 0.9323943661971831,
      "wake.ppv": 0.8688524590163934,
      "wake.sensitivity": 0.5047619047619047,
      "wake.specificity": 0.9900373599003736
    },
    {
      "accuracy": 0.5579631635969664,
      "accuracy_3class": 0.7172264355362947,
      "deep.ppv": 0.5028571428571429,
      "deep.sensitivity": 0.5827814569536424,
      "deep.specificity": 0.8873056994818653,
      "kappa_3class": 0.3926789608359699,
      "kappa_4class": 0.32795579952744325,
      "light.ppv": 0.8388746803069054,
      "light.sensitivity": 0.5484949832775919,
      "light.specificity": 0.8061538461538461,
      "macro_f1": 0.45288178509834104,
      "rem.ppv": 0.2802547770700637,
      "rem.sensitivity": 1.0,
      "rem.specificity": 0.7293413173652694,
      "wake.ppv": 0.2558139534883721,
      "wake.sensitivity": 0.12790697674418605,
      "wake.specificity": 0.961768219832736
    }
  ],
  "pooled": {
    "accuracy": 0.5686367969494757,
    "accuracy_3class": 0.7294566253574833,
    "ci95": {
      "accuracy": {
        "high": 0.619700661698751,
        "low": 0.5075412792432404,
        "valid_replicates": 2000
      },
      "accuracy_3class": {
        "high": 0.7742357766508061,
        "low": 0.6752180654624301,
        "valid_replicates": 2000
      },
      "kappa_3class": {
        "high": 0.5459153143991722,
        "low": 0.37118251659697965,
        "valid_replicates": 2000
      },
      "kappa_4class": {
        "high": 0.44638763742406956,
        "low": 0.3189653510811763,
        "valid_replicates": 2000
      },
      "macro_f1": {
        "high": 0.5938064392280823,
        "low": 0.48217223089807887,
        "valid_replicates": 2000
      }
    },
    "denominators": {
      "accuracy": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "accuracy_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "deep.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "deep.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 9611,
        "n_subjects": 11
      },
      "deep.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "kappa_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "kappa_4class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "light.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "light.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "light.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "macro_f1": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "rem.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 9959,
        "n_subjects": 11
      },
      "rem.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "rem.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "wake.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "wake.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "wake.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      }
    },
    "kappa_3class": 0.4594256856171697,
    "kappa_4class": 0.38378380455486094,
    "macro_f1": 0.5390577343905164,
    "stages": {
      "deep": {
        "ci95": {
          "ppv": {
            "high": 0.5304000105650128,
            "low": 0.2777286453839517,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8595862145037015,
            "low": 0.669544628196106,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8738588285623251,
            "low": 0.7470217521789603,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.3922571219868517,
        "predicted_epochs": 2738,
        "reference_epochs": 1389,
        "sensitivity": 0.7732181425485961,
        "specificity": 0.8171629491264696
      },
      "light": {
        "ci95": {
          "ppv": {
            "high": 0.8646690365626125,
            "low": 0.7796610169491526,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.5401446490657541,
            "low": 0.40709739584775717,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9026461688152636,
            "low": 0.7829148137901232,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.8197269434382837,
        "predicted_epochs": 3589,
        "reference_epochs": 6199,
        "sensitivity": 0.4745926762381029,
        "specificity": 0.8492192962013516
      },
      "rem": {
        "ci95": {
          "ppv": {
            "high": 0.640333461700042,
            "low": 0.418516295025729,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8300630130437484,
            "low": 0.558148856168866,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9086740361130629,
            "low": 0.7728470972079938,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.5283018867924528,
        "predicted_epochs": 2809,
        "reference_epochs": 2082,
        "sensitivity": 0.712776176753122,
        "specificity": 0.8424119885823026
      },
      "wake": {
        "ci95": {
          "ppv": {
            "high": 0.5303819444444438,
            "low": 0.2330012977025858,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.709914341018085,
            "low": 0.42554518079252784,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.960097586344191,
            "low": 0.8342194573436416,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.3434268833087149,
        "predicted_epochs": 1354,
        "reference_epochs": 820,
        "sensitivity": 0.5670731707317073,
        "specificity": 0.908066184074457
      }
    }
  },
  "row_percentages": [
    [
      56.707317073170735,
      15.0,
      9.878048780487806,
      18.414634146341463
    ],
    [
      9.969349895144378,
      47.45926762381029,
      24.165187933537666,
      18.406194547507663
    ],
    [
      6.695464362850972,
      13.606911447084233,
      77.32181425485962,
      2.375809935205184
    ],
    [
      8.549471661863592,
      16.090297790585975,
      4.082612872238233,
      71.2776176753122
    ]
  ],
  "row_percentages_3class": [
    [
      56.707317073170735,
      24.878048780487806,
      18.414634146341463
    ],
    [
      9.37005798629415,
      75.15814443858724,
      15.47179757511861
    ],
    [
      8.549471661863592,
      20.172910662824208,
      71.2776176753122
    ]
  ],
  "subject_mean": {
    "accuracy": 0.5577599017345545,
    "accuracy_3class": 0.7187489255218816,
    "ci95": {
      "accuracy": {
        "high": 0.6170900341489667,
        "low": 0.4819943853974983,
        "valid_replicates": 2000
      },
      "accuracy_3class": {
        "high": 0.7696471038473773,
        "low": 0.6509995362162481,
        "valid_replicates": 2000
      },
      "kappa_3class": {
        "high": 0.5339993850274063,
        "low": 0.3540996590654651,
        "valid_replicates": 2000
      },
      "kappa_4class": {
        "high": 0.44292756800660854,
        "low": 0.2778387692925404,
        "valid_replicates": 2000
      },
      "macro_f1": {
        "high": 0.5854725179372183,
        "low": 0.4358342659628125,
        "valid_replicates": 2000
      }
    },
    "denominators": {
      "accuracy": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "accuracy_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "deep.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "deep.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 9611,
        "n_subjects": 11
      },
      "deep.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "kappa_3class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "kappa_4class": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "light.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "light.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "light.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "macro_f1": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "rem.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 9959,
        "n_subjects": 11
      },
      "rem.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "rem.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "wake.ppv": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "wake.sensitivity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      },
      "wake.specificity": {
        "invalid_bootstrap_replicates": 0,
        "n_epochs": 10490,
        "n_subjects": 12
      }
    },
    "kappa_3class": 0.444192935379556,
    "kappa_4class": 0.3649169676964003,
    "macro_f1": 0.5188721714132083,
    "stages": {
      "deep": {
        "ci95": {
          "ppv": {
            "high": 0.5395104175156272,
            "low": 0.2969537524560941,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8614061469583991,
            "low": 0.6449575539767486,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.8708687426309752,
            "low": 0.7487809611307881,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.42072953544820696,
        "predicted_epochs": 2738,
        "reference_epochs": 1389,
        "sensitivity": 0.7585226847262088,
        "specificity": 0.8152194709523669
      },
      "light": {
        "ci95": {
          "ppv": {
            "high": 0.8571175553311948,
            "low": 0.6909655966712976,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.5397170256603532,
            "low": 0.34583946828933054,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9031336124948744,
            "low": 0.7600601748616845,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.7890191466830568,
        "predicted_epochs": 3589,
        "reference_epochs": 6199,
        "sensitivity": 0.4526640605752024,
        "specificity": 0.8406874202257276
      },
      "rem": {
        "ci95": {
          "ppv": {
            "high": 0.699303454083718,
            "low": 0.4591773638816171,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8379585755042259,
            "low": 0.5085336512165542,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9116668217916142,
            "low": 0.7803924402616252,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.5797735012079733,
        "predicted_epochs": 2809,
        "reference_epochs": 2082,
        "sensitivity": 0.6904828320287395,
        "specificity": 0.8474481932890177
      },
      "wake": {
        "ci95": {
          "ppv": {
            "high": 0.6102272255060918,
            "low": 0.316716475727513,
            "valid_replicates": 2000
          },
          "sensitivity": {
            "high": 0.8112780687645572,
            "low": 0.4904107040599222,
            "valid_replicates": 2000
          },
          "specificity": {
            "high": 0.9606491487147691,
            "low": 0.7827156973123828,
            "valid_replicates": 2000
          }
        },
        "ppv": 0.4593551317572526,
        "predicted_epochs": 1354,
        "reference_epochs": 820,
        "sensitivity": 0.6592978744459891,
        "specificity": 0.8890278151164345
      }
    }
  }
}
```

### Displayed 4×5 matrix (unknown last) and end-to-end sensitivity

```json
{
  "end_to_end_sensitivity": {
    "deep": {
      "ci95_subject_mean": {
        "high": 0.8377939770976257,
        "low": 0.6167100442909549,
        "valid_replicates": 2000
      },
      "n_epochs": 1442,
      "n_subjects": 11,
      "pooled": 0.7447988904299584,
      "subject_mean": 0.7334131187116697
    },
    "light": {
      "ci95_subject_mean": {
        "high": 0.5170560710628063,
        "low": 0.32737396492587045,
        "valid_replicates": 2000
      },
      "n_epochs": 6521,
      "n_subjects": 12,
      "pooled": 0.45115779788376015,
      "subject_mean": 0.43076674400746157
    },
    "rem": {
      "ci95_subject_mean": {
        "high": 0.8131623537510995,
        "low": 0.48517232249871073,
        "valid_replicates": 2000
      },
      "n_epochs": 2169,
      "n_subjects": 12,
      "pooled": 0.6841862609497464,
      "subject_mean": 0.6667242756869382
    },
    "wake": {
      "ci95_subject_mean": {
        "high": 0.7683605380373226,
        "low": 0.4692805033138032,
        "valid_replicates": 2000
      },
      "n_epochs": 851,
      "n_subjects": 12,
      "pooled": 0.5464159811985899,
      "subject_mean": 0.625116043017014
    }
  },
  "matrix": {
    "counts": [
      [
        465,
        123,
        81,
        151,
        31
      ],
      [
        618,
        2942,
        1498,
        1141,
        322
      ],
      [
        93,
        189,
        1074,
        33,
        53
      ],
      [
        178,
        335,
        85,
        1484,
        87
      ]
    ],
    "prediction_order": [
      "wake",
      "light",
      "deep",
      "rem",
      "unknown"
    ],
    "reference_order": [
      "wake",
      "light",
      "deep",
      "rem"
    ]
  }
}
```

## Nightly Bland–Altman agreement

Errors are estimate minus PSG in minutes, with independently found onset/final awakening for each sequence. Only complete eligible/scored intervals enter primary analysis. Displayed BA additionally requires no abstentions. SD uses ddof=1; LoA = bias ±1.96 SD. LoA with fewer than two pairs are null. Every endpoint has paired N, bias/LoA/slope subject-bootstrap CIs, magnitude inspection and plotted difference against pair mean. No correction is applied.

### bland_altman_primary

| Endpoint | Paired N | Bias | Lower LoA | Upper LoA | Slope |
|---|---:|---:|---:|---:|---:|
| deep | 1 | 103.0 | None | None | None |
| light | 1 | -156.5 | None | None | None |
| rem | 1 | 50.0 | None | None | None |
| tst | 1 | -3.5 | None | None | None |
| wake | 1 | 3.5 | None | None | None |
| waso | 1 | 1.5 | None | None | None |

### bland_altman_primary full estimates, CIs and paired aggregate durations

```json
{
  "deep": {
    "absolute_residual_magnitude_correlation": null,
    "bias": 103.0,
    "ci95": {
      "bias": {
        "high": 103.0,
        "low": 103.0,
        "valid_replicates": 2000
      },
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 0,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 1,
    "pairs": [
      [
        27.5,
        130.5
      ]
    ],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "light": {
    "absolute_residual_magnitude_correlation": null,
    "bias": -156.5,
    "ci95": {
      "bias": {
        "high": -156.5,
        "low": -156.5,
        "valid_replicates": 2000
      },
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 0,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 1,
    "pairs": [
      [
        276.0,
        119.5
      ]
    ],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "rem": {
    "absolute_residual_magnitude_correlation": null,
    "bias": 50.0,
    "ci95": {
      "bias": {
        "high": 50.0,
        "low": 50.0,
        "valid_replicates": 2000
      },
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 0,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 1,
    "pairs": [
      [
        151.5,
        201.5
      ]
    ],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "tst": {
    "absolute_residual_magnitude_correlation": null,
    "bias": -3.5,
    "ci95": {
      "bias": {
        "high": -3.5,
        "low": -3.5,
        "valid_replicates": 2000
      },
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 0,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 1,
    "pairs": [
      [
        455.0,
        451.5
      ]
    ],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "wake": {
    "absolute_residual_magnitude_correlation": null,
    "bias": 3.5,
    "ci95": {
      "bias": {
        "high": 3.5,
        "low": 3.5,
        "valid_replicates": 2000
      },
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 0,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 1,
    "pairs": [
      [
        35.0,
        38.5
      ]
    ],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "waso": {
    "absolute_residual_magnitude_correlation": null,
    "bias": 1.5,
    "ci95": {
      "bias": {
        "high": 1.5,
        "low": 1.5,
        "valid_replicates": 2000
      },
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 0,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 1,
    "pairs": [
      [
        22.0,
        23.5
      ]
    ],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  }
}
```

### bland_altman_displayed

| Endpoint | Paired N | Bias | Lower LoA | Upper LoA | Slope |
|---|---:|---:|---:|---:|---:|
| deep | 0 | None | None | None | None |
| light | 0 | None | None | None | None |
| rem | 0 | None | None | None | None |
| tst | 0 | None | None | None | None |
| wake | 0 | None | None | None | None |
| waso | 0 | None | None | None | None |

### bland_altman_displayed full estimates, CIs and paired aggregate durations

```json
{
  "deep": {
    "absolute_residual_magnitude_correlation": null,
    "bias": null,
    "ci95": {
      "bias": null,
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 2000,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 0,
    "pairs": [],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "light": {
    "absolute_residual_magnitude_correlation": null,
    "bias": null,
    "ci95": {
      "bias": null,
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 2000,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 0,
    "pairs": [],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "rem": {
    "absolute_residual_magnitude_correlation": null,
    "bias": null,
    "ci95": {
      "bias": null,
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 2000,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 0,
    "pairs": [],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "tst": {
    "absolute_residual_magnitude_correlation": null,
    "bias": null,
    "ci95": {
      "bias": null,
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 2000,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 0,
    "pairs": [],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "wake": {
    "absolute_residual_magnitude_correlation": null,
    "bias": null,
    "ci95": {
      "bias": null,
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 2000,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 0,
    "pairs": [],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  },
  "waso": {
    "absolute_residual_magnitude_correlation": null,
    "bias": null,
    "ci95": {
      "bias": null,
      "loa_high": null,
      "loa_low": null,
      "proportional_bias_slope": null,
      "sd": null
    },
    "invalid_bootstrap_replicates": {
      "bias": 2000,
      "loa_high": 2000,
      "loa_low": 2000,
      "proportional_bias_slope": 2000,
      "sd": 2000
    },
    "loa_high": null,
    "loa_low": null,
    "n_nights": 0,
    "pairs": [],
    "proportional_bias_slope": null,
    "sd": null,
    "unit": "min",
    "variance_inspection": "Inspect the plotted differences and this descriptive absolute-residual/magnitude correlation. No variance test or correction was preregistered; small N cannot establish constant variance or reliable constant limits."
  }
}
```

Complete primary nights: 1; excluded from full-night BA: 30 (including signal-excluded nights). Gapped-night WASO is not estimated by compressing time. Duration bounds below add every missing minute to each endpoint separately; these are bounds, not predictions.

### Observed-mask-only pairs and full-reference durations/bounds

```json
[
  {
    "estimated_duration_bounds": {
      "deep": [
        90.0,
        128.5
      ],
      "light": [
        225.5,
        264.0
      ],
      "rem": [
        121.0,
        159.5
      ],
      "tst": [
        436.5,
        475.0
      ],
      "wake": [
        20.0,
        58.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 0.0,
      "light": 345.5,
      "rem": 90.0,
      "tst": 435.5,
      "wake": 42.0,
      "waso": 34.5
    },
    "missing_min": 38.5,
    "observed_mask_pairs": {
      "deep": [
        0.0,
        90.0
      ],
      "light": [
        333.5,
        225.5
      ],
      "rem": [
        86.5,
        121.0
      ],
      "wake": [
        36.5,
        20.0
      ]
    },
    "observed_mask_tst_pair": [
      420.0,
      436.5
    ],
    "reference_duration_bounds": {
      "deep": [
        0.0,
        17.5
      ],
      "light": [
        345.5,
        363.0
      ],
      "rem": [
        90.0,
        107.5
      ],
      "tst": [
        435.5,
        453.0
      ],
      "wake": [
        42.0,
        59.5
      ]
    },
    "reference_unscored_min": 17.5,
    "report": "primary",
    "subject": "subject_04",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        87.5,
        143.0
      ],
      "light": [
        223.5,
        279.0
      ],
      "rem": [
        109.5,
        165.0
      ],
      "tst": [
        420.5,
        476.0
      ],
      "wake": [
        19.0,
        74.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 0.0,
      "light": 345.5,
      "rem": 90.0,
      "tst": 435.5,
      "wake": 42.0,
      "waso": 34.5
    },
    "missing_min": 55.5,
    "observed_mask_pairs": {
      "deep": [
        0.0,
        87.5
      ],
      "light": [
        323.0,
        223.5
      ],
      "rem": [
        81.0,
        109.5
      ],
      "wake": [
        35.5,
        19.0
      ]
    },
    "observed_mask_tst_pair": [
      404.0,
      420.5
    ],
    "reference_duration_bounds": {
      "deep": [
        0.0,
        17.5
      ],
      "light": [
        345.5,
        363.0
      ],
      "rem": [
        90.0,
        107.5
      ],
      "tst": [
        435.5,
        453.0
      ],
      "wake": [
        42.0,
        59.5
      ]
    },
    "reference_unscored_min": 17.5,
    "report": "displayed",
    "subject": "subject_04",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        115.5,
        131.5
      ],
      "light": [
        153.5,
        169.5
      ],
      "rem": [
        192.0,
        208.0
      ],
      "tst": [
        461.0,
        477.0
      ],
      "wake": [
        17.0,
        33.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 71.0,
      "light": 293.0,
      "rem": 110.0,
      "tst": 474.0,
      "wake": 5.0,
      "waso": 2.5
    },
    "missing_min": 16.0,
    "observed_mask_pairs": {
      "deep": [
        71.0,
        115.5
      ],
      "light": [
        292.5,
        153.5
      ],
      "rem": [
        110.0,
        192.0
      ],
      "wake": [
        4.5,
        17.0
      ]
    },
    "observed_mask_tst_pair": [
      473.5,
      461.0
    ],
    "reference_duration_bounds": {
      "deep": [
        71.0,
        86.0
      ],
      "light": [
        293.0,
        308.0
      ],
      "rem": [
        110.0,
        125.0
      ],
      "tst": [
        474.0,
        489.0
      ],
      "wake": [
        5.0,
        20.0
      ]
    },
    "reference_unscored_min": 15.0,
    "report": "primary",
    "subject": "subject_05",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        109.5,
        165.0
      ],
      "light": [
        143.5,
        199.0
      ],
      "rem": [
        168.5,
        224.0
      ],
      "tst": [
        421.5,
        477.0
      ],
      "wake": [
        17.0,
        72.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 71.0,
      "light": 293.0,
      "rem": 110.0,
      "tst": 474.0,
      "wake": 5.0,
      "waso": 2.5
    },
    "missing_min": 55.5,
    "observed_mask_pairs": {
      "deep": [
        66.5,
        109.5
      ],
      "light": [
        263.0,
        143.5
      ],
      "rem": [
        104.5,
        168.5
      ],
      "wake": [
        4.5,
        17.0
      ]
    },
    "observed_mask_tst_pair": [
      434.0,
      421.5
    ],
    "reference_duration_bounds": {
      "deep": [
        71.0,
        86.0
      ],
      "light": [
        293.0,
        308.0
      ],
      "rem": [
        110.0,
        125.0
      ],
      "tst": [
        474.0,
        489.0
      ],
      "wake": [
        5.0,
        20.0
      ]
    },
    "reference_unscored_min": 15.0,
    "report": "displayed",
    "subject": "subject_05",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        156.5,
        171.0
      ],
      "light": [
        156.0,
        170.5
      ],
      "rem": [
        104.0,
        118.5
      ],
      "tst": [
        416.5,
        431.0
      ],
      "wake": [
        53.5,
        68.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 63.0,
      "light": 266.5,
      "rem": 83.0,
      "tst": 412.5,
      "wake": 61.5,
      "waso": 40.0
    },
    "missing_min": 14.5,
    "observed_mask_pairs": {
      "deep": [
        63.0,
        156.5
      ],
      "light": [
        266.0,
        156.0
      ],
      "rem": [
        81.0,
        104.0
      ],
      "wake": [
        60.0,
        53.5
      ]
    },
    "observed_mask_tst_pair": [
      410.0,
      416.5
    ],
    "reference_duration_bounds": {
      "deep": [
        63.0,
        73.5
      ],
      "light": [
        266.5,
        277.0
      ],
      "rem": [
        83.0,
        93.5
      ],
      "tst": [
        412.5,
        423.0
      ],
      "wake": [
        61.5,
        72.0
      ]
    },
    "reference_unscored_min": 10.5,
    "report": "primary",
    "subject": "subject_07",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        152.5,
        181.0
      ],
      "light": [
        148.0,
        176.5
      ],
      "rem": [
        102.5,
        131.0
      ],
      "tst": [
        403.0,
        431.5
      ],
      "wake": [
        53.0,
        81.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 63.0,
      "light": 266.5,
      "rem": 83.0,
      "tst": 412.5,
      "wake": 61.5,
      "waso": 40.0
    },
    "missing_min": 28.5,
    "observed_mask_pairs": {
      "deep": [
        60.5,
        152.5
      ],
      "light": [
        255.5,
        148.0
      ],
      "rem": [
        81.0,
        102.5
      ],
      "wake": [
        59.0,
        53.0
      ]
    },
    "observed_mask_tst_pair": [
      397.0,
      403.0
    ],
    "reference_duration_bounds": {
      "deep": [
        63.0,
        73.5
      ],
      "light": [
        266.5,
        277.0
      ],
      "rem": [
        83.0,
        93.5
      ],
      "tst": [
        412.5,
        423.0
      ],
      "wake": [
        61.5,
        72.0
      ]
    },
    "reference_unscored_min": 10.5,
    "report": "displayed",
    "subject": "subject_07",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        77.5,
        88.5
      ],
      "light": [
        170.0,
        181.0
      ],
      "rem": [
        160.0,
        171.0
      ],
      "tst": [
        407.5,
        418.5
      ],
      "wake": [
        70.0,
        81.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 43.5,
      "light": 276.5,
      "rem": 146.5,
      "tst": 466.5,
      "wake": 12.5,
      "waso": 3.0
    },
    "missing_min": 11.0,
    "observed_mask_pairs": {
      "deep": [
        43.5,
        77.5
      ],
      "light": [
        275.0,
        170.0
      ],
      "rem": [
        146.5,
        160.0
      ],
      "wake": [
        12.5,
        70.0
      ]
    },
    "observed_mask_tst_pair": [
      465.0,
      407.5
    ],
    "reference_duration_bounds": {
      "deep": [
        43.5,
        53.0
      ],
      "light": [
        276.5,
        286.0
      ],
      "rem": [
        146.5,
        156.0
      ],
      "tst": [
        466.5,
        476.0
      ],
      "wake": [
        12.5,
        22.0
      ]
    },
    "reference_unscored_min": 9.5,
    "report": "primary",
    "subject": "subject_09",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        71.5,
        113.0
      ],
      "light": [
        153.5,
        195.0
      ],
      "rem": [
        155.5,
        197.0
      ],
      "tst": [
        380.5,
        422.0
      ],
      "wake": [
        66.5,
        108.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 43.5,
      "light": 276.5,
      "rem": 146.5,
      "tst": 466.5,
      "wake": 12.5,
      "waso": 3.0
    },
    "missing_min": 41.5,
    "observed_mask_pairs": {
      "deep": [
        43.0,
        71.5
      ],
      "light": [
        257.0,
        153.5
      ],
      "rem": [
        134.5,
        155.5
      ],
      "wake": [
        12.5,
        66.5
      ]
    },
    "observed_mask_tst_pair": [
      434.5,
      380.5
    ],
    "reference_duration_bounds": {
      "deep": [
        43.5,
        53.0
      ],
      "light": [
        276.5,
        286.0
      ],
      "rem": [
        146.5,
        156.0
      ],
      "tst": [
        466.5,
        476.0
      ],
      "wake": [
        12.5,
        22.0
      ]
    },
    "reference_unscored_min": 9.5,
    "report": "displayed",
    "subject": "subject_09",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        243.0,
        248.0
      ],
      "light": [
        129.5,
        134.5
      ],
      "rem": [
        33.5,
        38.5
      ],
      "tst": [
        406.0,
        411.0
      ],
      "wake": [
        74.0,
        79.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 48.0,
      "light": 299.0,
      "rem": 81.5,
      "tst": 428.5,
      "wake": 52.0,
      "waso": 36.5
    },
    "missing_min": 5.0,
    "observed_mask_pairs": {
      "deep": [
        48.0,
        243.0
      ],
      "light": [
        299.0,
        129.5
      ],
      "rem": [
        81.5,
        33.5
      ],
      "wake": [
        51.5,
        74.0
      ]
    },
    "observed_mask_tst_pair": [
      428.5,
      406.0
    ],
    "reference_duration_bounds": {
      "deep": [
        48.0,
        52.5
      ],
      "light": [
        299.0,
        303.5
      ],
      "rem": [
        81.5,
        86.0
      ],
      "tst": [
        428.5,
        433.0
      ],
      "wake": [
        52.0,
        56.5
      ]
    },
    "reference_unscored_min": 4.5,
    "report": "primary",
    "subject": "subject_11",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        237.5,
        256.5
      ],
      "light": [
        122.5,
        141.5
      ],
      "rem": [
        33.0,
        52.0
      ],
      "tst": [
        393.0,
        412.0
      ],
      "wake": [
        73.0,
        92.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 48.0,
      "light": 299.0,
      "rem": 81.5,
      "tst": 428.5,
      "wake": 52.0,
      "waso": 36.5
    },
    "missing_min": 19.0,
    "observed_mask_pairs": {
      "deep": [
        48.0,
        237.5
      ],
      "light": [
        287.5,
        122.5
      ],
      "rem": [
        80.5,
        33.0
      ],
      "wake": [
        50.0,
        73.0
      ]
    },
    "observed_mask_tst_pair": [
      416.0,
      393.0
    ],
    "reference_duration_bounds": {
      "deep": [
        48.0,
        52.5
      ],
      "light": [
        299.0,
        303.5
      ],
      "rem": [
        81.5,
        86.0
      ],
      "tst": [
        428.5,
        433.0
      ],
      "wake": [
        52.0,
        56.5
      ]
    },
    "reference_unscored_min": 4.5,
    "report": "displayed",
    "subject": "subject_11",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        121.5,
        140.0
      ],
      "light": [
        115.5,
        134.0
      ],
      "rem": [
        196.5,
        215.0
      ],
      "tst": [
        433.5,
        452.0
      ],
      "wake": [
        38.0,
        56.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 27.5,
      "light": 276.0,
      "rem": 151.5,
      "tst": 455.0,
      "wake": 35.0,
      "waso": 22.0
    },
    "missing_min": 18.5,
    "observed_mask_pairs": {
      "deep": [
        24.5,
        121.5
      ],
      "light": [
        262.5,
        115.5
      ],
      "rem": [
        150.0,
        196.5
      ],
      "wake": [
        34.5,
        38.0
      ]
    },
    "observed_mask_tst_pair": [
      437.0,
      433.5
    ],
    "reference_duration_bounds": {
      "deep": [
        27.5,
        27.5
      ],
      "light": [
        276.0,
        276.0
      ],
      "rem": [
        151.5,
        151.5
      ],
      "tst": [
        455.0,
        455.0
      ],
      "wake": [
        35.0,
        35.0
      ]
    },
    "reference_unscored_min": 0.0,
    "report": "displayed",
    "subject": "subject_12",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        103.0,
        113.5
      ],
      "light": [
        4.5,
        15.0
      ],
      "rem": [
        0.0,
        10.5
      ],
      "tst": [
        107.5,
        118.0
      ],
      "wake": [
        165.5,
        176.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 78.0,
      "light": 99.5,
      "rem": 57.0,
      "tst": 234.5,
      "wake": 42.5,
      "waso": 8.5
    },
    "missing_min": 10.5,
    "observed_mask_pairs": {
      "deep": [
        78.0,
        103.0
      ],
      "light": [
        99.5,
        4.5
      ],
      "rem": [
        57.0,
        0.0
      ],
      "wake": [
        38.5,
        165.5
      ]
    },
    "observed_mask_tst_pair": [
      234.5,
      107.5
    ],
    "reference_duration_bounds": {
      "deep": [
        78.0,
        84.5
      ],
      "light": [
        99.5,
        106.0
      ],
      "rem": [
        57.0,
        63.5
      ],
      "tst": [
        234.5,
        241.0
      ],
      "wake": [
        42.5,
        49.0
      ]
    },
    "reference_unscored_min": 6.5,
    "report": "primary",
    "subject": "subject_13",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        97.0,
        115.0
      ],
      "light": [
        3.0,
        21.0
      ],
      "rem": [
        0.0,
        18.0
      ],
      "tst": [
        100.0,
        118.0
      ],
      "wake": [
        165.5,
        183.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 78.0,
      "light": 99.5,
      "rem": 57.0,
      "tst": 234.5,
      "wake": 42.5,
      "waso": 8.5
    },
    "missing_min": 18.0,
    "observed_mask_pairs": {
      "deep": [
        74.5,
        97.0
      ],
      "light": [
        96.0,
        3.0
      ],
      "rem": [
        57.0,
        0.0
      ],
      "wake": [
        38.0,
        165.5
      ]
    },
    "observed_mask_tst_pair": [
      227.5,
      100.0
    ],
    "reference_duration_bounds": {
      "deep": [
        78.0,
        84.5
      ],
      "light": [
        99.5,
        106.0
      ],
      "rem": [
        57.0,
        63.5
      ],
      "tst": [
        234.5,
        241.0
      ],
      "wake": [
        42.5,
        49.0
      ]
    },
    "reference_unscored_min": 6.5,
    "report": "displayed",
    "subject": "subject_13",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        83.5,
        95.5
      ],
      "light": [
        139.0,
        151.0
      ],
      "rem": [
        230.5,
        242.5
      ],
      "tst": [
        453.0,
        465.0
      ],
      "wake": [
        16.0,
        28.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 64.5,
      "light": 291.5,
      "rem": 74.0,
      "tst": 430.0,
      "wake": 39.5,
      "waso": 32.0
    },
    "missing_min": 12.0,
    "observed_mask_pairs": {
      "deep": [
        64.5,
        83.5
      ],
      "light": [
        291.5,
        139.0
      ],
      "rem": [
        73.5,
        230.5
      ],
      "wake": [
        39.5,
        16.0
      ]
    },
    "observed_mask_tst_pair": [
      429.5,
      453.0
    ],
    "reference_duration_bounds": {
      "deep": [
        64.5,
        76.0
      ],
      "light": [
        291.5,
        303.0
      ],
      "rem": [
        74.0,
        85.5
      ],
      "tst": [
        430.0,
        441.5
      ],
      "wake": [
        39.5,
        51.0
      ]
    },
    "reference_unscored_min": 11.5,
    "report": "primary",
    "subject": "subject_17",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        82.0,
        113.5
      ],
      "light": [
        134.5,
        166.0
      ],
      "rem": [
        217.0,
        248.5
      ],
      "tst": [
        433.5,
        465.0
      ],
      "wake": [
        16.0,
        47.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 64.5,
      "light": 291.5,
      "rem": 74.0,
      "tst": 430.0,
      "wake": 39.5,
      "waso": 32.0
    },
    "missing_min": 31.5,
    "observed_mask_pairs": {
      "deep": [
        64.0,
        82.0
      ],
      "light": [
        274.0,
        134.5
      ],
      "rem": [
        72.0,
        217.0
      ],
      "wake": [
        39.5,
        16.0
      ]
    },
    "observed_mask_tst_pair": [
      410.0,
      433.5
    ],
    "reference_duration_bounds": {
      "deep": [
        64.5,
        76.0
      ],
      "light": [
        291.5,
        303.0
      ],
      "rem": [
        74.0,
        85.5
      ],
      "tst": [
        430.0,
        441.5
      ],
      "wake": [
        39.5,
        51.0
      ]
    },
    "reference_unscored_min": 11.5,
    "report": "displayed",
    "subject": "subject_17",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        135.5,
        150.5
      ],
      "light": [
        159.5,
        174.5
      ],
      "rem": [
        49.5,
        64.5
      ],
      "tst": [
        344.5,
        359.5
      ],
      "wake": [
        131.5,
        146.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 90.5,
      "light": 290.0,
      "rem": 70.5,
      "tst": 451.0,
      "wake": 26.5,
      "waso": 16.5
    },
    "missing_min": 15.0,
    "observed_mask_pairs": {
      "deep": [
        90.5,
        135.5
      ],
      "light": [
        289.5,
        159.5
      ],
      "rem": [
        70.5,
        49.5
      ],
      "wake": [
        25.5,
        131.5
      ]
    },
    "observed_mask_tst_pair": [
      450.5,
      344.5
    ],
    "reference_duration_bounds": {
      "deep": [
        90.5,
        104.0
      ],
      "light": [
        290.0,
        303.5
      ],
      "rem": [
        70.5,
        84.0
      ],
      "tst": [
        451.0,
        464.5
      ],
      "wake": [
        26.5,
        40.0
      ]
    },
    "reference_unscored_min": 13.5,
    "report": "primary",
    "subject": "subject_18",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        127.5,
        173.5
      ],
      "light": [
        152.5,
        198.5
      ],
      "rem": [
        47.0,
        93.0
      ],
      "tst": [
        327.0,
        373.0
      ],
      "wake": [
        118.0,
        164.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 90.5,
      "light": 290.0,
      "rem": 70.5,
      "tst": 451.0,
      "wake": 26.5,
      "waso": 16.5
    },
    "missing_min": 46.0,
    "observed_mask_pairs": {
      "deep": [
        85.5,
        127.5
      ],
      "light": [
        276.5,
        152.5
      ],
      "rem": [
        61.5,
        47.0
      ],
      "wake": [
        21.5,
        118.0
      ]
    },
    "observed_mask_tst_pair": [
      423.5,
      327.0
    ],
    "reference_duration_bounds": {
      "deep": [
        90.5,
        104.0
      ],
      "light": [
        290.0,
        303.5
      ],
      "rem": [
        70.5,
        84.0
      ],
      "tst": [
        451.0,
        464.5
      ],
      "wake": [
        26.5,
        40.0
      ]
    },
    "reference_unscored_min": 13.5,
    "report": "displayed",
    "subject": "subject_18",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        105.0,
        113.5
      ],
      "light": [
        163.0,
        171.5
      ],
      "rem": [
        139.5,
        148.0
      ],
      "tst": [
        407.5,
        416.0
      ],
      "wake": [
        69.5,
        78.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 85.5,
      "light": 288.0,
      "rem": 79.5,
      "tst": 453.0,
      "wake": 24.5,
      "waso": 9.0
    },
    "missing_min": 8.5,
    "observed_mask_pairs": {
      "deep": [
        85.5,
        105.0
      ],
      "light": [
        288.0,
        163.0
      ],
      "rem": [
        79.0,
        139.5
      ],
      "wake": [
        24.5,
        69.5
      ]
    },
    "observed_mask_tst_pair": [
      452.5,
      407.5
    ],
    "reference_duration_bounds": {
      "deep": [
        85.5,
        93.5
      ],
      "light": [
        288.0,
        296.0
      ],
      "rem": [
        79.5,
        87.5
      ],
      "tst": [
        453.0,
        461.0
      ],
      "wake": [
        24.5,
        32.5
      ]
    },
    "reference_unscored_min": 8.0,
    "report": "primary",
    "subject": "subject_27",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        102.0,
        136.5
      ],
      "light": [
        155.5,
        190.0
      ],
      "rem": [
        134.5,
        169.0
      ],
      "tst": [
        392.0,
        426.5
      ],
      "wake": [
        59.0,
        93.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 85.5,
      "light": 288.0,
      "rem": 79.5,
      "tst": 453.0,
      "wake": 24.5,
      "waso": 9.0
    },
    "missing_min": 34.5,
    "observed_mask_pairs": {
      "deep": [
        82.0,
        102.0
      ],
      "light": [
        273.5,
        155.5
      ],
      "rem": [
        76.0,
        134.5
      ],
      "wake": [
        19.5,
        59.0
      ]
    },
    "observed_mask_tst_pair": [
      431.5,
      392.0
    ],
    "reference_duration_bounds": {
      "deep": [
        85.5,
        93.5
      ],
      "light": [
        288.0,
        296.0
      ],
      "rem": [
        79.5,
        87.5
      ],
      "tst": [
        453.0,
        461.0
      ],
      "wake": [
        24.5,
        32.5
      ]
    },
    "reference_unscored_min": 8.0,
    "report": "displayed",
    "subject": "subject_27",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        95.5,
        111.5
      ],
      "light": [
        251.0,
        267.0
      ],
      "rem": [
        88.0,
        104.0
      ],
      "tst": [
        434.5,
        450.5
      ],
      "wake": [
        32.0,
        48.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 71.0,
      "light": 238.5,
      "rem": 103.5,
      "tst": 413.0,
      "wake": 55.0,
      "waso": 46.0
    },
    "missing_min": 16.0,
    "observed_mask_pairs": {
      "deep": [
        71.0,
        95.5
      ],
      "light": [
        238.0,
        251.0
      ],
      "rem": [
        103.5,
        88.0
      ],
      "wake": [
        54.0,
        32.0
      ]
    },
    "observed_mask_tst_pair": [
      412.5,
      434.5
    ],
    "reference_duration_bounds": {
      "deep": [
        71.0,
        85.5
      ],
      "light": [
        238.5,
        253.0
      ],
      "rem": [
        103.5,
        118.0
      ],
      "tst": [
        413.0,
        427.5
      ],
      "wake": [
        55.0,
        69.5
      ]
    },
    "reference_unscored_min": 14.5,
    "report": "primary",
    "subject": "subject_28",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        93.0,
        121.5
      ],
      "light": [
        247.0,
        275.5
      ],
      "rem": [
        83.5,
        112.0
      ],
      "tst": [
        423.5,
        452.0
      ],
      "wake": [
        30.5,
        59.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 71.0,
      "light": 238.5,
      "rem": 103.5,
      "tst": 413.0,
      "wake": 55.0,
      "waso": 46.0
    },
    "missing_min": 28.5,
    "observed_mask_pairs": {
      "deep": [
        70.5,
        93.0
      ],
      "light": [
        232.0,
        247.0
      ],
      "rem": [
        99.0,
        83.5
      ],
      "wake": [
        52.5,
        30.5
      ]
    },
    "observed_mask_tst_pair": [
      401.5,
      423.5
    ],
    "reference_duration_bounds": {
      "deep": [
        71.0,
        85.5
      ],
      "light": [
        238.5,
        253.0
      ],
      "rem": [
        103.5,
        118.0
      ],
      "tst": [
        413.0,
        427.5
      ],
      "wake": [
        55.0,
        69.5
      ]
    },
    "reference_unscored_min": 14.5,
    "report": "displayed",
    "subject": "subject_28",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        92.0,
        101.5
      ],
      "light": [
        202.0,
        211.5
      ],
      "rem": [
        161.5,
        171.0
      ],
      "tst": [
        455.5,
        465.0
      ],
      "wake": [
        22.5,
        32.0
      ]
    },
    "full_reference_known_durations": {
      "deep": 79.5,
      "light": 313.5,
      "rem": 44.0,
      "tst": 437.0,
      "wake": 43.5,
      "waso": 41.5
    },
    "missing_min": 9.5,
    "observed_mask_pairs": {
      "deep": [
        78.5,
        92.0
      ],
      "light": [
        312.0,
        202.0
      ],
      "rem": [
        44.0,
        161.5
      ],
      "wake": [
        43.5,
        22.5
      ]
    },
    "observed_mask_tst_pair": [
      434.5,
      455.5
    ],
    "reference_duration_bounds": {
      "deep": [
        79.5,
        86.5
      ],
      "light": [
        313.5,
        320.5
      ],
      "rem": [
        44.0,
        51.0
      ],
      "tst": [
        437.0,
        444.0
      ],
      "wake": [
        43.5,
        50.5
      ]
    },
    "reference_unscored_min": 7.0,
    "report": "primary",
    "subject": "subject_29",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  },
  {
    "estimated_duration_bounds": {
      "deep": [
        87.5,
        113.5
      ],
      "light": [
        195.5,
        221.5
      ],
      "rem": [
        157.0,
        183.0
      ],
      "tst": [
        440.0,
        466.0
      ],
      "wake": [
        21.5,
        47.5
      ]
    },
    "full_reference_known_durations": {
      "deep": 79.5,
      "light": 313.5,
      "rem": 44.0,
      "tst": 437.0,
      "wake": 43.5,
      "waso": 41.5
    },
    "missing_min": 26.0,
    "observed_mask_pairs": {
      "deep": [
        75.5,
        87.5
      ],
      "light": [
        299.0,
        195.5
      ],
      "rem": [
        44.0,
        157.0
      ],
      "wake": [
        43.0,
        21.5
      ]
    },
    "observed_mask_tst_pair": [
      418.5,
      440.0
    ],
    "reference_duration_bounds": {
      "deep": [
        79.5,
        86.5
      ],
      "light": [
        313.5,
        320.5
      ],
      "rem": [
        44.0,
        51.0
      ],
      "tst": [
        437.0,
        444.0
      ],
      "wake": [
        43.5,
        50.5
      ]
    },
    "reference_unscored_min": 7.0,
    "report": "displayed",
    "subject": "subject_29",
    "waso": null,
    "waso_reason": "Gaps prevent contiguous full-night WASO accounting"
  }
]
```

![Primary Bland–Altman plots](../src/pulso/analytics/models/sleep_stages_bland_altman.svg)

## Probability diagnostics and prespecified robustness

Brier uses all four forward/backward marginals. Reliability bins use the Viterbi-selected marginal, not its maximum. The final bin includes 1.0. Early/middle/late use the original interval's thirds. Stress inputs are applied only after fitting each fold; test targets never affect training. Block dropout removes all specified nonoverlapping 60-second blocks in the same degraded night; gate failures abstain for the entire night and are included in the 4×5 matrix.

### Brier and reliability

```json
{
  "brier": {
    "n_epochs": 10983,
    "n_subjects": 12,
    "pooled": 0.7788451037812445,
    "pooled_ci95": {
      "high": 0.8984059430684364,
      "low": 0.6787493515213407,
      "valid_replicates": 2000
    },
    "subject_mean": 0.8019383094107163,
    "subject_mean_ci95": {
      "high": 0.9555196371939025,
      "low": 0.6866853570717419,
      "valid_replicates": 2000
    }
  },
  "reliability": [
    {
      "accuracy": 0.2727272727272727,
      "lower": 0.0,
      "mean_probability": 0.07002060464098313,
      "n_epochs": 11,
      "upper": 0.1
    },
    {
      "accuracy": 0.5087719298245614,
      "lower": 0.1,
      "mean_probability": 0.1662311687928776,
      "n_epochs": 57,
      "upper": 0.2
    },
    {
      "accuracy": 0.37362637362637363,
      "lower": 0.2,
      "mean_probability": 0.2573861453338737,
      "n_epochs": 91,
      "upper": 0.3
    },
    {
      "accuracy": 0.4418604651162791,
      "lower": 0.3,
      "mean_probability": 0.3488641088719698,
      "n_epochs": 129,
      "upper": 0.4
    },
    {
      "accuracy": 0.424390243902439,
      "lower": 0.4,
      "mean_probability": 0.45849939110600557,
      "n_epochs": 205,
      "upper": 0.5
    },
    {
      "accuracy": 0.4171270718232044,
      "lower": 0.5,
      "mean_probability": 0.5548968725915157,
      "n_epochs": 362,
      "upper": 0.6
    },
    {
      "accuracy": 0.4756380510440835,
      "lower": 0.6,
      "mean_probability": 0.651405047092586,
      "n_epochs": 431,
      "upper": 0.7
    },
    {
      "accuracy": 0.4640151515151515,
      "lower": 0.7,
      "mean_probability": 0.7534380899235718,
      "n_epochs": 528,
      "upper": 0.8
    },
    {
      "accuracy": 0.4700956937799043,
      "lower": 0.8,
      "mean_probability": 0.8520661260701996,
      "n_epochs": 836,
      "upper": 0.9
    },
    {
      "accuracy": 0.5965438617544702,
      "lower": 0.9,
      "mean_probability": 0.9876952377000607,
      "n_epochs": 8333,
      "upper": 1.0
    }
  ]
}
```

### thirds

```json
{
  "early": {
    "counts": [
      [
        263,
        60,
        81,
        1
      ],
      [
        233,
        566,
        1060,
        72
      ],
      [
        13,
        66,
        863,
        36
      ],
      [
        53,
        39,
        33,
        99
      ]
    ],
    "counts_3class": [
      [
        263,
        141,
        1
      ],
      [
        246,
        2555,
        108
      ],
      [
        53,
        72,
        99
      ]
    ],
    "per_subject": [
      {
        "accuracy": 0.2972027972027972,
        "accuracy_3class": 0.8216783216783217,
        "deep.ppv": 0.0,
        "deep.sensitivity": null,
        "deep.specificity": 0.47202797202797203,
        "kappa_3class": 0.4631183745583039,
        "kappa_4class": 0.08467613527800776,
        "light.ppv": 0.75,
        "light.sensitivity": 0.2288135593220339,
        "light.specificity": 0.64,
        "macro_f1": 0.2598845598845599,
        "rem.ppv": 0.0,
        "rem.sensitivity": null,
        "rem.specificity": 0.9195804195804196,
        "wake.ppv": 0.775,
        "wake.sensitivity": 0.62,
        "wake.specificity": 0.961864406779661
      },
      {
        "accuracy": 0.6129032258064516,
        "accuracy_3class": 0.8451612903225807,
        "deep.ppv": 0.6065573770491803,
        "deep.sensitivity": 0.7816901408450704,
        "deep.specificity": 0.5714285714285714,
        "kappa_3class": 0.3933958418263352,
        "kappa_4class": 0.38325845118291696,
        "light.ppv": 1.0,
        "light.sensitivity": 0.40268456375838924,
        "light.specificity": 1.0,
        "macro_f1": 0.5901035514193409,
        "rem.ppv": 0.2413793103448276,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.8513513513513513,
        "wake.ppv": 0.5555555555555556,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.9868852459016394
      },
      {
        "accuracy": 0.6537216828478964,
        "accuracy_3class": 0.86084142394822,
        "deep.ppv": 0.5114942528735632,
        "deep.sensitivity": 1.0,
        "deep.specificity": 0.6136363636363636,
        "kappa_3class": 0.5292137618254614,
        "kappa_4class": 0.47824646120342756,
        "light.ppv": 0.9186046511627907,
        "light.sensitivity": 0.5,
        "light.specificity": 0.9536423841059603,
        "macro_f1": 0.64565322662312,
        "rem.ppv": null,
        "rem.sensitivity": null,
        "rem.specificity": 1.0,
        "wake.ppv": 0.6938775510204082,
        "wake.sensitivity": 0.5483870967741935,
        "wake.specificity": 0.9392712550607287
      },
      {
        "accuracy": 0.6525974025974026,
        "accuracy_3class": 0.8636363636363636,
        "deep.ppv": 0.5873015873015873,
        "deep.sensitivity": 0.8505747126436781,
        "deep.specificity": 0.7647058823529411,
        "kappa_3class": 0.6500568089595845,
        "kappa_4class": 0.5011201937632456,
        "light.ppv": 0.8617021276595744,
        "light.sensitivity": 0.4879518072289157,
        "light.specificity": 0.9084507042253521,
        "macro_f1": 0.6577020433620875,
        "rem.ppv": 0.8333333333333334,
        "rem.sensitivity": 0.7352941176470589,
        "rem.specificity": 0.9817518248175182,
        "wake.ppv": 0.3620689655172414,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.8710801393728222
      },
      {
        "accuracy": 0.2507936507936508,
        "accuracy_3class": 0.7492063492063492,
        "deep.ppv": 0.19402985074626866,
        "deep.sensitivity": 1.0,
        "deep.specificity": 0.17870722433460076,
        "kappa_3class": 0.274891459541362,
        "kappa_4class": 0.09424307036247336,
        "light.ppv": 1.0,
        "light.sensitivity": 0.0056179775280898875,
        "light.specificity": 1.0,
        "macro_f1": 0.20011472466081404,
        "rem.ppv": null,
        "rem.sensitivity": 0.0,
        "rem.specificity": 1.0,
        "wake.ppv": 0.5652173913043478,
        "wake.sensitivity": 0.3939393939393939,
        "wake.specificity": 0.9196787148594378
      },
      {
        "accuracy": 0.29357798165137616,
        "accuracy_3class": 0.8899082568807339,
        "deep.ppv": 0.10407239819004525,
        "deep.sensitivity": 0.6764705882352942,
        "deep.specificity": 0.3242320819112628,
        "kappa_3class": 0.6845151953690304,
        "kappa_4class": 0.12703255555940784,
        "light.ppv": 0.48,
        "light.sensitivity": 0.11162790697674418,
        "light.specificity": 0.7678571428571429,
        "macro_f1": 0.4678018828728566,
        "rem.ppv": 0.8846153846153846,
        "rem.sensitivity": 0.45098039215686275,
        "rem.specificity": 0.9891304347826086,
        "wake.ppv": 0.8666666666666667,
        "wake.sensitivity": 0.9629629629629629,
        "wake.specificity": 0.9866666666666667
      },
      {
        "accuracy": 0.4659090909090909,
        "accuracy_3class": 0.6193181818181818,
        "deep.ppv": 0.5925925925925926,
        "deep.sensitivity": 0.9696969696969697,
        "deep.specificity": 0.6,
        "kappa_3class": 0.3261714285714285,
        "kappa_4class": 0.22211773556516828,
        "light.ppv": 0.25,
        "light.sensitivity": 0.06666666666666667,
        "light.specificity": 0.958904109589041,
        "macro_f1": 0.2910319162587765,
        "rem.ppv": null,
        "rem.sensitivity": 0.0,
        "rem.specificity": 1.0,
        "wake.ppv": 0.26666666666666666,
        "wake.sensitivity": 0.41025641025641024,
        "wake.specificity": 0.6788321167883211
      },
      {
        "accuracy": 0.7658862876254181,
        "accuracy_3class": 0.9431438127090301,
        "deep.ppv": 0.7538461538461538,
        "deep.sensitivity": 0.8099173553719008,
        "deep.specificity": 0.8202247191011236,
        "kappa_3class": 0.6897393639748522,
        "kappa_4class": 0.6000382189948406,
        "light.ppv": 0.7956204379562044,
        "light.sensitivity": 0.7315436241610739,
        "light.specificity": 0.8133333333333334,
        "macro_f1": 0.7548085772238342,
        "rem.ppv": null,
        "rem.sensitivity": null,
        "rem.specificity": 1.0,
        "wake.ppv": 0.6875,
        "wake.sensitivity": 0.7586206896551724,
        "wake.specificity": 0.9629629629629629
      },
      {
        "accuracy": 0.42,
        "accuracy_3class": 0.72,
        "deep.ppv": 0.47368421052631576,
        "deep.sensitivity": 1.0,
        "deep.specificity": 0.589041095890411,
        "kappa_3class": 0.2560446373217605,
        "kappa_4class": 0.2238379873316085,
        "light.ppv": 0.6666666666666666,
        "light.sensitivity": 0.11049723756906077,
        "light.specificity": 0.9159663865546218,
        "macro_f1": 0.3013912327327479,
        "rem.ppv": null,
        "rem.sensitivity": 0.0,
        "rem.specificity": 1.0,
        "wake.ppv": 0.25252525252525254,
        "wake.sensitivity": 0.7142857142857143,
        "wake.specificity": 0.720754716981132
      },
      {
        "accuracy": 0.5728155339805825,
        "accuracy_3class": 0.7993527508090615,
        "deep.ppv": 0.5548387096774193,
        "deep.sensitivity": 0.9347826086956522,
        "deep.specificity": 0.6820276497695853,
        "kappa_3class": 0.5591605688250726,
        "kappa_4class": 0.42632911392405054,
        "light.ppv": 0.8292682926829268,
        "light.sensitivity": 0.22077922077922077,
        "light.specificity": 0.9548387096774194,
        "macro_f1": 0.5987685560053981,
        "rem.ppv": 0.7241379310344828,
        "rem.sensitivity": 0.7777777777777778,
        "rem.specificity": 0.9716312056737588,
        "wake.ppv": 0.42857142857142855,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.8241758241758241
      },
      {
        "accuracy": 0.5699658703071673,
        "accuracy_3class": 0.8156996587030717,
        "deep.ppv": 0.6230366492146597,
        "deep.sensitivity": 0.9596774193548387,
        "deep.specificity": 0.5739644970414202,
        "kappa_3class": 0.4100891092800418,
        "kappa_4class": 0.32625239529154126,
        "light.ppv": 0.44,
        "light.sensitivity": 0.19298245614035087,
        "light.specificity": 0.8435754189944135,
        "macro_f1": 0.5265248301833668,
        "rem.ppv": 0.38095238095238093,
        "rem.sensitivity": 0.45714285714285713,
        "rem.specificity": 0.8992248062015504,
        "wake.ppv": 1.0,
        "wake.sensitivity": 0.5,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.5130718954248366,
        "accuracy_3class": 0.8758169934640523,
        "deep.ppv": 0.41509433962264153,
        "deep.sensitivity": 0.7333333333333333,
        "deep.specificity": 0.5694444444444444,
        "kappa_3class": 0.3164021164021164,
        "kappa_4class": 0.21591084971366656,
        "light.ppv": 0.7843137254901961,
        "light.sensitivity": 0.39800995024875624,
        "light.specificity": 0.7904761904761904,
        "macro_f1": 0.4749466512916352,
        "rem.ppv": null,
        "rem.sensitivity": null,
        "rem.specificity": 1.0,
        "wake.ppv": 0.24444444444444444,
        "wake.sensitivity": 0.7333333333333333,
        "wake.specificity": 0.8831615120274914
      }
    ],
    "pooled": {
      "accuracy": 0.5062182023742228,
      "accuracy_3class": 0.8244771057094403,
      "ci95": {
        "accuracy": {
          "high": 0.5968292796756448,
          "low": 0.41207752377648776,
          "valid_replicates": 2000
        },
        "accuracy_3class": {
          "high": 0.8633857403776094,
          "low": 0.7814471570202595,
          "valid_replicates": 2000
        },
        "kappa_3class": {
          "high": 0.5585296595523941,
          "low": 0.3825752516297222,
          "valid_replicates": 2000
        },
        "kappa_4class": {
          "high": 0.4036099497390493,
          "low": 0.20927503548242446,
          "valid_replicates": 2000
        },
        "macro_f1": {
          "high": 0.5818157666395153,
          "low": 0.4065827992729647,
          "valid_replicates": 2000
        }
      },
      "denominators": {
        "accuracy": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "accuracy_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "deep.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "deep.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3252,
          "n_subjects": 11
        },
        "deep.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "kappa_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "kappa_4class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "light.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "light.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "light.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "macro_f1": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "rem.ppv": {
          "invalid_bootstrap_replicates": 1,
          "n_epochs": 1833,
          "n_subjects": 6
        },
        "rem.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2338,
          "n_subjects": 8
        },
        "rem.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "wake.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "wake.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "wake.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        }
      },
      "kappa_3class": 0.47577431384853247,
      "kappa_4class": 0.30076480613428713,
      "macro_f1": 0.49999971275722777,
      "stages": {
        "deep": {
          "ci95": {
            "ppv": {
              "high": 0.5605983014778839,
              "low": 0.29918032786885246,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.9444030366751944,
              "low": 0.8230046714840517,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.6472234438430311,
              "low": 0.4328509369273182,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.42366224840451644,
          "predicted_epochs": 2037,
          "reference_epochs": 978,
          "sensitivity": 0.8824130879345603,
          "specificity": 0.54140625
        },
        "light": {
          "ci95": {
            "ppv": {
              "high": 0.8508833530455351,
              "low": 0.675455206412257,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.42025059414350735,
              "low": 0.18483512517774808,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9408931405406095,
              "low": 0.8473867045880735,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.774281805745554,
          "predicted_epochs": 731,
          "reference_epochs": 1931,
          "sensitivity": 0.29311237700673226,
          "specificity": 0.8973242065961419
        },
        "rem": {
          "ci95": {
            "ppv": {
              "high": 0.7796610169491526,
              "low": 0.2434046961325967,
              "valid_replicates": 1999
            },
            "sensitivity": {
              "high": 0.6764802209093245,
              "low": 0.19992957746478876,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.99229500992301,
              "low": 0.9377339269107169,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.47596153846153844,
          "predicted_epochs": 208,
          "reference_epochs": 224,
          "sensitivity": 0.4419642857142857,
          "specificity": 0.9671092335546168
        },
        "wake": {
          "ci95": {
            "ppv": {
              "high": 0.6141397693328907,
              "low": 0.3609312994957284,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.797210421976777,
              "low": 0.5326231391396086,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9503745604872522,
              "low": 0.8500651327245418,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.4679715302491103,
          "predicted_epochs": 562,
          "reference_epochs": 405,
          "sensitivity": 0.6493827160493827,
          "specificity": 0.9045643153526971
        }
      }
    },
    "row_percentages": [
      [
        64.93827160493827,
        14.814814814814815,
        20.0,
        0.24691358024691357
      ],
      [
        12.066286897980321,
        29.311237700673225,
        54.89383738995339,
        3.7286380113930604
      ],
      [
        1.329243353783231,
        6.748466257668712,
        88.24130879345603,
        3.6809815950920246
      ],
      [
        23.660714285714285,
        17.410714285714285,
        14.732142857142858,
        44.19642857142857
      ]
    ],
    "row_percentages_3class": [
      [
        64.93827160493827,
        34.81481481481482,
        0.24691358024691357
      ],
      [
        8.456514266070815,
        87.83086971467858,
        3.7126160192506017
      ],
      [
        23.660714285714285,
        32.142857142857146,
        44.19642857142857
      ]
    ],
    "subject_mean": {
      "accuracy": 0.5057037849288892,
      "accuracy_3class": 0.8169802835979971,
      "ci95": {
        "accuracy": {
          "high": 0.5927573036948135,
          "low": 0.41528595895389303,
          "valid_replicates": 2000
        },
        "accuracy_3class": {
          "high": 0.862051786845283,
          "low": 0.766552306776751,
          "valid_replicates": 2000
        },
        "kappa_3class": {
          "high": 0.5489262359364981,
          "low": 0.37634379091459835,
          "valid_replicates": 2000
        },
        "kappa_4class": {
          "high": 0.40033832199798736,
          "low": 0.21602744009063385,
          "valid_replicates": 2000
        },
        "macro_f1": {
          "high": 0.5734487043821442,
          "low": 0.3793404842849258,
          "valid_replicates": 2000
        }
      },
      "denominators": {
        "accuracy": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "accuracy_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "deep.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "deep.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3252,
          "n_subjects": 11
        },
        "deep.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "kappa_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "kappa_4class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "light.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "light.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "light.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "macro_f1": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "rem.ppv": {
          "invalid_bootstrap_replicates": 1,
          "n_epochs": 1833,
          "n_subjects": 6
        },
        "rem.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2338,
          "n_subjects": 8
        },
        "rem.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "wake.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "wake.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        },
        "wake.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3538,
          "n_subjects": 12
        }
      },
      "kappa_3class": 0.46273322220461255,
      "kappa_4class": 0.3069219306808629,
      "macro_f1": 0.48072764604321144,
      "stages": {
        "deep": {
          "ci95": {
            "ppv": {
              "high": 0.5732064248119796,
              "low": 0.3193845061008955,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.9481022346291053,
              "low": 0.8168236015263373,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.6544105127052343,
              "low": 0.4627062619650563,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.45137901013670234,
          "predicted_epochs": 2037,
          "reference_epochs": 978,
          "sensitivity": 0.8832857389251578,
          "specificity": 0.5632867084948914
        },
        "light": {
          "ci95": {
            "ppv": {
              "high": 0.8504532592008878,
              "low": 0.592159381768306,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.4110597401663418,
              "low": 0.17356747910951334,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9337122098573413,
              "low": 0.8180331310123011,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.7313479918015301,
          "predicted_epochs": 731,
          "reference_epochs": 1931,
          "sensitivity": 0.2880979141982752,
          "specificity": 0.8789203649844564
        },
        "rem": {
          "ci95": {
            "ppv": {
              "high": 0.7790561450044206,
              "low": 0.2191776135741653,
              "valid_replicates": 1999
            },
            "sensitivity": {
              "high": 0.6941346872082161,
              "low": 0.16943406992426602,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9921680929090769,
              "low": 0.9379332446034421,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.5107363900467349,
          "predicted_epochs": 208,
          "reference_epochs": 224,
          "sensitivity": 0.4276493930905696,
          "specificity": 0.967722503533934
        },
        "wake": {
          "ci95": {
            "ppv": {
              "high": 0.694665048484506,
              "low": 0.42477533787251137,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.8401659368059535,
              "low": 0.5965110552221232,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9462671559277596,
              "low": 0.8332372081692292,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.5581744935226677,
          "predicted_epochs": 562,
          "reference_epochs": 405,
          "sensitivity": 0.7201488001005983,
          "specificity": 0.8946111301313907
        }
      }
    }
  },
  "late": {
    "counts": [
      [
        83,
        47,
        0,
        117
      ],
      [
        136,
        1285,
        146,
        762
      ],
      [
        21,
        74,
        95,
        2
      ],
      [
        42,
        169,
        0,
        730
      ]
    ],
    "counts_3class": [
      [
        83,
        47,
        117
      ],
      [
        157,
        1600,
        764
      ],
      [
        42,
        169,
        730
      ]
    ],
    "per_subject": [
      {
        "accuracy": 0.7012578616352201,
        "accuracy_3class": 0.7012578616352201,
        "deep.ppv": null,
        "deep.sensitivity": null,
        "deep.specificity": 1.0,
        "kappa_3class": 0.2392152912437985,
        "kappa_4class": 0.2392152912437985,
        "light.ppv": 0.6779661016949152,
        "light.sensitivity": 1.0,
        "light.specificity": 0.19491525423728814,
        "macro_f1": 0.389151936026936,
        "rem.ppv": 1.0,
        "rem.sensitivity": 0.21904761904761905,
        "rem.specificity": 1.0,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.555205047318612,
        "accuracy_3class": 0.555205047318612,
        "deep.ppv": null,
        "deep.sensitivity": null,
        "deep.specificity": 1.0,
        "kappa_3class": 0.292433116985911,
        "kappa_4class": 0.292433116985911,
        "light.ppv": 1.0,
        "light.sensitivity": 0.37610619469026546,
        "light.specificity": 1.0,
        "macro_f1": 0.47144086595720447,
        "rem.ppv": 0.42028985507246375,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.4782608695652174,
        "wake.ppv": 0.16,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.9329073482428115
      },
      {
        "accuracy": 0.7161290322580646,
        "accuracy_3class": 0.9,
        "deep.ppv": 0.08620689655172414,
        "deep.sensitivity": 0.5555555555555556,
        "deep.specificity": 0.8239202657807309,
        "kappa_3class": 0.6630434782608696,
        "kappa_4class": 0.3911529705842969,
        "light.ppv": 0.9270833333333334,
        "light.sensitivity": 0.7091633466135459,
        "light.specificity": 0.7627118644067796,
        "macro_f1": 0.42753675572258154,
        "rem.ppv": 0.65,
        "rem.sensitivity": 0.9069767441860465,
        "rem.specificity": 0.9213483146067416,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.6043613707165109,
        "accuracy_3class": 0.6043613707165109,
        "deep.ppv": null,
        "deep.sensitivity": null,
        "deep.specificity": 1.0,
        "kappa_3class": 0.30760216039947,
        "kappa_4class": 0.30760216039947,
        "light.ppv": 0.9090909090909091,
        "light.sensitivity": 0.40229885057471265,
        "light.specificity": 0.9523809523809523,
        "macro_f1": 0.4707035536658222,
        "rem.ppv": 0.568075117370892,
        "rem.sensitivity": 0.8402777777777778,
        "rem.specificity": 0.480225988700565,
        "wake.ppv": 0.0967741935483871,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.9119496855345912
      },
      {
        "accuracy": 0.7919254658385093,
        "accuracy_3class": 0.8571428571428571,
        "deep.ppv": 0.05263157894736842,
        "deep.sensitivity": 0.25,
        "deep.specificity": 0.9433962264150944,
        "kappa_3class": 0.7221169540175975,
        "kappa_4class": 0.6279318432671082,
        "light.ppv": 0.893048128342246,
        "light.sensitivity": 0.8067632850241546,
        "light.specificity": 0.8260869565217391,
        "macro_f1": 0.5928145108397034,
        "rem.ppv": 0.9701492537313433,
        "rem.sensitivity": 0.7926829268292683,
        "rem.specificity": 0.9916666666666667,
        "wake.ppv": 0.4489795918367347,
        "wake.sensitivity": 0.7586206896551724,
        "wake.specificity": 0.9078498293515358
      },
      {
        "accuracy": 0.6012269938650306,
        "accuracy_3class": 0.6656441717791411,
        "deep.ppv": null,
        "deep.sensitivity": 0.0,
        "deep.specificity": 1.0,
        "kappa_3class": 0.37788437970517175,
        "kappa_4class": 0.27690286474773496,
        "light.ppv": 0.6901408450704225,
        "light.sensitivity": 0.3161290322580645,
        "light.specificity": 0.8713450292397661,
        "macro_f1": 0.35478617284501013,
        "rem.ppv": 0.5816733067729084,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.4166666666666667,
        "wake.ppv": 0.25,
        "wake.sensitivity": 0.25,
        "wake.specificity": 0.9906832298136646
      },
      {
        "accuracy": 0.21978021978021978,
        "accuracy_3class": 0.510989010989011,
        "deep.ppv": 0.03636363636363636,
        "deep.sensitivity": 0.14285714285714285,
        "deep.specificity": 0.6845238095238095,
        "kappa_3class": 0.24389674648742,
        "kappa_4class": 0.06117407730310956,
        "light.ppv": null,
        "light.sensitivity": 0.0,
        "light.specificity": 1.0,
        "macro_f1": 0.12964426877470356,
        "rem.ppv": null,
        "rem.sensitivity": 0.0,
        "rem.specificity": 1.0,
        "wake.ppv": 0.2992125984251969,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.3819444444444444
      },
      {
        "accuracy": 0.3824451410658307,
        "accuracy_3class": 0.44200626959247646,
        "deep.ppv": 0.0,
        "deep.sensitivity": 0.0,
        "deep.specificity": 0.9400630914826499,
        "kappa_3class": 0.1861311776172457,
        "kappa_4class": 0.15192777425405862,
        "light.ppv": 1.0,
        "light.sensitivity": 0.3031674208144796,
        "light.specificity": 1.0,
        "macro_f1": 0.21180555555555555,
        "rem.ppv": 0.23605150214592274,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.32575757575757575,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.7003058103975535,
        "accuracy_3class": 0.7431192660550459,
        "deep.ppv": 0.9444444444444444,
        "deep.sensitivity": 0.7183098591549296,
        "deep.specificity": 0.98828125,
        "kappa_3class": 0.3658987026178494,
        "kappa_4class": 0.5150643887232721,
        "light.ppv": 0.8383233532934131,
        "light.sensitivity": 0.693069306930693,
        "light.specificity": 0.784,
        "macro_f1": 0.6149647140723971,
        "rem.ppv": 0.4393939393939394,
        "rem.sensitivity": 0.6744186046511628,
        "rem.specificity": 0.8697183098591549,
        "wake.ppv": 0.225,
        "wake.sensitivity": 0.8181818181818182,
        "wake.specificity": 0.9018987341772152
      },
      {
        "accuracy": 0.5900621118012422,
        "accuracy_3class": 0.6428571428571429,
        "deep.ppv": 1.0,
        "deep.sensitivity": 0.6792452830188679,
        "deep.specificity": 1.0,
        "kappa_3class": 0.3423202614379086,
        "kappa_4class": 0.3822272608354409,
        "light.ppv": 0.8235294117647058,
        "light.sensitivity": 0.4263959390862944,
        "light.specificity": 0.856,
        "macro_f1": 0.48051069402653623,
        "rem.ppv": 0.3804347826086957,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.5476190476190477,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.728125,
        "accuracy_3class": 0.784375,
        "deep.ppv": null,
        "deep.sensitivity": 0.0,
        "deep.specificity": 1.0,
        "kappa_3class": 0.5029489892395661,
        "kappa_4class": 0.4346748974536004,
        "light.ppv": 0.6753731343283582,
        "light.sensitivity": 1.0,
        "light.specificity": 0.37410071942446044,
        "macro_f1": 0.4647295181288346,
        "rem.ppv": 1.0,
        "rem.sensitivity": 0.46938775510204084,
        "rem.specificity": 1.0,
        "wake.ppv": 1.0,
        "wake.sensitivity": 0.2608695652173913,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.3476923076923077,
        "accuracy_3class": 0.3476923076923077,
        "deep.ppv": null,
        "deep.sensitivity": null,
        "deep.specificity": 1.0,
        "kappa_3class": 0.13637503133617448,
        "kappa_4class": 0.13637503133617448,
        "light.ppv": 1.0,
        "light.sensitivity": 0.3137254901960784,
        "light.specificity": 1.0,
        "macro_f1": 0.26458032418552396,
        "rem.ppv": 0.18773946360153257,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.2318840579710145,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      }
    ],
    "pooled": {
      "accuracy": 0.5912644917767592,
      "accuracy_3class": 0.6505796710703694,
      "ci95": {
        "accuracy": {
          "high": 0.669474885584543,
          "low": 0.4950398191365228,
          "valid_replicates": 2000
        },
        "accuracy_3class": {
          "high": 0.7409549379513838,
          "low": 0.551960665794949,
          "valid_replicates": 2000
        },
        "kappa_3class": {
          "high": 0.47452919448269376,
          "low": 0.2575618838585753,
          "valid_replicates": 2000
        },
        "kappa_4class": {
          "high": 0.42500393218991384,
          "low": 0.23721108125577903,
          "valid_replicates": 2000
        },
        "macro_f1": {
          "high": 0.5761192992153286,
          "low": 0.3639688604301652,
          "valid_replicates": 2000
        }
      },
      "denominators": {
        "accuracy": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "accuracy_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "deep.ppv": {
          "invalid_bootstrap_replicates": 1,
          "n_epochs": 1782,
          "n_subjects": 6
        },
        "deep.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2428,
          "n_subjects": 8
        },
        "deep.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "kappa_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "kappa_4class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "light.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3527,
          "n_subjects": 11
        },
        "light.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "light.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "macro_f1": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "rem.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3527,
          "n_subjects": 11
        },
        "rem.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "rem.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "wake.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2115,
          "n_subjects": 7
        },
        "wake.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "wake.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        }
      },
      "kappa_3class": 0.36692980584595697,
      "kappa_4class": 0.33509628954989035,
      "macro_f1": 0.4957495479870325,
      "stages": {
        "deep": {
          "ci95": {
            "ppv": {
              "high": 0.8051974809516403,
              "low": 0.03844063545150502,
              "valid_replicates": 1999
            },
            "sensitivity": {
              "high": 0.6644203215096977,
              "low": 0.06328780812791472,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9933644675241594,
              "low": 0.911270262296199,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.3941908713692946,
          "predicted_epochs": 241,
          "reference_epochs": 192,
          "sensitivity": 0.4947916666666667,
          "specificity": 0.9584873471708842
        },
        "light": {
          "ci95": {
            "ppv": {
              "high": 0.9142091657265601,
              "low": 0.7447851950795228,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.7016747042691233,
              "low": 0.3967075804534188,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9262766941064186,
              "low": 0.6343559930488865,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.8158730158730159,
          "predicted_epochs": 1575,
          "reference_epochs": 2329,
          "sensitivity": 0.5517389437526835,
          "specificity": 0.7898550724637681
        },
        "rem": {
          "ci95": {
            "ppv": {
              "high": 0.6035303855545733,
              "low": 0.3291210113197485,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.9222915809962441,
              "low": 0.6026895478950273,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.843565495246558,
              "low": 0.5067495622428878,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.45313469894475483,
          "predicted_epochs": 1611,
          "reference_epochs": 941,
          "sensitivity": 0.7757704569606801,
          "specificity": 0.6817196531791907
        },
        "wake": {
          "ci95": {
            "ppv": {
              "high": 0.4135272512625433,
              "low": 0.17613110269360271,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.7090214800604581,
              "low": 0.08292032520325204,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9842225609518522,
              "low": 0.8733113301615166,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.29432624113475175,
          "predicted_epochs": 282,
          "reference_epochs": 247,
          "sensitivity": 0.3360323886639676,
          "specificity": 0.9425187752744079
        }
      }
    },
    "row_percentages": [
      [
        33.60323886639676,
        19.02834008097166,
        0.0,
        47.36842105263158
      ],
      [
        5.839416058394161,
        55.173894375268354,
        6.268784886217261,
        32.71790468012022
      ],
      [
        10.9375,
        38.541666666666664,
        49.479166666666664,
        1.0416666666666667
      ],
      [
        4.463336875664187,
        17.9596174282678,
        0.0,
        77.57704569606801
      ]
    ],
    "row_percentages_3class": [
      [
        33.60323886639676,
        19.02834008097166,
        47.36842105263158
      ],
      [
        6.227687425624752,
        63.46687822292741,
        30.30543435144784
      ],
      [
        4.463336875664187,
        17.9596174282678,
        77.57704569606801
      ]
    ],
    "subject_mean": {
      "accuracy": 0.5782096968640918,
      "accuracy_3class": 0.6462208588148605,
      "ci95": {
        "accuracy": {
          "high": 0.6687109646180245,
          "low": 0.47514862959452187,
          "valid_replicates": 2000
        },
        "accuracy_3class": {
          "high": 0.7362452306239382,
          "low": 0.5508028073182829,
          "valid_replicates": 2000
        },
        "kappa_3class": {
          "high": 0.47036329890559675,
          "low": 0.2715729503934031,
          "valid_replicates": 2000
        },
        "kappa_4class": {
          "high": 0.41019043501764924,
          "low": 0.22941038539466935,
          "valid_replicates": 2000
        },
        "macro_f1": {
          "high": 0.48487742681056734,
          "low": 0.3198039619203149,
          "valid_replicates": 2000
        }
      },
      "denominators": {
        "accuracy": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "accuracy_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "deep.ppv": {
          "invalid_bootstrap_replicates": 1,
          "n_epochs": 1782,
          "n_subjects": 6
        },
        "deep.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2428,
          "n_subjects": 8
        },
        "deep.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "kappa_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "kappa_4class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "light.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3527,
          "n_subjects": 11
        },
        "light.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "light.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "macro_f1": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "rem.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3527,
          "n_subjects": 11
        },
        "rem.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "rem.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "wake.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2115,
          "n_subjects": 7
        },
        "wake.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        },
        "wake.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3709,
          "n_subjects": 12
        }
      },
      "kappa_3class": 0.36498885744574855,
      "kappa_4class": 0.3180568064278313,
      "macro_f1": 0.40605573915006743,
      "stages": {
        "deep": {
          "ci95": {
            "ppv": {
              "high": 0.7495833333333332,
              "low": 0.031339712918660285,
              "valid_replicates": 1999
            },
            "sensitivity": {
              "high": 0.5037845864495145,
              "low": 0.09675396126760565,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9933298938679246,
              "low": 0.8860899575114979,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.3532744260511955,
          "predicted_epochs": 241,
          "reference_epochs": 192,
          "sensitivity": 0.293245980073312,
          "specificity": 0.948348720266857
        },
        "light": {
          "ci95": {
            "ppv": {
              "high": 0.9321334629385071,
              "low": 0.7815547390082845,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.6942139518497918,
              "low": 0.3609558183604546,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9297951722937081,
              "low": 0.6510489923566933,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.8576868379016639,
          "predicted_epochs": 1575,
          "reference_epochs": 2329,
          "sensitivity": 0.5289015721823573,
          "specificity": 0.8017950646842488
        },
        "rem": {
          "ci95": {
            "ppv": {
              "high": 0.7495336175673691,
              "low": 0.41041347448104354,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.9074106734890023,
              "low": 0.5480746189747879,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.8466498293791679,
              "low": 0.5237917479369069,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.5848915655179726,
          "predicted_epochs": 1611,
          "reference_epochs": 941,
          "sensitivity": 0.7418992856328263,
          "specificity": 0.6885956247843873
        },
        "wake": {
          "ci95": {
            "ppv": {
              "high": 0.6095564337939896,
              "low": 0.1803615243659059,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.674878469855981,
              "low": 0.18840111194402798,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9846886013640272,
              "low": 0.8098280140489961,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.3542809119729027,
          "predicted_epochs": 282,
          "reference_epochs": 247,
          "sensitivity": 0.4239726727545319,
          "specificity": 0.9189361059636886
        }
      }
    }
  },
  "middle": {
    "counts": [
      [
        132,
        30,
        3,
        34
      ],
      [
        276,
        1208,
        374,
        403
      ],
      [
        68,
        53,
        148,
        3
      ],
      [
        100,
        149,
        52,
        703
      ]
    ],
    "counts_3class": [
      [
        132,
        33,
        34
      ],
      [
        344,
        1783,
        406
      ],
      [
        100,
        201,
        703
      ]
    ],
    "per_subject": [
      {
        "accuracy": 0.4692556634304207,
        "accuracy_3class": 0.5598705501618123,
        "deep.ppv": 0.0,
        "deep.sensitivity": null,
        "deep.specificity": 0.9061488673139159,
        "kappa_3class": 0.2502408563782338,
        "kappa_4class": 0.19240147253342682,
        "light.ppv": 0.9166666666666666,
        "light.sensitivity": 0.3333333333333333,
        "light.specificity": 0.9102564102564102,
        "macro_f1": 0.251010101010101,
        "rem.ppv": 0.3469387755102041,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.46887966804979253,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.6778115501519757,
        "accuracy_3class": 0.8237082066869301,
        "deep.ppv": 0.0,
        "deep.sensitivity": null,
        "deep.specificity": 0.8541033434650456,
        "kappa_3class": 0.6182072829131653,
        "kappa_4class": 0.41934731934731945,
        "light.ppv": 0.8209876543209876,
        "light.sensitivity": 0.6333333333333333,
        "light.specificity": 0.7563025210084033,
        "macro_f1": 0.4904520948164212,
        "rem.ppv": 0.7563025210084033,
        "rem.sensitivity": 0.7563025210084033,
        "rem.specificity": 0.861904761904762,
        "wake.ppv": null,
        "wake.sensitivity": null,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.6448598130841121,
        "accuracy_3class": 0.8317757009345794,
        "deep.ppv": 0.25925925925925924,
        "deep.sensitivity": 0.75,
        "deep.specificity": 0.7952218430034129,
        "kappa_3class": 0.7337572573956317,
        "kappa_4class": 0.5186330093000618,
        "light.ppv": 0.8823529411764706,
        "light.sensitivity": 0.24390243902439024,
        "light.specificity": 0.9797979797979798,
        "macro_f1": 0.5844428890930106,
        "rem.ppv": 0.8040540540540541,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.8564356435643564,
        "wake.ppv": 0.6379310344827587,
        "wake.sensitivity": 0.7254901960784313,
        "wake.specificity": 0.9222222222222223
      },
      {
        "accuracy": 0.48773006134969327,
        "accuracy_3class": 0.5766871165644172,
        "deep.ppv": 0.0,
        "deep.sensitivity": null,
        "deep.specificity": 0.911042944785276,
        "kappa_3class": 0.1936189281233196,
        "kappa_4class": 0.12020038784744667,
        "light.ppv": 0.6863905325443787,
        "light.sensitivity": 0.5523809523809524,
        "light.specificity": 0.5431034482758621,
        "macro_f1": 0.27202468540694136,
        "rem.ppv": 0.5454545454545454,
        "rem.sensitivity": 0.3652173913043478,
        "rem.specificity": 0.8341232227488151,
        "wake.ppv": 0.0196078431372549,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.8461538461538461
      },
      {
        "accuracy": 0.33126934984520123,
        "accuracy_3class": 0.6563467492260062,
        "deep.ppv": 0.20100502512562815,
        "deep.sensitivity": 1.0,
        "deep.specificity": 0.4381625441696113,
        "kappa_3class": -0.00724820901812049,
        "kappa_4class": 0.1367696914206528,
        "light.ppv": 0.8591549295774648,
        "light.sensitivity": 0.2863849765258216,
        "light.specificity": 0.9090909090909091,
        "macro_f1": 0.24025670243423639,
        "rem.ppv": null,
        "rem.sensitivity": 0.0,
        "rem.specificity": 1.0,
        "wake.ppv": 0.11320754716981132,
        "wake.sensitivity": 0.75,
        "wake.specificity": 0.8507936507936508
      },
      {
        "accuracy": 0.7675840978593272,
        "accuracy_3class": 0.8899082568807339,
        "deep.ppv": 0.0,
        "deep.sensitivity": null,
        "deep.specificity": 0.8776758409785933,
        "kappa_3class": 0.8135571745327842,
        "kappa_4class": 0.6470888952002273,
        "light.ppv": 0.9491525423728814,
        "light.sensitivity": 0.6153846153846154,
        "light.specificity": 0.9586206896551724,
        "macro_f1": 0.6202768432856742,
        "rem.ppv": 0.8333333333333334,
        "rem.sensitivity": 0.9905660377358491,
        "rem.specificity": 0.9049773755656109,
        "wake.ppv": 0.7906976744186046,
        "wake.sensitivity": 0.8717948717948718,
        "wake.specificity": 0.96875
      },
      {
        "accuracy": 0.0851063829787234,
        "accuracy_3class": 0.23404255319148937,
        "deep.ppv": 0.3488372093023256,
        "deep.sensitivity": 0.19736842105263158,
        "deep.specificity": 0.75,
        "kappa_3class": 0.08068459657701711,
        "kappa_4class": -0.00993191329876944,
        "light.ppv": 1.0,
        "light.sensitivity": 0.017241379310344827,
        "light.specificity": 1.0,
        "macro_f1": 0.07149978635522006,
        "rem.ppv": null,
        "rem.sensitivity": 0.0,
        "rem.specificity": 1.0,
        "wake.ppv": 0.0,
        "wake.sensitivity": null,
        "wake.specificity": 0.23404255319148937
      },
      {
        "accuracy": 0.478125,
        "accuracy_3class": 0.525,
        "deep.ppv": 0.16666666666666666,
        "deep.sensitivity": 0.5,
        "deep.specificity": 0.9522292993630573,
        "kappa_3class": 0.20621450486324175,
        "kappa_4class": 0.18479421545596006,
        "light.ppv": 0.8918918918918919,
        "light.sensitivity": 0.30985915492957744,
        "light.specificity": 0.9252336448598131,
        "macro_f1": 0.3087325783972126,
        "rem.ppv": 0.3684210526315789,
        "rem.sensitivity": 0.9130434782608695,
        "rem.specificity": 0.3684210526315789,
        "wake.ppv": null,
        "wake.sensitivity": 0.0,
        "wake.specificity": 1.0
      },
      {
        "accuracy": 0.4461538461538462,
        "accuracy_3class": 0.5230769230769231,
        "deep.ppv": 0.5434782608695652,
        "deep.sensitivity": 0.8620689655172413,
        "deep.specificity": 0.9290540540540541,
        "kappa_3class": 0.21375058529733107,
        "kappa_4class": 0.23653163499686786,
        "light.ppv": 0.6721311475409836,
        "light.sensitivity": 0.41836734693877553,
        "light.specificity": 0.689922480620155,
        "macro_f1": 0.44388357923796984,
        "rem.ppv": 1.0,
        "rem.sensitivity": 0.3473684210526316,
        "rem.specificity": 1.0,
        "wake.ppv": 0.04032258064516129,
        "wake.sensitivity": 1.0,
        "wake.specificity": 0.628125
      },
      {
        "accuracy": 0.8018575851393189,
        "accuracy_3class": 0.8235294117647058,
        "deep.ppv": 1.0,
        "deep.sensitivity": 0.7307692307692307,
        "deep.specificity": 1.0,
        "kappa_3class": 0.6242346313984815,
        "kappa_4class": 0.6437643247341848,
        "light.ppv": 0.9398907103825137,
        "light.sensitivity": 0.7644444444444445,
        "light.specificity": 0.8877551020408163,
        "macro_f1": 0.7259994572870905,
        "rem.ppv": 0.8787878787878788,
        "rem.sensitivity": 0.9508196721311475,
        "rem.specificity": 0.9694656488549618,
        "wake.ppv": 0.18181818181818182,
        "wake.sensitivity": 0.9090909090909091,
        "wake.specificity": 0.8557692307692307
      },
      {
        "accuracy": 0.83125,
        "accuracy_3class": 0.83125,
        "deep.ppv": null,
        "deep.sensitivity": null,
        "deep.specificity": 1.0,
        "kappa_3class": 0.7094040091483924,
        "kappa_4class": 0.7094040091483924,
        "light.ppv": 0.8804347826086957,
        "light.sensitivity": 0.8950276243093923,
        "light.specificity": 0.841726618705036,
        "macro_f1": 0.7934686184682818,
        "rem.ppv": 0.7386363636363636,
        "rem.sensitivity": 0.8783783783783784,
        "rem.specificity": 0.9065040650406504,
        "wake.ppv": 0.8125,
        "wake.sensitivity": 0.6,
        "wake.specificity": 0.9647058823529412
      },
      {
        "accuracy": 0.8,
        "accuracy_3class": 0.9292307692307692,
        "deep.ppv": 1.0,
        "deep.sensitivity": 0.373134328358209,
        "deep.specificity": 1.0,
        "kappa_3class": 0.7329307942405944,
        "kappa_4class": 0.572454968629832,
        "light.ppv": 0.8235294117647058,
        "light.sensitivity": 0.8949771689497716,
        "light.specificity": 0.6037735849056604,
        "macro_f1": 0.7245078470362497,
        "rem.ppv": 0.6290322580645161,
        "rem.sensitivity": 1.0,
        "rem.specificity": 0.9195804195804196,
        "wake.ppv": null,
        "wake.sensitivity": null,
        "wake.specificity": 1.0
      }
    ],
    "pooled": {
      "accuracy": 0.586456102783726,
      "accuracy_3class": 0.7007494646680942,
      "ci95": {
        "accuracy": {
          "high": 0.6859174350818601,
          "low": 0.47209202984933896,
          "valid_replicates": 2000
        },
        "accuracy_3class": {
          "high": 0.7889936788610518,
          "low": 0.5954565038224625,
          "valid_replicates": 2000
        },
        "kappa_3class": {
          "high": 0.5997000072726076,
          "low": 0.2787067926418258,
          "valid_replicates": 2000
        },
        "kappa_4class": {
          "high": 0.5054493389209389,
          "low": 0.2489296054191537,
          "valid_replicates": 2000
        },
        "macro_f1": {
          "high": 0.5985648040654457,
          "low": 0.3914487391761582,
          "valid_replicates": 2000
        }
      },
      "denominators": {
        "accuracy": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "accuracy_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "deep.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3416,
          "n_subjects": 11
        },
        "deep.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2125,
          "n_subjects": 7
        },
        "deep.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "kappa_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "kappa_4class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "light.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "light.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "light.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "macro_f1": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "rem.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3225,
          "n_subjects": 10
        },
        "rem.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "rem.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "wake.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2453,
          "n_subjects": 8
        },
        "wake.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2894,
          "n_subjects": 9
        },
        "wake.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        }
      },
      "kappa_3class": 0.44943233577703573,
      "kappa_4class": 0.3781862980619035,
      "macro_f1": 0.49923860616400173,
      "stages": {
        "deep": {
          "ci95": {
            "ppv": {
              "high": 0.43343166698616226,
              "low": 0.14811577311577312,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.8757396449704142,
              "low": 0.32463688662716084,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9438348995890826,
              "low": 0.7833724474659363,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.2564991334488735,
          "predicted_epochs": 577,
          "reference_epochs": 272,
          "sensitivity": 0.5441176470588235,
          "specificity": 0.8761547344110855
        },
        "light": {
          "ci95": {
            "ppv": {
              "high": 0.89606097700051,
              "low": 0.7789657402881888,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.6701514531155849,
              "low": 0.4002545249820002,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9203841475912584,
              "low": 0.7551893602522494,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.8388888888888889,
          "predicted_epochs": 1440,
          "reference_epochs": 2261,
          "sensitivity": 0.5342768686421937,
          "specificity": 0.8427118644067797
        },
        "rem": {
          "ci95": {
            "ppv": {
              "high": 0.7915226440399997,
              "low": 0.47764046722649184,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.8796776213931248,
              "low": 0.4963329547040981,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9367967960482009,
              "low": 0.7173554638864086,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.6150481189851269,
          "predicted_epochs": 1143,
          "reference_epochs": 1004,
          "sensitivity": 0.700199203187251,
          "specificity": 0.8389458272327965
        },
        "wake": {
          "ci95": {
            "ppv": {
              "high": 0.5091040209790209,
              "low": 0.06104215848631127,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.803575600801068,
              "low": 0.472198275862069,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9568271770250859,
              "low": 0.7639383845821207,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.22916666666666666,
          "predicted_epochs": 576,
          "reference_epochs": 199,
          "sensitivity": 0.6633165829145728,
          "specificity": 0.8744698897370653
        }
      }
    },
    "row_percentages": [
      [
        66.33165829145729,
        15.075376884422111,
        1.5075376884422111,
        17.08542713567839
      ],
      [
        12.206988058381247,
        53.427686864219375,
        16.541353383458645,
        17.823971693940734
      ],
      [
        25.0,
        19.485294117647058,
        54.411764705882355,
        1.1029411764705883
      ],
      [
        9.9601593625498,
        14.840637450199203,
        5.179282868525896,
        70.0199203187251
      ]
    ],
    "row_percentages_3class": [
      [
        66.33165829145729,
        16.582914572864322,
        17.08542713567839
      ],
      [
        13.580734307145677,
        70.39084090011843,
        16.028424792735887
      ],
      [
        9.9601593625498,
        20.0199203187251,
        70.0199203187251
      ]
    ],
    "subject_mean": {
      "accuracy": 0.5684169458327183,
      "accuracy_3class": 0.6837021864765305,
      "ci95": {
        "accuracy": {
          "high": 0.6825021713271401,
          "low": 0.4377422376617338,
          "valid_replicates": 2000
        },
        "accuracy_3class": {
          "high": 0.7835671864068722,
          "low": 0.5631137674864821,
          "valid_replicates": 2000
        },
        "kappa_3class": {
          "high": 0.5839926185468944,
          "low": 0.2696318012331302,
          "valid_replicates": 2000
        },
        "kappa_4class": {
          "high": 0.49574288895758917,
          "low": 0.23004176764003129,
          "valid_replicates": 2000
        },
        "macro_f1": {
          "high": 0.5853025354388709,
          "low": 0.3358500217520566,
          "valid_replicates": 2000
        }
      },
      "denominators": {
        "accuracy": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "accuracy_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "deep.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3416,
          "n_subjects": 11
        },
        "deep.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2125,
          "n_subjects": 7
        },
        "deep.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "kappa_3class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "kappa_4class": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "light.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "light.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "light.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "macro_f1": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "rem.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3225,
          "n_subjects": 10
        },
        "rem.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "rem.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        },
        "wake.ppv": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2453,
          "n_subjects": 8
        },
        "wake.sensitivity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 2894,
          "n_subjects": 9
        },
        "wake.specificity": {
          "invalid_bootstrap_replicates": 0,
          "n_epochs": 3736,
          "n_subjects": 12
        }
      },
      "kappa_3class": 0.4307793676541727,
      "kappa_4class": 0.36428816794296687,
      "macro_f1": 0.4605462652357008,
      "stages": {
        "deep": {
          "ci95": {
            "ppv": {
              "high": 0.5508094780449345,
              "low": 0.12295940958721495,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.8247402740937222,
              "low": 0.4235852391591533,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9402732694384166,
              "low": 0.7747233863114458,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.319931492838495,
          "predicted_epochs": 577,
          "reference_epochs": 272,
          "sensitivity": 0.630477277956759,
          "specificity": 0.8678032280944139
        },
        "light": {
          "ci95": {
            "ppv": {
              "high": 0.9115353624636063,
              "low": 0.8034784598151598,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.6445378308110133,
              "low": 0.3501310249353104,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9120744764882038,
              "low": 0.7503479508673754,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.8602152675706366,
          "predicted_epochs": 1440,
          "reference_epochs": 2261,
          "sensitivity": 0.49705306407206273,
          "specificity": 0.8337986157680181
        },
        "rem": {
          "ci95": {
            "ppv": {
              "high": 0.8157229942914483,
              "low": 0.5610837017828975,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.8766218620066699,
              "low": 0.45445060927548414,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9361023422930345,
              "low": 0.7213263649926123,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.6900960782480878,
          "predicted_epochs": 1143,
          "reference_epochs": 1004,
          "sensitivity": 0.6834746583226355,
          "specificity": 0.8408576548284125
        },
        "wake": {
          "ci95": {
            "ppv": {
              "high": 0.571426898735099,
              "low": 0.0861146464397836,
              "valid_replicates": 2000
            },
            "sensitivity": {
              "high": 0.8727295180309886,
              "low": 0.38218519225872166,
              "valid_replicates": 2000
            },
            "specificity": {
              "high": 0.9566958075965428,
              "low": 0.7173884298175649,
              "valid_replicates": 2000
            }
          },
          "ppv": 0.32451060770897155,
          "predicted_epochs": 576,
          "reference_epochs": 199,
          "sensitivity": 0.6507084418849124,
          "specificity": 0.8558801987902817
        }
      }
    }
  }
}
```

### sampling_rate

```json
{
  "50": {
    "n_subjects": 12,
    "report": {
      "counts": [
        [
          478,
          137,
          84,
          152
        ],
        [
          645,
          3059,
          1580,
          1237
        ],
        [
          102,
          193,
          1106,
          41
        ],
        [
          195,
          357,
          85,
          1532
        ]
      ],
      "counts_3class": [
        [
          478,
          221,
          152
        ],
        [
          747,
          5938,
          1278
        ],
        [
          195,
          442,
          1532
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.5801047120418849,
          "accuracy_3class": 0.6785340314136126,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9066820276497696,
          "kappa_3class": 0.41298428271098203,
          "kappa_4class": 0.37657908445659966,
          "light.ppv": 0.7852941176470588,
          "light.sensitivity": 0.48545454545454547,
          "light.specificity": 0.8197530864197531,
          "macro_f1": 0.5319943465501822,
          "rem.ppv": 0.5875,
          "rem.sensitivity": 0.6416382252559727,
          "rem.specificity": 0.8006042296072508,
          "wake.ppv": 0.17857142857142858,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8763440860215054
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5540816326530612,
          "accuracy_3class": 0.8153061224489796,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7427027027027027,
          "kappa_3class": 0.664942076044435,
          "kappa_4class": 0.37627618268090846,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8738317757009346,
          "macro_f1": 0.5548669713043379,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8094534711964549,
          "wake.ppv": 0.7922077922077922,
          "wake.sensitivity": 0.8714285714285714,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.5252100840336135,
          "accuracy_3class": 0.6607142857142857,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28577666700733045,
          "kappa_4class": 0.33304814160389357,
          "light.ppv": 0.7586206896551724,
          "light.sensitivity": 0.41796200345423146,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4996850191447699,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1482889733840304,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7513873473917869
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5543933054393305,
          "accuracy_3class": 0.7144351464435147,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.3820853329671449,
          "kappa_4class": 0.32193275869819665,
          "light.ppv": 0.8415841584158416,
          "light.sensitivity": 0.5448717948717948,
          "light.specificity": 0.8072289156626506,
          "macro_f1": 0.447523362586662,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.24444444444444444,
          "wake.sensitivity": 0.12643678160919541,
          "wake.specificity": 0.9608745684695051
        }
      ],
      "pooled": {
        "accuracy": 0.5622325412000364,
        "accuracy_3class": 0.7236638441227351,
        "ci95": {
          "accuracy": {
            "high": 0.6125604298358145,
            "low": 0.503862285360966,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7687020958410721,
            "low": 0.6717617707047854,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5324102274959185,
            "low": 0.363045722053846,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.43546927763461646,
            "low": 0.312972700312577,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5861669747712205,
            "low": 0.4776833283680292,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.44839210063000984,
        "kappa_4class": 0.37469428634882124,
        "macro_f1": 0.532195494018929,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8722229383820164,
                "low": 0.7478922825416962,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166858819830206
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8611691912631289,
                "low": 0.7765996721949298,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5330293199206189,
                "low": 0.4030586750601521,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8984329215443314,
                "low": 0.7821750032940578,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8166043780032034,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.4690998313142156,
            "specificity": 0.846033168982519
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6314513539432992,
                "low": 0.41046038024478476,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5575971588599006,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051973686664111,
                "low": 0.7659199652679233,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5172180958811614,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.7063162747810051,
            "specificity": 0.8377581120943953
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.523802247034495,
                "low": 0.22672192727757087,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6991109536246655,
                "low": 0.42678003191246866,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9600796260801321,
                "low": 0.8339676866347523,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.33661971830985915,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.5616921269095182,
            "specificity": 0.9070272404263718
          }
        }
      },
      "row_percentages": [
        [
          56.169212690951824,
          16.09870740305523,
          9.870740305522915,
          17.861339600470036
        ],
        [
          9.89112099371262,
          46.90998313142156,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.0735090152565885,
          13.384188626907074,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          8.990318118948824,
          16.459197786998615,
          3.9188566159520515,
          70.63162747810051
        ]
      ],
      "row_percentages_3class": [
        [
          56.169212690951824,
          25.969447708578144,
          17.861339600470036
        ],
        [
          9.38088660052744,
          74.56988572146176,
          16.0492276780108
        ],
        [
          8.990318118948824,
          20.378054402950667,
          70.63162747810051
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5513990115964555,
        "accuracy_3class": 0.713780481223139,
        "ci95": {
          "accuracy": {
            "high": 0.6092422553918734,
            "low": 0.4773983065246153,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7652854449027667,
            "low": 0.6482968272363997,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5240843051372504,
            "low": 0.34725550049992393,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4333465012165193,
            "low": 0.2718764195457269,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.579820124953226,
            "low": 0.43266112866909484,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.4358352217495365,
        "kappa_4class": 0.3567030110821469,
        "macro_f1": 0.5140809902818221,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689515805681184,
                "low": 0.7480910080792464,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134342433612017
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8535663992830744,
                "low": 0.6868144612927681,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5360793092197197,
                "low": 0.34219889772681406,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8991312993601563,
                "low": 0.7634971582275285,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7852967007909499,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.44814702583625365,
            "specificity": 0.8392117696377491
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.45382020806898826,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8337107032813608,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102359030095147,
                "low": 0.774170304145213,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5751329315567717,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.6880052307804769,
            "specificity": 0.8435624388581738
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6056207776196879,
                "low": 0.3127879450220885,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7915533000053235,
                "low": 0.48487463577781315,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9607348182233937,
                "low": 0.7842987116040772,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.4560489194542438,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.6442484803653679,
            "specificity": 0.8886992878807592
          }
        }
      }
    }
  }
}
```

### robustness

```json
{
  "drop_60s_blocks_600_1800_3000_etc": {
    "conditional": {
      "counts": [
        [
          0,
          0,
          0,
          0
        ],
        [
          0,
          0,
          0,
          0
        ],
        [
          0,
          0,
          0,
          0
        ],
        [
          0,
          0,
          0,
          0
        ]
      ],
      "counts_3class": [
        [
          0,
          0,
          0
        ],
        [
          0,
          0,
          0
        ],
        [
          0,
          0,
          0
        ]
      ],
      "per_subject": [
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        },
        {
          "accuracy": null,
          "accuracy_3class": null,
          "deep.ppv": null,
          "deep.sensitivity": null,
          "deep.specificity": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "light.ppv": null,
          "light.sensitivity": null,
          "light.specificity": null,
          "macro_f1": null,
          "rem.ppv": null,
          "rem.sensitivity": null,
          "rem.specificity": null,
          "wake.ppv": null,
          "wake.sensitivity": null,
          "wake.specificity": null
        }
      ],
      "pooled": {
        "accuracy": null,
        "accuracy_3class": null,
        "ci95": {
          "accuracy": null,
          "accuracy_3class": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "macro_f1": null
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          }
        },
        "kappa_3class": null,
        "kappa_4class": null,
        "macro_f1": null,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          },
          "light": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          },
          "rem": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          },
          "wake": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          }
        }
      },
      "row_percentages": [
        [
          null,
          null,
          null,
          null
        ],
        [
          null,
          null,
          null,
          null
        ],
        [
          null,
          null,
          null,
          null
        ],
        [
          null,
          null,
          null,
          null
        ]
      ],
      "row_percentages_3class": [
        [
          null,
          null,
          null
        ],
        [
          null,
          null,
          null
        ],
        [
          null,
          null,
          null
        ]
      ],
      "subject_mean": {
        "accuracy": null,
        "accuracy_3class": null,
        "ci95": {
          "accuracy": null,
          "accuracy_3class": null,
          "kappa_3class": null,
          "kappa_4class": null,
          "macro_f1": null
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 2000,
            "n_epochs": 0,
            "n_subjects": 0
          }
        },
        "kappa_3class": null,
        "kappa_4class": null,
        "macro_f1": null,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          },
          "light": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          },
          "rem": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          },
          "wake": {
            "ci95": {
              "ppv": null,
              "sensitivity": null,
              "specificity": null
            },
            "ppv": null,
            "predicted_epochs": 0,
            "reference_epochs": 0,
            "sensitivity": null,
            "specificity": null
          }
        }
      }
    },
    "confusion_4x5": [
      [
        0,
        0,
        0,
        0,
        851
      ],
      [
        0,
        0,
        0,
        0,
        6521
      ],
      [
        0,
        0,
        0,
        0,
        1442
      ],
      [
        0,
        0,
        0,
        0,
        2169
      ]
    ],
    "night_gate_failures": 12,
    "predicted_epochs": 0,
    "reference_epochs": 10983
  },
  "hr_integer_rounding": {
    "conditional": {
      "counts": [
        [
          478,
          137,
          84,
          152
        ],
        [
          645,
          3059,
          1580,
          1237
        ],
        [
          102,
          193,
          1106,
          41
        ],
        [
          195,
          357,
          85,
          1532
        ]
      ],
      "counts_3class": [
        [
          478,
          221,
          152
        ],
        [
          747,
          5938,
          1278
        ],
        [
          195,
          442,
          1532
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.5801047120418849,
          "accuracy_3class": 0.6785340314136126,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9066820276497696,
          "kappa_3class": 0.41298428271098203,
          "kappa_4class": 0.37657908445659966,
          "light.ppv": 0.7852941176470588,
          "light.sensitivity": 0.48545454545454547,
          "light.specificity": 0.8197530864197531,
          "macro_f1": 0.5319943465501822,
          "rem.ppv": 0.5875,
          "rem.sensitivity": 0.6416382252559727,
          "rem.specificity": 0.8006042296072508,
          "wake.ppv": 0.17857142857142858,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8763440860215054
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5540816326530612,
          "accuracy_3class": 0.8153061224489796,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7427027027027027,
          "kappa_3class": 0.664942076044435,
          "kappa_4class": 0.37627618268090846,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8738317757009346,
          "macro_f1": 0.5548669713043379,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8094534711964549,
          "wake.ppv": 0.7922077922077922,
          "wake.sensitivity": 0.8714285714285714,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.5252100840336135,
          "accuracy_3class": 0.6607142857142857,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28577666700733045,
          "kappa_4class": 0.33304814160389357,
          "light.ppv": 0.7586206896551724,
          "light.sensitivity": 0.41796200345423146,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4996850191447699,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1482889733840304,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7513873473917869
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5543933054393305,
          "accuracy_3class": 0.7144351464435147,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.3820853329671449,
          "kappa_4class": 0.32193275869819665,
          "light.ppv": 0.8415841584158416,
          "light.sensitivity": 0.5448717948717948,
          "light.specificity": 0.8072289156626506,
          "macro_f1": 0.447523362586662,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.24444444444444444,
          "wake.sensitivity": 0.12643678160919541,
          "wake.specificity": 0.9608745684695051
        }
      ],
      "pooled": {
        "accuracy": 0.5622325412000364,
        "accuracy_3class": 0.7236638441227351,
        "ci95": {
          "accuracy": {
            "high": 0.6125604298358145,
            "low": 0.503862285360966,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7687020958410721,
            "low": 0.6717617707047854,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5324102274959185,
            "low": 0.363045722053846,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.43546927763461646,
            "low": 0.312972700312577,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5861669747712205,
            "low": 0.4776833283680292,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.44839210063000984,
        "kappa_4class": 0.37469428634882124,
        "macro_f1": 0.532195494018929,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8722229383820164,
                "low": 0.7478922825416962,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166858819830206
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8611691912631289,
                "low": 0.7765996721949298,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5330293199206189,
                "low": 0.4030586750601521,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8984329215443314,
                "low": 0.7821750032940578,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8166043780032034,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.4690998313142156,
            "specificity": 0.846033168982519
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6314513539432992,
                "low": 0.41046038024478476,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5575971588599006,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051973686664111,
                "low": 0.7659199652679233,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5172180958811614,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.7063162747810051,
            "specificity": 0.8377581120943953
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.523802247034495,
                "low": 0.22672192727757087,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6991109536246655,
                "low": 0.42678003191246866,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9600796260801321,
                "low": 0.8339676866347523,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.33661971830985915,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.5616921269095182,
            "specificity": 0.9070272404263718
          }
        }
      },
      "row_percentages": [
        [
          56.169212690951824,
          16.09870740305523,
          9.870740305522915,
          17.861339600470036
        ],
        [
          9.89112099371262,
          46.90998313142156,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.0735090152565885,
          13.384188626907074,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          8.990318118948824,
          16.459197786998615,
          3.9188566159520515,
          70.63162747810051
        ]
      ],
      "row_percentages_3class": [
        [
          56.169212690951824,
          25.969447708578144,
          17.861339600470036
        ],
        [
          9.38088660052744,
          74.56988572146176,
          16.0492276780108
        ],
        [
          8.990318118948824,
          20.378054402950667,
          70.63162747810051
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5513990115964555,
        "accuracy_3class": 0.713780481223139,
        "ci95": {
          "accuracy": {
            "high": 0.6092422553918734,
            "low": 0.4773983065246153,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7652854449027667,
            "low": 0.6482968272363997,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5240843051372504,
            "low": 0.34725550049992393,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4333465012165193,
            "low": 0.2718764195457269,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.579820124953226,
            "low": 0.43266112866909484,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.4358352217495365,
        "kappa_4class": 0.3567030110821469,
        "macro_f1": 0.5140809902818221,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689515805681184,
                "low": 0.7480910080792464,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134342433612017
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8535663992830744,
                "low": 0.6868144612927681,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5360793092197197,
                "low": 0.34219889772681406,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8991312993601563,
                "low": 0.7634971582275285,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7852967007909499,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.44814702583625365,
            "specificity": 0.8392117696377491
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.45382020806898826,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8337107032813608,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102359030095147,
                "low": 0.774170304145213,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5751329315567717,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.6880052307804769,
            "specificity": 0.8435624388581738
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6056207776196879,
                "low": 0.3127879450220885,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7915533000053235,
                "low": 0.48487463577781315,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9607348182233937,
                "low": 0.7842987116040772,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.4560489194542438,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.6442484803653679,
            "specificity": 0.8886992878807592
          }
        }
      }
    },
    "confusion_4x5": [
      [
        478,
        137,
        84,
        152,
        0
      ],
      [
        645,
        3059,
        1580,
        1237,
        0
      ],
      [
        102,
        193,
        1106,
        41,
        0
      ],
      [
        195,
        357,
        85,
        1532,
        0
      ]
    ],
    "night_gate_failures": 0,
    "predicted_epochs": 10983,
    "reference_epochs": 10983
  },
  "hr_offset_+5": {
    "conditional": {
      "counts": [
        [
          478,
          137,
          84,
          152
        ],
        [
          645,
          3059,
          1580,
          1237
        ],
        [
          102,
          193,
          1106,
          41
        ],
        [
          195,
          357,
          85,
          1532
        ]
      ],
      "counts_3class": [
        [
          478,
          221,
          152
        ],
        [
          747,
          5938,
          1278
        ],
        [
          195,
          442,
          1532
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.5801047120418849,
          "accuracy_3class": 0.6785340314136126,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9066820276497696,
          "kappa_3class": 0.41298428271098203,
          "kappa_4class": 0.37657908445659966,
          "light.ppv": 0.7852941176470588,
          "light.sensitivity": 0.48545454545454547,
          "light.specificity": 0.8197530864197531,
          "macro_f1": 0.5319943465501822,
          "rem.ppv": 0.5875,
          "rem.sensitivity": 0.6416382252559727,
          "rem.specificity": 0.8006042296072508,
          "wake.ppv": 0.17857142857142858,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8763440860215054
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5540816326530612,
          "accuracy_3class": 0.8153061224489796,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7427027027027027,
          "kappa_3class": 0.664942076044435,
          "kappa_4class": 0.37627618268090846,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8738317757009346,
          "macro_f1": 0.5548669713043379,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8094534711964549,
          "wake.ppv": 0.7922077922077922,
          "wake.sensitivity": 0.8714285714285714,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.5252100840336135,
          "accuracy_3class": 0.6607142857142857,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28577666700733045,
          "kappa_4class": 0.33304814160389357,
          "light.ppv": 0.7586206896551724,
          "light.sensitivity": 0.41796200345423146,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4996850191447699,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1482889733840304,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7513873473917869
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5543933054393305,
          "accuracy_3class": 0.7144351464435147,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.3820853329671449,
          "kappa_4class": 0.32193275869819665,
          "light.ppv": 0.8415841584158416,
          "light.sensitivity": 0.5448717948717948,
          "light.specificity": 0.8072289156626506,
          "macro_f1": 0.447523362586662,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.24444444444444444,
          "wake.sensitivity": 0.12643678160919541,
          "wake.specificity": 0.9608745684695051
        }
      ],
      "pooled": {
        "accuracy": 0.5622325412000364,
        "accuracy_3class": 0.7236638441227351,
        "ci95": {
          "accuracy": {
            "high": 0.6125604298358145,
            "low": 0.503862285360966,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7687020958410721,
            "low": 0.6717617707047854,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5324102274959185,
            "low": 0.363045722053846,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.43546927763461646,
            "low": 0.312972700312577,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5861669747712205,
            "low": 0.4776833283680292,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.44839210063000984,
        "kappa_4class": 0.37469428634882124,
        "macro_f1": 0.532195494018929,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8722229383820164,
                "low": 0.7478922825416962,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166858819830206
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8611691912631289,
                "low": 0.7765996721949298,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5330293199206189,
                "low": 0.4030586750601521,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8984329215443314,
                "low": 0.7821750032940578,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8166043780032034,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.4690998313142156,
            "specificity": 0.846033168982519
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6314513539432992,
                "low": 0.41046038024478476,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5575971588599006,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051973686664111,
                "low": 0.7659199652679233,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5172180958811614,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.7063162747810051,
            "specificity": 0.8377581120943953
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.523802247034495,
                "low": 0.22672192727757087,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6991109536246655,
                "low": 0.42678003191246866,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9600796260801321,
                "low": 0.8339676866347523,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.33661971830985915,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.5616921269095182,
            "specificity": 0.9070272404263718
          }
        }
      },
      "row_percentages": [
        [
          56.169212690951824,
          16.09870740305523,
          9.870740305522915,
          17.861339600470036
        ],
        [
          9.89112099371262,
          46.90998313142156,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.0735090152565885,
          13.384188626907074,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          8.990318118948824,
          16.459197786998615,
          3.9188566159520515,
          70.63162747810051
        ]
      ],
      "row_percentages_3class": [
        [
          56.169212690951824,
          25.969447708578144,
          17.861339600470036
        ],
        [
          9.38088660052744,
          74.56988572146176,
          16.0492276780108
        ],
        [
          8.990318118948824,
          20.378054402950667,
          70.63162747810051
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5513990115964555,
        "accuracy_3class": 0.713780481223139,
        "ci95": {
          "accuracy": {
            "high": 0.6092422553918734,
            "low": 0.4773983065246153,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7652854449027667,
            "low": 0.6482968272363997,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5240843051372504,
            "low": 0.34725550049992393,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4333465012165193,
            "low": 0.2718764195457269,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.579820124953226,
            "low": 0.43266112866909484,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.4358352217495365,
        "kappa_4class": 0.3567030110821469,
        "macro_f1": 0.5140809902818221,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689515805681184,
                "low": 0.7480910080792464,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134342433612017
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8535663992830744,
                "low": 0.6868144612927681,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5360793092197197,
                "low": 0.34219889772681406,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8991312993601563,
                "low": 0.7634971582275285,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7852967007909499,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.44814702583625365,
            "specificity": 0.8392117696377491
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.45382020806898826,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8337107032813608,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102359030095147,
                "low": 0.774170304145213,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5751329315567717,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.6880052307804769,
            "specificity": 0.8435624388581738
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6056207776196879,
                "low": 0.3127879450220885,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7915533000053235,
                "low": 0.48487463577781315,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9607348182233937,
                "low": 0.7842987116040772,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.4560489194542438,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.6442484803653679,
            "specificity": 0.8886992878807592
          }
        }
      }
    },
    "confusion_4x5": [
      [
        478,
        137,
        84,
        152,
        0
      ],
      [
        645,
        3059,
        1580,
        1237,
        0
      ],
      [
        102,
        193,
        1106,
        41,
        0
      ],
      [
        195,
        357,
        85,
        1532,
        0
      ]
    ],
    "night_gate_failures": 0,
    "predicted_epochs": 10983,
    "reference_epochs": 10983
  },
  "hr_offset_-5": {
    "conditional": {
      "counts": [
        [
          478,
          137,
          84,
          152
        ],
        [
          645,
          3059,
          1580,
          1237
        ],
        [
          102,
          193,
          1106,
          41
        ],
        [
          195,
          357,
          85,
          1532
        ]
      ],
      "counts_3class": [
        [
          478,
          221,
          152
        ],
        [
          747,
          5938,
          1278
        ],
        [
          195,
          442,
          1532
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.5801047120418849,
          "accuracy_3class": 0.6785340314136126,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9066820276497696,
          "kappa_3class": 0.41298428271098203,
          "kappa_4class": 0.37657908445659966,
          "light.ppv": 0.7852941176470588,
          "light.sensitivity": 0.48545454545454547,
          "light.specificity": 0.8197530864197531,
          "macro_f1": 0.5319943465501822,
          "rem.ppv": 0.5875,
          "rem.sensitivity": 0.6416382252559727,
          "rem.specificity": 0.8006042296072508,
          "wake.ppv": 0.17857142857142858,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8763440860215054
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5540816326530612,
          "accuracy_3class": 0.8153061224489796,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7427027027027027,
          "kappa_3class": 0.664942076044435,
          "kappa_4class": 0.37627618268090846,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8738317757009346,
          "macro_f1": 0.5548669713043379,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8094534711964549,
          "wake.ppv": 0.7922077922077922,
          "wake.sensitivity": 0.8714285714285714,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.5252100840336135,
          "accuracy_3class": 0.6607142857142857,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28577666700733045,
          "kappa_4class": 0.33304814160389357,
          "light.ppv": 0.7586206896551724,
          "light.sensitivity": 0.41796200345423146,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4996850191447699,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1482889733840304,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7513873473917869
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5543933054393305,
          "accuracy_3class": 0.7144351464435147,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.3820853329671449,
          "kappa_4class": 0.32193275869819665,
          "light.ppv": 0.8415841584158416,
          "light.sensitivity": 0.5448717948717948,
          "light.specificity": 0.8072289156626506,
          "macro_f1": 0.447523362586662,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.24444444444444444,
          "wake.sensitivity": 0.12643678160919541,
          "wake.specificity": 0.9608745684695051
        }
      ],
      "pooled": {
        "accuracy": 0.5622325412000364,
        "accuracy_3class": 0.7236638441227351,
        "ci95": {
          "accuracy": {
            "high": 0.6125604298358145,
            "low": 0.503862285360966,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7687020958410721,
            "low": 0.6717617707047854,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5324102274959185,
            "low": 0.363045722053846,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.43546927763461646,
            "low": 0.312972700312577,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5861669747712205,
            "low": 0.4776833283680292,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.44839210063000984,
        "kappa_4class": 0.37469428634882124,
        "macro_f1": 0.532195494018929,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8722229383820164,
                "low": 0.7478922825416962,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166858819830206
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8611691912631289,
                "low": 0.7765996721949298,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5330293199206189,
                "low": 0.4030586750601521,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8984329215443314,
                "low": 0.7821750032940578,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8166043780032034,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.4690998313142156,
            "specificity": 0.846033168982519
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6314513539432992,
                "low": 0.41046038024478476,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5575971588599006,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051973686664111,
                "low": 0.7659199652679233,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5172180958811614,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.7063162747810051,
            "specificity": 0.8377581120943953
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.523802247034495,
                "low": 0.22672192727757087,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6991109536246655,
                "low": 0.42678003191246866,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9600796260801321,
                "low": 0.8339676866347523,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.33661971830985915,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.5616921269095182,
            "specificity": 0.9070272404263718
          }
        }
      },
      "row_percentages": [
        [
          56.169212690951824,
          16.09870740305523,
          9.870740305522915,
          17.861339600470036
        ],
        [
          9.89112099371262,
          46.90998313142156,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.0735090152565885,
          13.384188626907074,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          8.990318118948824,
          16.459197786998615,
          3.9188566159520515,
          70.63162747810051
        ]
      ],
      "row_percentages_3class": [
        [
          56.169212690951824,
          25.969447708578144,
          17.861339600470036
        ],
        [
          9.38088660052744,
          74.56988572146176,
          16.0492276780108
        ],
        [
          8.990318118948824,
          20.378054402950667,
          70.63162747810051
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5513990115964555,
        "accuracy_3class": 0.713780481223139,
        "ci95": {
          "accuracy": {
            "high": 0.6092422553918734,
            "low": 0.4773983065246153,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7652854449027667,
            "low": 0.6482968272363997,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5240843051372504,
            "low": 0.34725550049992393,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4333465012165193,
            "low": 0.2718764195457269,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.579820124953226,
            "low": 0.43266112866909484,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.4358352217495365,
        "kappa_4class": 0.3567030110821469,
        "macro_f1": 0.5140809902818221,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689515805681184,
                "low": 0.7480910080792464,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134342433612017
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8535663992830744,
                "low": 0.6868144612927681,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5360793092197197,
                "low": 0.34219889772681406,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8991312993601563,
                "low": 0.7634971582275285,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7852967007909499,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.44814702583625365,
            "specificity": 0.8392117696377491
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.45382020806898826,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8337107032813608,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102359030095147,
                "low": 0.774170304145213,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5751329315567717,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.6880052307804769,
            "specificity": 0.8435624388581738
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6056207776196879,
                "low": 0.3127879450220885,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7915533000053235,
                "low": 0.48487463577781315,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9607348182233937,
                "low": 0.7842987116040772,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.4560489194542438,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.6442484803653679,
            "specificity": 0.8886992878807592
          }
        }
      }
    },
    "confusion_4x5": [
      [
        478,
        137,
        84,
        152,
        0
      ],
      [
        645,
        3059,
        1580,
        1237,
        0
      ],
      [
        102,
        193,
        1106,
        41,
        0
      ],
      [
        195,
        357,
        85,
        1532,
        0
      ]
    ],
    "night_gate_failures": 0,
    "predicted_epochs": 10983,
    "reference_epochs": 10983
  },
  "motion_magnitude_0.95": {
    "conditional": {
      "counts": [
        [
          476,
          137,
          84,
          152
        ],
        [
          645,
          3059,
          1580,
          1237
        ],
        [
          102,
          193,
          1106,
          41
        ],
        [
          190,
          357,
          85,
          1537
        ]
      ],
      "counts_3class": [
        [
          476,
          221,
          152
        ],
        [
          747,
          5938,
          1278
        ],
        [
          190,
          442,
          1537
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.5849056603773585,
          "accuracy_3class": 0.6834381551362684,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9065743944636678,
          "kappa_3class": 0.4195583850431139,
          "kappa_4class": 0.38188779266676476,
          "light.ppv": 0.7852941176470588,
          "light.sensitivity": 0.48545454545454547,
          "light.specificity": 0.8193069306930693,
          "macro_f1": 0.5349907963859946,
          "rem.ppv": 0.5938461538461538,
          "rem.sensitivity": 0.658703071672355,
          "rem.specificity": 0.800302571860817,
          "wake.ppv": 0.1791044776119403,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8817204301075269
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5536261491317671,
          "accuracy_3class": 0.81511746680286,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7424242424242424,
          "kappa_3class": 0.6641337558852741,
          "kappa_4class": 0.37526303108184084,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8735362997658079,
          "macro_f1": 0.554280529831197,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8091715976331361,
          "wake.ppv": 0.7894736842105263,
          "wake.sensitivity": 0.8695652173913043,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.5252100840336135,
          "accuracy_3class": 0.6607142857142857,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28577666700733045,
          "kappa_4class": 0.33304814160389357,
          "light.ppv": 0.7586206896551724,
          "light.sensitivity": 0.41796200345423146,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4996850191447699,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1482889733840304,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7513873473917869
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5543933054393305,
          "accuracy_3class": 0.7144351464435147,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.3820853329671449,
          "kappa_4class": 0.32193275869819665,
          "light.ppv": 0.8415841584158416,
          "light.sensitivity": 0.5448717948717948,
          "light.specificity": 0.8072289156626506,
          "macro_f1": 0.447523362586662,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.24444444444444444,
          "wake.sensitivity": 0.12643678160919541,
          "wake.specificity": 0.9608745684695051
        }
      ],
      "pooled": {
        "accuracy": 0.5626081413350332,
        "accuracy_3class": 0.7240688461888717,
        "ci95": {
          "accuracy": {
            "high": 0.6129158090726076,
            "low": 0.5038178513875752,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.769013604352137,
            "low": 0.6722050457398694,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5330191082380942,
            "low": 0.3635972139741856,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4367994585186902,
            "low": 0.31338492032710435,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5860444591307055,
            "low": 0.4776801718115613,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10068,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10435,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.44898177380729165,
        "kappa_4class": 0.3751180071496507,
        "macro_f1": 0.5325135587031552,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8721846630327551,
                "low": 0.7478670279059587,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166474473215222
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8611691912631289,
                "low": 0.7765996721949298,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5330293199206189,
                "low": 0.4030586750601521,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8983880669287155,
                "low": 0.7821227611102733,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8166043780032034,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.4690998313142156,
            "specificity": 0.8459641255605381
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6317241834847468,
                "low": 0.4116218918350264,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5592950719904051,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051669328360707,
                "low": 0.7658682297446786,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5180316818335019,
            "predicted_epochs": 2967,
            "reference_epochs": 2169,
            "sensitivity": 0.7086214845550945,
            "specificity": 0.8377212891511575
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.5253154196005368,
                "low": 0.2272911608780088,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6968380381643273,
                "low": 0.42618507179054055,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.96054147523249,
                "low": 0.8339676866347523,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.33687190375088466,
            "predicted_epochs": 1413,
            "reference_epochs": 849,
            "sensitivity": 0.5606595995288575,
            "specificity": 0.9075207264113699
          }
        }
      },
      "row_percentages": [
        [
          56.06595995288575,
          16.13663133097762,
          9.89399293286219,
          17.90341578327444
        ],
        [
          9.89112099371262,
          46.90998313142156,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.0735090152565885,
          13.384188626907074,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          8.759797141539881,
          16.459197786998615,
          3.9188566159520515,
          70.86214845550946
        ]
      ],
      "row_percentages_3class": [
        [
          56.06595995288575,
          26.03062426383981,
          17.90341578327444
        ],
        [
          9.38088660052744,
          74.56988572146176,
          16.0492276780108
        ],
        [
          8.759797141539881,
          20.378054402950667,
          70.86214845550946
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5517611336643038,
        "accuracy_3class": 0.7141734368961835,
        "ci95": {
          "accuracy": {
            "high": 0.6095683183476192,
            "low": 0.4777513755407673,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7653993948440864,
            "low": 0.6484774063136951,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5246737185354934,
            "low": 0.347769612227612,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4337955152975141,
            "low": 0.27187446642423174,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5801341073350895,
            "low": 0.43290838931594106,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10068,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10435,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10981,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.43631570359728405,
        "kappa_4class": 0.3570609741330717,
        "macro_f1": 0.5142818243120447,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689191724326196,
                "low": 0.7480763344102249,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134020689058216
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8535663992830744,
                "low": 0.6868144612927681,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5360793092197197,
                "low": 0.34219889772681406,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8991060607906978,
                "low": 0.7634971582275285,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7852967007909499,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.44814702583625365,
            "specificity": 0.8391499669992649
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.4540972332198206,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.834402089846243,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102353157729245,
                "low": 0.7741187031974076,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5757098546336947,
            "predicted_epochs": 2967,
            "reference_epochs": 2169,
            "sensitivity": 0.6894273013151754,
            "specificity": 0.8435138112490278
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6053929352865826,
                "low": 0.3129622964790893,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7912427409991124,
                "low": 0.4845718407467573,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9611490941343093,
                "low": 0.7845252334566056,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.45586549787451425,
            "predicted_epochs": 1413,
            "reference_epochs": 849,
            "sensitivity": 0.6440932008622623,
            "specificity": 0.8891473165545944
          }
        }
      }
    },
    "confusion_4x5": [
      [
        476,
        137,
        84,
        152,
        2
      ],
      [
        645,
        3059,
        1580,
        1237,
        0
      ],
      [
        102,
        193,
        1106,
        41,
        0
      ],
      [
        190,
        357,
        85,
        1537,
        0
      ]
    ],
    "night_gate_failures": 0,
    "predicted_epochs": 10981,
    "reference_epochs": 10983
  },
  "motion_magnitude_1.05": {
    "conditional": {
      "counts": [
        [
          481,
          134,
          84,
          152
        ],
        [
          663,
          3041,
          1580,
          1237
        ],
        [
          105,
          190,
          1106,
          41
        ],
        [
          196,
          357,
          85,
          1531
        ]
      ],
      "counts_3class": [
        [
          481,
          218,
          152
        ],
        [
          768,
          5917,
          1278
        ],
        [
          196,
          442,
          1531
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.574869109947644,
          "accuracy_3class": 0.6732984293193718,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9066820276497696,
          "kappa_3class": 0.4066503905083181,
          "kappa_4class": 0.3712296155991749,
          "light.ppv": 0.7827380952380952,
          "light.sensitivity": 0.4781818181818182,
          "light.specificity": 0.8197530864197531,
          "macro_f1": 0.5276196160857742,
          "rem.ppv": 0.5862068965517241,
          "rem.sensitivity": 0.6382252559726962,
          "rem.specificity": 0.8006042296072508,
          "wake.ppv": 0.1724137931034483,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8709677419354839
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5540816326530612,
          "accuracy_3class": 0.8153061224489796,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7427027027027027,
          "kappa_3class": 0.664942076044435,
          "kappa_4class": 0.37627618268090846,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8738317757009346,
          "macro_f1": 0.5548669713043379,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8094534711964549,
          "wake.ppv": 0.7922077922077922,
          "wake.sensitivity": 0.8714285714285714,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.523109243697479,
          "accuracy_3class": 0.6586134453781513,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28371339275379087,
          "kappa_4class": 0.3311917008646996,
          "light.ppv": 0.7570977917981072,
          "light.sensitivity": 0.41450777202072536,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4984766652264132,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1471698113207547,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7491675915649278
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5449790794979079,
          "accuracy_3class": 0.7018828451882845,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.37345496606961753,
          "kappa_4class": 0.31857396371167934,
          "light.ppv": 0.8497409326424871,
          "light.sensitivity": 0.5256410256410257,
          "light.specificity": 0.8253012048192772,
          "macro_f1": 0.4495299504049769,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.2222222222222222,
          "wake.sensitivity": 0.16091954022988506,
          "wake.specificity": 0.9436133486766398
        }
      ],
      "pooled": {
        "accuracy": 0.5607757443321497,
        "accuracy_3class": 0.7219338978421196,
        "ci95": {
          "accuracy": {
            "high": 0.6114513021773867,
            "low": 0.5028519301336493,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7676700856251695,
            "low": 0.669373762779128,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5313405153583545,
            "low": 0.36106862529733186,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4342679672347738,
            "low": 0.31216268050472007,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5850560832537307,
            "low": 0.4771214869331755,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.4465143077071282,
        "kappa_4class": 0.37363250159042066,
        "macro_f1": 0.5311049366560595,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8722229383820164,
                "low": 0.7478922825416962,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166858819830206
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8626971684873872,
                "low": 0.7763314261501211,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.529849043570721,
                "low": 0.40075631660239963,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8993311007800094,
                "low": 0.7836636662943577,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8170338527673294,
            "predicted_epochs": 3722,
            "reference_epochs": 6521,
            "sensitivity": 0.46633951847876093,
            "specificity": 0.8473778574630211
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6312974693710318,
                "low": 0.410283643967947,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5563660982538401,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051973686664111,
                "low": 0.7659199652679233,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5170550489699426,
            "predicted_epochs": 2961,
            "reference_epochs": 2169,
            "sensitivity": 0.7058552328261872,
            "specificity": 0.8377581120943953
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.5159194528875378,
                "low": 0.22524535140245824,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6994734799228751,
                "low": 0.43707951801467954,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9570097975389797,
                "low": 0.8319503679370193,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3328719723183391,
            "predicted_epochs": 1445,
            "reference_epochs": 851,
            "sensitivity": 0.5652173913043478,
            "specificity": 0.9048559020923805
          }
        }
      },
      "row_percentages": [
        [
          56.52173913043478,
          15.746180963572268,
          9.870740305522915,
          17.861339600470036
        ],
        [
          10.16715227725809,
          46.63395184787609,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.281553398058253,
          13.176144244105409,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          9.036422314430613,
          16.459197786998615,
          3.9188566159520515,
          70.58552328261872
        ]
      ],
      "row_percentages_3class": [
        [
          56.52173913043478,
          25.616921269095183,
          17.861339600470036
        ],
        [
          9.644606304156724,
          74.30616601783248,
          16.0492276780108
        ],
        [
          9.036422314430613,
          20.378054402950667,
          70.58552328261872
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5500031225654723,
        "accuracy_3class": 0.7121230859160051,
        "ci95": {
          "accuracy": {
            "high": 0.6076457243136152,
            "low": 0.47682901503296904,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7637078568031358,
            "low": 0.6468483607409848,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5227337982699838,
            "low": 0.3454325907664975,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.43261473588277694,
            "low": 0.2714109214090464,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5793061350157038,
            "low": 0.4321706649900489,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.43441626063672567,
        "kappa_4class": 0.3558226190335522,
        "macro_f1": 0.5137829489014513,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689515805681184,
                "low": 0.7480910080792464,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134342433612017
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8541758133690356,
                "low": 0.6867064779149845,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5325577950075123,
                "low": 0.3410027944060977,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9001386168985578,
                "low": 0.7649955027288458,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7856365219543346,
            "predicted_epochs": 3722,
            "reference_epochs": 6521,
            "sensitivity": 0.4456505485081701,
            "specificity": 0.8407177937341347
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.4538148201379538,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8328718095831245,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102359030095147,
                "low": 0.774170304145213,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5750153766978376,
            "predicted_epochs": 2961,
            "reference_epochs": 2169,
            "sensitivity": 0.6877208166735372,
            "specificity": 0.8435624388581738
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6039191376595624,
                "low": 0.30918920348115164,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7915533000053235,
                "low": 0.4891226647777763,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9578175004229718,
                "low": 0.7834182800399191,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.4535906678081206,
            "predicted_epochs": 1445,
            "reference_epochs": 851,
            "sensitivity": 0.6471220435837587,
            "specificity": 0.8866278445719472
          }
        }
      }
    },
    "confusion_4x5": [
      [
        481,
        134,
        84,
        152,
        0
      ],
      [
        663,
        3041,
        1580,
        1237,
        0
      ],
      [
        105,
        190,
        1106,
        41,
        0
      ],
      [
        196,
        357,
        85,
        1531,
        0
      ]
    ],
    "night_gate_failures": 0,
    "predicted_epochs": 10983,
    "reference_epochs": 10983
  },
  "motion_rotation_z_90": {
    "conditional": {
      "counts": [
        [
          478,
          137,
          84,
          152
        ],
        [
          645,
          3059,
          1580,
          1237
        ],
        [
          102,
          193,
          1106,
          41
        ],
        [
          195,
          357,
          85,
          1532
        ]
      ],
      "counts_3class": [
        [
          478,
          221,
          152
        ],
        [
          747,
          5938,
          1278
        ],
        [
          195,
          442,
          1532
        ]
      ],
      "per_subject": [
        {
          "accuracy": 0.49616648411829134,
          "accuracy_3class": 0.6911281489594743,
          "deep.ppv": 0.0,
          "deep.sensitivity": null,
          "deep.specificity": 0.8028477546549836,
          "kappa_3class": 0.30018537343778035,
          "kappa_4class": 0.13932528085973203,
          "light.ppv": 0.7339246119733924,
          "light.sensitivity": 0.4962518740629685,
          "light.specificity": 0.5121951219512195,
          "macro_f1": 0.39483889616756956,
          "rem.ppv": 0.3760330578512397,
          "rem.sensitivity": 0.5260115606936416,
          "rem.specificity": 0.7959459459459459,
          "wake.ppv": 0.775,
          "wake.sensitivity": 0.4246575342465753,
          "wake.specificity": 0.9892857142857143
        },
        {
          "accuracy": 0.6161087866108786,
          "accuracy_3class": 0.7416317991631799,
          "deep.ppv": 0.4805194805194805,
          "deep.sensitivity": 0.7816901408450704,
          "deep.specificity": 0.8525798525798526,
          "kappa_3class": 0.46091538363194706,
          "kappa_4class": 0.4311304525474541,
          "light.ppv": 0.9055374592833876,
          "light.sensitivity": 0.4752136752136752,
          "light.specificity": 0.921832884097035,
          "macro_f1": 0.5673869076683569,
          "rem.ppv": 0.4973958333333333,
          "rem.sensitivity": 0.8681818181818182,
          "rem.specificity": 0.7377717391304348,
          "wake.ppv": 0.2647058823529412,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.9736008447729673
        },
        {
          "accuracy": 0.6712765957446809,
          "accuracy_3class": 0.8638297872340426,
          "deep.ppv": 0.36741214057507987,
          "deep.sensitivity": 0.9126984126984127,
          "deep.specificity": 0.7567567567567568,
          "kappa_3class": 0.7174353121315881,
          "kappa_4class": 0.5401509082676581,
          "light.ppv": 0.9198717948717948,
          "light.sensitivity": 0.5394736842105263,
          "light.specificity": 0.9387254901960784,
          "macro_f1": 0.6709043742552637,
          "rem.ppv": 0.7596153846153846,
          "rem.sensitivity": 0.9753086419753086,
          "rem.specificity": 0.9357326478149101,
          "wake.ppv": 0.6635514018691588,
          "wake.sensitivity": 0.5916666666666667,
          "wake.specificity": 0.9560975609756097
        },
        {
          "accuracy": 0.5801047120418849,
          "accuracy_3class": 0.6785340314136126,
          "deep.ppv": 0.4774193548387097,
          "deep.sensitivity": 0.8505747126436781,
          "deep.specificity": 0.9066820276497696,
          "kappa_3class": 0.41298428271098203,
          "kappa_4class": 0.37657908445659966,
          "light.ppv": 0.7852941176470588,
          "light.sensitivity": 0.48545454545454547,
          "light.specificity": 0.8197530864197531,
          "macro_f1": 0.5319943465501822,
          "rem.ppv": 0.5875,
          "rem.sensitivity": 0.6416382252559727,
          "rem.specificity": 0.8006042296072508,
          "wake.ppv": 0.17857142857142858,
          "wake.sensitivity": 1.0,
          "wake.specificity": 0.8763440860215054
        },
        {
          "accuracy": 0.459375,
          "accuracy_3class": 0.7541666666666667,
          "deep.ppv": 0.19135802469135801,
          "deep.sensitivity": 0.96875,
          "deep.specificity": 0.5451388888888888,
          "kappa_3class": 0.4012764101954256,
          "kappa_4class": 0.2819683612985789,
          "light.ppv": 0.8841698841698842,
          "light.sensitivity": 0.38294314381270905,
          "light.specificity": 0.9171270718232044,
          "macro_f1": 0.4623765770916085,
          "rem.ppv": 0.9701492537313433,
          "rem.sensitivity": 0.3987730061349693,
          "rem.specificity": 0.9974905897114178,
          "wake.ppv": 0.36486486486486486,
          "wake.sensitivity": 0.5242718446601942,
          "wake.specificity": 0.8903150525087514
        },
        {
          "accuracy": 0.5540816326530612,
          "accuracy_3class": 0.8153061224489796,
          "deep.ppv": 0.08812260536398467,
          "deep.sensitivity": 0.41818181818181815,
          "deep.specificity": 0.7427027027027027,
          "kappa_3class": 0.664942076044435,
          "kappa_4class": 0.37627618268090846,
          "light.ppv": 0.7740585774058577,
          "light.sensitivity": 0.3351449275362319,
          "light.specificity": 0.8738317757009346,
          "macro_f1": 0.5548669713043379,
          "rem.ppv": 0.6799007444168734,
          "rem.sensitivity": 0.9042904290429042,
          "rem.specificity": 0.8094534711964549,
          "wake.ppv": 0.7922077922077922,
          "wake.sensitivity": 0.8714285714285714,
          "wake.specificity": 0.9824175824175824
        },
        {
          "accuracy": 0.25274725274725274,
          "accuracy_3class": 0.45054945054945056,
          "deep.ppv": 0.3932038834951456,
          "deep.sensitivity": 0.5192307692307693,
          "deep.specificity": 0.6794871794871795,
          "kappa_3class": 0.1655799168636401,
          "kappa_4class": 0.0667526874512991,
          "light.ppv": 0.3333333333333333,
          "light.sensitivity": 0.01507537688442211,
          "light.specificity": 0.9827089337175793,
          "macro_f1": 0.1852664620884478,
          "rem.ppv": null,
          "rem.sensitivity": 0.0,
          "rem.specificity": 1.0,
          "wake.ppv": 0.16314199395770393,
          "wake.sensitivity": 0.7012987012987013,
          "wake.specificity": 0.4093816631130064
        },
        {
          "accuracy": 0.5373134328358209,
          "accuracy_3class": 0.6300639658848614,
          "deep.ppv": 0.6047904191616766,
          "deep.sensitivity": 0.7829457364341085,
          "deep.specificity": 0.9184177997527813,
          "kappa_3class": 0.3393950587466435,
          "kappa_4class": 0.3496226427151831,
          "light.ppv": 0.8705035971223022,
          "light.sensitivity": 0.41509433962264153,
          "light.specificity": 0.8985915492957747,
          "macro_f1": 0.524550680219005,
          "rem.ppv": 0.30151843817787416,
          "rem.sensitivity": 0.9455782312925171,
          "rem.specificity": 0.5929203539823009,
          "wake.ppv": 0.6875,
          "wake.sensitivity": 0.27848101265822783,
          "wake.specificity": 0.9883585564610011
        },
        {
          "accuracy": 0.5252100840336135,
          "accuracy_3class": 0.6607142857142857,
          "deep.ppv": 0.5793357933579336,
          "deep.sensitivity": 0.8674033149171271,
          "deep.specificity": 0.8521400778210116,
          "kappa_3class": 0.28577666700733045,
          "kappa_4class": 0.33304814160389357,
          "light.ppv": 0.7586206896551724,
          "light.sensitivity": 0.41796200345423146,
          "light.specificity": 0.7935656836461126,
          "macro_f1": 0.4996850191447699,
          "rem.ppv": 0.6262626262626263,
          "rem.sensitivity": 0.4397163120567376,
          "rem.specificity": 0.9543773119605425,
          "wake.ppv": 0.1482889733840304,
          "wake.sensitivity": 0.7647058823529411,
          "wake.specificity": 0.7513873473917869
        },
        {
          "accuracy": 0.6561844863731656,
          "accuracy_3class": 0.7547169811320755,
          "deep.ppv": 0.6714285714285714,
          "deep.sensitivity": 0.8245614035087719,
          "deep.specificity": 0.9118773946360154,
          "kappa_3class": 0.5134679217402487,
          "kappa_4class": 0.5076415692556059,
          "light.ppv": 0.8895705521472392,
          "light.sensitivity": 0.5034722222222222,
          "light.specificity": 0.9047619047619048,
          "macro_f1": 0.6386142250758151,
          "rem.ppv": 0.5340501792114696,
          "rem.sensitivity": 0.9430379746835443,
          "rem.specificity": 0.8366834170854272,
          "wake.ppv": 0.33093525179856115,
          "wake.sensitivity": 0.9387755102040817,
          "wake.specificity": 0.8972375690607735
        },
        {
          "accuracy": 0.7138263665594855,
          "accuracy_3class": 0.8102893890675241,
          "deep.ppv": 0.6230366492146597,
          "deep.sensitivity": 0.8380281690140845,
          "deep.specificity": 0.9089759797724399,
          "kappa_3class": 0.5859789255172726,
          "kappa_4class": 0.5560080631506529,
          "light.ppv": 0.7270916334661355,
          "light.sensitivity": 0.7668067226890757,
          "light.specificity": 0.700218818380744,
          "macro_f1": 0.690964061229846,
          "rem.ppv": 0.7215909090909091,
          "rem.sensitivity": 0.6135265700483091,
          "rem.specificity": 0.9325068870523416,
          "wake.ppv": 0.859375,
          "wake.sensitivity": 0.5092592592592593,
          "wake.specificity": 0.9890909090909091
        },
        {
          "accuracy": 0.5543933054393305,
          "accuracy_3class": 0.7144351464435147,
          "deep.ppv": 0.4945652173913043,
          "deep.sensitivity": 0.5796178343949044,
          "deep.specificity": 0.8836045056320401,
          "kappa_3class": 0.3820853329671449,
          "kappa_4class": 0.32193275869819665,
          "light.ppv": 0.8415841584158416,
          "light.sensitivity": 0.5448717948717948,
          "light.specificity": 0.8072289156626506,
          "macro_f1": 0.447523362586662,
          "rem.ppv": 0.2724458204334365,
          "rem.sensitivity": 1.0,
          "rem.specificity": 0.7292626728110599,
          "wake.ppv": 0.24444444444444444,
          "wake.sensitivity": 0.12643678160919541,
          "wake.specificity": 0.9608745684695051
        }
      ],
      "pooled": {
        "accuracy": 0.5622325412000364,
        "accuracy_3class": 0.7236638441227351,
        "ci95": {
          "accuracy": {
            "high": 0.6125604298358145,
            "low": 0.503862285360966,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7687020958410721,
            "low": 0.6717617707047854,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5324102274959185,
            "low": 0.363045722053846,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.43546927763461646,
            "low": 0.312972700312577,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.5861669747712205,
            "low": 0.4776833283680292,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.44839210063000984,
        "kappa_4class": 0.37469428634882124,
        "macro_f1": 0.532195494018929,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5203243718178011,
                "low": 0.2754769763035881,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8503445271072071,
                "low": 0.6695534510470341,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8722229383820164,
                "low": 0.7478922825416962,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.3873905429071804,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7669902912621359,
            "specificity": 0.8166858819830206
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8611691912631289,
                "low": 0.7765996721949298,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5330293199206189,
                "low": 0.4030586750601521,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8984329215443314,
                "low": 0.7821750032940578,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.8166043780032034,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.4690998313142156,
            "specificity": 0.846033168982519
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.6314513539432992,
                "low": 0.41046038024478476,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8269523338911162,
                "low": 0.5575971588599006,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9051973686664111,
                "low": 0.7659199652679233,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5172180958811614,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.7063162747810051,
            "specificity": 0.8377581120943953
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.523802247034495,
                "low": 0.22672192727757087,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.6991109536246655,
                "low": 0.42678003191246866,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9600796260801321,
                "low": 0.8339676866347523,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.33661971830985915,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.5616921269095182,
            "specificity": 0.9070272404263718
          }
        }
      },
      "row_percentages": [
        [
          56.169212690951824,
          16.09870740305523,
          9.870740305522915,
          17.861339600470036
        ],
        [
          9.89112099371262,
          46.90998313142156,
          24.2294126667689,
          18.969483208096918
        ],
        [
          7.0735090152565885,
          13.384188626907074,
          76.69902912621359,
          2.8432732316227463
        ],
        [
          8.990318118948824,
          16.459197786998615,
          3.9188566159520515,
          70.63162747810051
        ]
      ],
      "row_percentages_3class": [
        [
          56.169212690951824,
          25.969447708578144,
          17.861339600470036
        ],
        [
          9.38088660052744,
          74.56988572146176,
          16.0492276780108
        ],
        [
          8.990318118948824,
          20.378054402950667,
          70.63162747810051
        ]
      ],
      "subject_mean": {
        "accuracy": 0.5513990115964555,
        "accuracy_3class": 0.713780481223139,
        "ci95": {
          "accuracy": {
            "high": 0.6092422553918734,
            "low": 0.4773983065246153,
            "valid_replicates": 2000
          },
          "accuracy_3class": {
            "high": 0.7652854449027667,
            "low": 0.6482968272363997,
            "valid_replicates": 2000
          },
          "kappa_3class": {
            "high": 0.5240843051372504,
            "low": 0.34725550049992393,
            "valid_replicates": 2000
          },
          "kappa_4class": {
            "high": 0.4333465012165193,
            "low": 0.2718764195457269,
            "valid_replicates": 2000
          },
          "macro_f1": {
            "high": 0.579820124953226,
            "low": 0.43266112866909484,
            "valid_replicates": 2000
          }
        },
        "denominators": {
          "accuracy": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "accuracy_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "deep.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10070,
            "n_subjects": 11
          },
          "deep.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_3class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "kappa_4class": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "light.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "macro_f1": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10437,
            "n_subjects": 11
          },
          "rem.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "rem.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.ppv": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.sensitivity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          },
          "wake.specificity": {
            "invalid_bootstrap_replicates": 0,
            "n_epochs": 10983,
            "n_subjects": 12
          }
        },
        "kappa_3class": 0.4358352217495365,
        "kappa_4class": 0.3567030110821469,
        "macro_f1": 0.5140809902818221,
        "stages": {
          "deep": {
            "ci95": {
              "ppv": {
                "high": 0.5307540036369596,
                "low": 0.29274727063025496,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8523710661032391,
                "low": 0.6553087188057102,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8689515805681184,
                "low": 0.7480910080792464,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.41426601166982535,
            "predicted_epochs": 2855,
            "reference_epochs": 1442,
            "sensitivity": 0.7585165738062496,
            "specificity": 0.8134342433612017
          },
          "light": {
            "ci95": {
              "ppv": {
                "high": 0.8535663992830744,
                "low": 0.6868144612927681,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.5360793092197197,
                "low": 0.34219889772681406,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.8991312993601563,
                "low": 0.7634971582275285,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.7852967007909499,
            "predicted_epochs": 3746,
            "reference_epochs": 6521,
            "sensitivity": 0.44814702583625365,
            "specificity": 0.8392117696377491
          },
          "rem": {
            "ci95": {
              "ppv": {
                "high": 0.696404039538739,
                "low": 0.45382020806898826,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.8337107032813608,
                "low": 0.5082568223566695,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9102359030095147,
                "low": 0.774170304145213,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.5751329315567717,
            "predicted_epochs": 2962,
            "reference_epochs": 2169,
            "sensitivity": 0.6880052307804769,
            "specificity": 0.8435624388581738
          },
          "wake": {
            "ci95": {
              "ppv": {
                "high": 0.6056207776196879,
                "low": 0.3127879450220885,
                "valid_replicates": 2000
              },
              "sensitivity": {
                "high": 0.7915533000053235,
                "low": 0.48487463577781315,
                "valid_replicates": 2000
              },
              "specificity": {
                "high": 0.9607348182233937,
                "low": 0.7842987116040772,
                "valid_replicates": 2000
              }
            },
            "ppv": 0.4560489194542438,
            "predicted_epochs": 1420,
            "reference_epochs": 851,
            "sensitivity": 0.6442484803653679,
            "specificity": 0.8886992878807592
          }
        }
      }
    },
    "confusion_4x5": [
      [
        478,
        137,
        84,
        152,
        0
      ],
      [
        645,
        3059,
        1580,
        1237,
        0
      ],
      [
        102,
        193,
        1106,
        41,
        0
      ],
      [
        195,
        357,
        85,
        1532,
        0
      ]
    ],
    "night_gate_failures": 0,
    "predicted_epochs": 10983,
    "reference_epochs": 10983
  }
}
```

### subjects

```json
[
  {
    "audit": {
      "eligible_epochs": 913,
      "hr": {
        "gaps_over_15s": 848,
        "interval_p05_p95_s": [
          1.0000299999992421,
          322.02495799999406
        ],
        "max_gap_s": 60978.49608999997,
        "median_interval_s": 5.000029999999242,
        "rows": 6930
      },
      "labels": {
        "gaps_over_15s": 989,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 990
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.019747000002098503,
          0.02026700999977038
        ],
        "max_gap_s": 22752.422675174003,
        "median_interval_s": 0.019991100001789164,
        "rows": 1600000
      },
      "motion_fraction": 0.99996632996633,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19265993265993267,
      "reference_known_stage_minutes": [
        42.0,
        345.5,
        0.0,
        90.0
      ],
      "reference_unscored_minutes": 17.5,
      "signal_eligible_epochs": 948,
      "supported_hr_fraction": 0.9935016835016836,
      "total_epochs": 990,
      "unscored_epochs": 35
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 879,
    "eligible_epochs": 913,
    "subject": "subject_04",
    "total_epochs": 990
  },
  {
    "audit": {
      "eligible_epochs": 956,
      "hr": {
        "gaps_over_15s": 866,
        "interval_p05_p95_s": [
          2.0,
          352.0554535699987
        ],
        "max_gap_s": 54226.26527999999,
        "median_interval_s": 5.000029799997719,
        "rows": 7189
      },
      "labels": {
        "gaps_over_15s": 987,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 988
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.0196509999987029,
          0.020339099999546306
        ],
        "max_gap_s": 219.89667799999734,
        "median_interval_s": 0.019987110000329267,
        "rows": 1637000
      },
      "motion_fraction": 0.999561403508772,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19251012145748989,
      "reference_known_stage_minutes": [
        5.0,
        293.0,
        71.0,
        110.0
      ],
      "reference_unscored_minutes": 15.0,
      "signal_eligible_epochs": 986,
      "supported_hr_fraction": 1.0,
      "total_epochs": 988,
      "unscored_epochs": 30
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 877,
    "eligible_epochs": 956,
    "subject": "subject_05",
    "total_epochs": 988
  },
  {
    "audit": {
      "eligible_epochs": 940,
      "hr": {
        "gaps_over_15s": 463,
        "interval_p05_p95_s": [
          2.0,
          207.1875700000237
        ],
        "max_gap_s": 49764.283799900004,
        "median_interval_s": 5.000029800001357,
        "rows": 7012
      },
      "labels": {
        "gaps_over_15s": 968,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 969
      },
      "motion": {
        "gaps_over_15s": 0,
        "interval_p05_p95_s": [
          0.009922982000034608,
          0.0201811999995698
        ],
        "max_gap_s": 0.3667309299999033,
        "median_interval_s": 0.019877910000104748,
        "rows": 1981989
      },
      "motion_fraction": 0.9990368077055384,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19067767457860338,
      "reference_known_stage_minutes": [
        61.5,
        266.5,
        63.0,
        83.0
      ],
      "reference_unscored_minutes": 10.5,
      "signal_eligible_epochs": 961,
      "supported_hr_fraction": 0.9991744066047472,
      "total_epochs": 969,
      "unscored_epochs": 21
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 912,
    "eligible_epochs": 940,
    "subject": "subject_07",
    "total_epochs": 969
  },
  {
    "audit": {
      "eligible_epochs": 955,
      "hr": {
        "gaps_over_15s": 692,
        "interval_p05_p95_s": [
          1.999970189999658,
          263.99990400001843
        ],
        "max_gap_s": 37740.702869999994,
        "median_interval_s": 5.0,
        "rows": 8139
      },
      "labels": {
        "gaps_over_15s": 976,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 977
      },
      "motion": {
        "gaps_over_15s": 0,
        "interval_p05_p95_s": [
          0.010478969999894616,
          0.020131900000706082
        ],
        "max_gap_s": 0.5662378999986686,
        "median_interval_s": 0.019673200000397628,
        "rows": 1796000
      },
      "motion_fraction": 0.9992152848857045,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19379051518253157,
      "reference_known_stage_minutes": [
        12.5,
        276.5,
        43.5,
        146.5
      ],
      "reference_unscored_minutes": 9.5,
      "signal_eligible_epochs": 974,
      "supported_hr_fraction": 1.0,
      "total_epochs": 977,
      "unscored_epochs": 19
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 894,
    "eligible_epochs": 955,
    "subject": "subject_09",
    "total_epochs": 977
  },
  {
    "audit": {
      "eligible_epochs": 960,
      "hr": {
        "gaps_over_15s": 1090,
        "interval_p05_p95_s": [
          1.9999699599999758,
          285.3067329999925
        ],
        "max_gap_s": 34353.65742,
        "median_interval_s": 5.000029999995604,
        "rows": 10936
      },
      "labels": {
        "gaps_over_15s": 969,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 970
      },
      "motion": {
        "gaps_over_15s": 0,
        "interval_p05_p95_s": [
          0.019715999998879852,
          0.020279000000300584
        ],
        "max_gap_s": 0.9793030999971961,
        "median_interval_s": 0.019981800000095973,
        "rows": 1532000
      },
      "motion_fraction": 0.9997594501718213,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19178694158075602,
      "reference_known_stage_minutes": [
        52.0,
        299.0,
        48.0,
        81.5
      ],
      "reference_unscored_minutes": 4.5,
      "signal_eligible_epochs": 969,
      "supported_hr_fraction": 1.0,
      "total_epochs": 970,
      "unscored_epochs": 9
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 932,
    "eligible_epochs": 960,
    "subject": "subject_11",
    "total_epochs": 970
  },
  {
    "audit": {
      "eligible_epochs": 980,
      "hr": {
        "gaps_over_15s": 790,
        "interval_p05_p95_s": [
          1.0,
          14.0
        ],
        "max_gap_s": 33490.40510999999,
        "median_interval_s": 5.0,
        "rows": 16327
      },
      "labels": {
        "gaps_over_15s": 979,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 980
      },
      "motion": {
        "gaps_over_15s": 1,
        "interval_p05_p95_s": [
          0.010320900000806432,
          0.020146845999988727
        ],
        "max_gap_s": 10910.925428162,
        "median_interval_s": 0.019753900000068825,
        "rows": 1750000
      },
      "motion_fraction": 0.9996598639455783,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.1919047619047619,
      "reference_known_stage_minutes": [
        35.0,
        276.0,
        27.5,
        151.5
      ],
      "reference_unscored_minutes": 0.0,
      "signal_eligible_epochs": 980,
      "supported_hr_fraction": 1.0,
      "total_epochs": 980,
      "unscored_epochs": 0
    },
    "complete": true,
    "displayed_complete": false,
    "displayed_epochs": 943,
    "eligible_epochs": 980,
    "subject": "subject_12",
    "total_epochs": 980
  },
  {
    "audit": {
      "eligible_epochs": 546,
      "hr": {
        "gaps_over_15s": 1053,
        "interval_p05_p95_s": [
          2.0,
          419.38716999997814
        ],
        "max_gap_s": 35884.448199999984,
        "median_interval_s": 5.0,
        "rows": 4878
      },
      "labels": {
        "gaps_over_15s": 566,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 567
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.01966906000052404,
          0.02025985000000219
        ],
        "max_gap_s": 122398.07864213,
        "median_interval_s": 0.019964690000051633,
        "rows": 982000
      },
      "motion_fraction": 0.9984126984126984,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19412110523221635,
      "reference_known_stage_minutes": [
        42.5,
        99.5,
        78.0,
        57.0
      ],
      "reference_unscored_minutes": 6.5,
      "signal_eligible_epochs": 559,
      "supported_hr_fraction": 0.9980599647266314,
      "total_epochs": 567,
      "unscored_epochs": 13
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 531,
    "eligible_epochs": 546,
    "subject": "subject_13",
    "total_epochs": 567
  },
  {
    "audit": {
      "eligible_epochs": 938,
      "hr": {
        "gaps_over_15s": 743,
        "interval_p05_p95_s": [
          1.0,
          67.80298506999877
        ],
        "max_gap_s": 56988.18610999998,
        "median_interval_s": 5.0,
        "rows": 12329
      },
      "labels": {
        "gaps_over_15s": 961,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 962
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.010093930000039109,
          0.02013301999977557
        ],
        "max_gap_s": 26224.5817208,
        "median_interval_s": 0.019753900000068825,
        "rows": 1868000
      },
      "motion_fraction": 0.9999653499653499,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19362439362439363,
      "reference_known_stage_minutes": [
        39.5,
        291.5,
        64.5,
        74.0
      ],
      "reference_unscored_minutes": 11.5,
      "signal_eligible_epochs": 961,
      "supported_hr_fraction": 0.9995841995841996,
      "total_epochs": 962,
      "unscored_epochs": 23
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 899,
    "eligible_epochs": 938,
    "subject": "subject_17",
    "total_epochs": 962
  },
  {
    "audit": {
      "eligible_epochs": 952,
      "hr": {
        "gaps_over_15s": 1021,
        "interval_p05_p95_s": [
          2.000030039999854,
          365.6696564999874
        ],
        "max_gap_s": 41554.15022000001,
        "median_interval_s": 5.0,
        "rows": 7113
      },
      "labels": {
        "gaps_over_15s": 981,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 982
      },
      "motion": {
        "gaps_over_15s": 1,
        "interval_p05_p95_s": [
          0.010255099999994854,
          0.020144020001680446
        ],
        "max_gap_s": 24843.468199019997,
        "median_interval_s": 0.0197450999985449,
        "rows": 1826000
      },
      "motion_fraction": 0.9988458927359131,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.193346911065852,
      "reference_known_stage_minutes": [
        26.5,
        290.0,
        90.5,
        70.5
      ],
      "reference_unscored_minutes": 13.5,
      "signal_eligible_epochs": 977,
      "supported_hr_fraction": 1.0,
      "total_epochs": 982,
      "unscored_epochs": 27
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 890,
    "eligible_epochs": 952,
    "subject": "subject_18",
    "total_epochs": 982
  },
  {
    "audit": {
      "eligible_epochs": 954,
      "hr": {
        "gaps_over_15s": 744,
        "interval_p05_p95_s": [
          2.0,
          325.24369799998806
        ],
        "max_gap_s": 59564.28285999998,
        "median_interval_s": 5.0,
        "rows": 6669
      },
      "labels": {
        "gaps_over_15s": 970,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 971
      },
      "motion": {
        "gaps_over_15s": 4,
        "interval_p05_p95_s": [
          0.01975490000040736,
          0.020317999998951564
        ],
        "max_gap_s": 64.3113211000018,
        "median_interval_s": 0.020027870000376424,
        "rows": 1535000
      },
      "motion_fraction": 0.9996223824236182,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19303123927222796,
      "reference_known_stage_minutes": [
        24.5,
        288.0,
        85.5,
        79.5
      ],
      "reference_unscored_minutes": 8.0,
      "signal_eligible_epochs": 970,
      "supported_hr_fraction": 1.0,
      "total_epochs": 971,
      "unscored_epochs": 16
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 902,
    "eligible_epochs": 954,
    "subject": "subject_27",
    "total_epochs": 971
  },
  {
    "audit": {
      "eligible_epochs": 933,
      "hr": {
        "gaps_over_15s": 1615,
        "interval_p05_p95_s": [
          3.0,
          365.0000734999747
        ],
        "max_gap_s": 21851.052609999955,
        "median_interval_s": 5.000029999999242,
        "rows": 7569
      },
      "labels": {
        "gaps_over_15s": 964,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 965
      },
      "motion": {
        "gaps_over_15s": 1,
        "interval_p05_p95_s": [
          0.010468000000400934,
          0.020131999998011452
        ],
        "max_gap_s": 21926.02414295,
        "median_interval_s": 0.019691000001330394,
        "rows": 1825000
      },
      "motion_fraction": 0.9993436960276338,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.191433506044905,
      "reference_known_stage_minutes": [
        55.0,
        238.5,
        71.0,
        103.5
      ],
      "reference_unscored_minutes": 14.5,
      "signal_eligible_epochs": 958,
      "supported_hr_fraction": 0.9991364421416234,
      "total_epochs": 965,
      "unscored_epochs": 29
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 908,
    "eligible_epochs": 933,
    "subject": "subject_28",
    "total_epochs": 965
  },
  {
    "audit": {
      "eligible_epochs": 956,
      "hr": {
        "gaps_over_15s": 1028,
        "interval_p05_p95_s": [
          2.0,
          336.44818754502586
        ],
        "max_gap_s": 47895.611060000025,
        "median_interval_s": 5.000029799997719,
        "rows": 8031
      },
      "labels": {
        "gaps_over_15s": 974,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 975
      },
      "motion": {
        "gaps_over_15s": 1,
        "interval_p05_p95_s": [
          0.01973290000023553,
          0.020304608002152225
        ],
        "max_gap_s": 20.039627080000173,
        "median_interval_s": 0.020008100000268314,
        "rows": 1639000
      },
      "motion_fraction": 0.9987692307692307,
      "night_gate_reasons": [],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.1922735042735043,
      "reference_known_stage_minutes": [
        43.5,
        313.5,
        79.5,
        44.0
      ],
      "reference_unscored_minutes": 7.0,
      "signal_eligible_epochs": 970,
      "supported_hr_fraction": 1.0,
      "total_epochs": 975,
      "unscored_epochs": 14
    },
    "complete": false,
    "displayed_complete": false,
    "displayed_epochs": 923,
    "eligible_epochs": 956,
    "subject": "subject_29",
    "total_epochs": 975
  }
]
```

### excluded

```json
[
  {
    "audit": {
      "eligible_epochs": 678,
      "hr": {
        "gaps_over_15s": 339,
        "interval_p05_p95_s": [
          1.9999698999999964,
          151.63216391499355
        ],
        "max_gap_s": 61544.84544999999,
        "median_interval_s": 5.0,
        "rows": 5539
      },
      "labels": {
        "gaps_over_15s": 951,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 952
      },
      "motion": {
        "gaps_over_15s": 41,
        "interval_p05_p95_s": [
          0.019701010000062524,
          0.020327099999121856
        ],
        "max_gap_s": 19812.65873889,
        "median_interval_s": 0.020004040000003442,
        "rows": 1281000
      },
      "motion_fraction": 0.8225140056022409,
      "night_gate_reasons": [
        "insufficient_stage_hr_coverage",
        "insufficient_stage_motion_coverage",
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.1738095238095238,
      "reference_known_stage_minutes": [
        92.5,
        198.0,
        31.0,
        154.5
      ],
      "reference_unscored_minutes": 0.0,
      "signal_eligible_epochs": 678,
      "supported_hr_fraction": 0.9027310924369748,
      "total_epochs": 952,
      "unscored_epochs": 0
    },
    "reasons": [
      "insufficient_stage_hr_coverage",
      "insufficient_stage_motion_coverage",
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_01"
  },
  {
    "audit": {
      "eligible_epochs": 894,
      "hr": {
        "gaps_over_15s": 875,
        "interval_p05_p95_s": [
          2.0,
          332.0024800000174
        ],
        "max_gap_s": 51480.80073000002,
        "median_interval_s": 5.000029799999993,
        "rows": 6967
      },
      "labels": {
        "gaps_over_15s": 967,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 968
      },
      "motion": {
        "gaps_over_15s": 5,
        "interval_p05_p95_s": [
          0.01961709999886807,
          0.020334299999376526
        ],
        "max_gap_s": 22416.28661995,
        "median_interval_s": 0.020006180000109453,
        "rows": 1557641
      },
      "motion_fraction": 0.953099173553719,
      "night_gate_reasons": [
        "insufficient_stage_motion_coverage",
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19211432506887052,
      "reference_known_stage_minutes": [
        58.5,
        230.0,
        81.5,
        104.0
      ],
      "reference_unscored_minutes": 10.0,
      "signal_eligible_epochs": 895,
      "supported_hr_fraction": 0.9990702479338843,
      "total_epochs": 968,
      "unscored_epochs": 20
    },
    "reasons": [
      "insufficient_stage_motion_coverage",
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_02"
  },
  {
    "audit": {
      "eligible_epochs": 786,
      "hr": {
        "gaps_over_15s": 511,
        "interval_p05_p95_s": [
          2.0,
          10.0
        ],
        "max_gap_s": 130330.62835009999,
        "median_interval_s": 5.0,
        "rows": 12878
      },
      "labels": {
        "gaps_over_15s": 964,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 965
      },
      "motion": {
        "gaps_over_15s": 35,
        "interval_p05_p95_s": [
          0.00976499999887892,
          0.020172900000034133
        ],
        "max_gap_s": 255703.54621390003,
        "median_interval_s": 0.019825930000024528,
        "rows": 1811617
      },
      "motion_fraction": 0.9044905008635579,
      "night_gate_reasons": [
        "insufficient_stage_motion_coverage",
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.1918825561312608,
      "reference_known_stage_minutes": [
        52.5,
        276.0,
        36.0,
        112.0
      ],
      "reference_unscored_minutes": 6.0,
      "signal_eligible_epochs": 797,
      "supported_hr_fraction": 1.0,
      "total_epochs": 965,
      "unscored_epochs": 12
    },
    "reasons": [
      "insufficient_stage_motion_coverage",
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_03"
  },
  {
    "audit": {
      "eligible_epochs": 473,
      "hr": {
        "gaps_over_15s": 1082,
        "interval_p05_p95_s": [
          1.0,
          362.02297699999724
        ],
        "max_gap_s": 42833.56314000001,
        "median_interval_s": 5.000030039999729,
        "rows": 6916
      },
      "labels": {
        "gaps_over_15s": 982,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 983
      },
      "motion": {
        "gaps_over_15s": 67,
        "interval_p05_p95_s": [
          0.010235779999675287,
          0.02017110000087996
        ],
        "max_gap_s": 192.50272920000134,
        "median_interval_s": 0.019762989999890124,
        "rows": 1593022
      },
      "motion_fraction": 0.8414377755171244,
      "night_gate_reasons": [
        "insufficient_stage_motion_coverage",
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.18107833163784334,
      "reference_known_stage_minutes": [
        10.0,
        265.5,
        76.0,
        125.5
      ],
      "reference_unscored_minutes": 14.5,
      "signal_eligible_epochs": 500,
      "supported_hr_fraction": 0.9193964055612072,
      "total_epochs": 983,
      "unscored_epochs": 29
    },
    "reasons": [
      "insufficient_stage_motion_coverage",
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_06"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 968,
        "interval_p05_p95_s": [
          1.000030040000638,
          497.3500419999923
        ],
        "max_gap_s": 44997.67174999998,
        "median_interval_s": 6.0,
        "rows": 3828
      },
      "labels": {
        "gaps_over_15s": 416,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 417
      },
      "motion": {
        "gaps_over_15s": 1,
        "interval_p05_p95_s": [
          0.014277899999797228,
          0.016086099999529323
        ],
        "max_gap_s": 22486.09198715,
        "median_interval_s": 0.015022993100000548,
        "rows": 1096000
      },
      "reference_known_stage_minutes": [
        26.5,
        135.5,
        22.5,
        24.0
      ],
      "reference_unscored_minutes": 0.0,
      "total_epochs": 417,
      "unscored_epochs": 0
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_08"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 1641,
        "interval_p05_p95_s": [
          1.0000239999964833,
          422.4998479999602
        ],
        "max_gap_s": 20748.24756001,
        "median_interval_s": 6.999969999998939,
        "rows": 5178
      },
      "labels": {
        "gaps_over_15s": 509,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 510
      },
      "motion": {
        "gaps_over_15s": 6,
        "interval_p05_p95_s": [
          0.014258859999245033,
          0.01959181000006538
        ],
        "max_gap_s": 22471.57752302,
        "median_interval_s": 0.01503200000115612,
        "rows": 1087256
      },
      "reference_known_stage_minutes": [
        45.5,
        103.5,
        88.5,
        17.5
      ],
      "reference_unscored_minutes": 0.0,
      "total_epochs": 510,
      "unscored_epochs": 0
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_10"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 973,
        "interval_p05_p95_s": [
          1.0,
          438.3248544999913
        ],
        "max_gap_s": 36820.570229999954,
        "median_interval_s": 6.0,
        "rows": 4289
      },
      "labels": {
        "gaps_over_15s": 464,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 465
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.014329190000353265,
          0.02808201859996854
        ],
        "max_gap_s": 22428.74790688,
        "median_interval_s": 0.015077109999765526,
        "rows": 1222000
      },
      "reference_known_stage_minutes": [
        16.5,
        140.0,
        76.0,
        0.0
      ],
      "reference_unscored_minutes": 0.0,
      "total_epochs": 465,
      "unscored_epochs": 0
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_14"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 77,
        "interval_p05_p95_s": [
          2.0,
          9.0
        ],
        "max_gap_s": 17170.2727299,
        "median_interval_s": 5.0,
        "rows": 5774
      },
      "labels": {
        "gaps_over_15s": 977,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 978
      },
      "motion": {
        "gaps_over_15s": 0,
        "interval_p05_p95_s": [
          0.09959579999849666,
          0.10028790999967896
        ],
        "max_gap_s": 10.097893000000113,
        "median_interval_s": 0.0999011999999766,
        "rows": 298000
      },
      "reference_known_stage_minutes": [
        20.0,
        221.5,
        17.0,
        134.5
      ],
      "reference_unscored_minutes": 96.0,
      "total_epochs": 978,
      "unscored_epochs": 192
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_15"
  },
  {
    "audit": {
      "eligible_epochs": 723,
      "hr": {
        "gaps_over_15s": 1050,
        "interval_p05_p95_s": [
          1.9999699999578298,
          328.0000579999993
        ],
        "max_gap_s": 56518.66253000003,
        "median_interval_s": 5.0,
        "rows": 8026
      },
      "labels": {
        "gaps_over_15s": 758,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 759
      },
      "motion": {
        "gaps_over_15s": 4,
        "interval_p05_p95_s": [
          0.01969480951849434,
          0.020348800000647316
        ],
        "max_gap_s": 19650.564641920002,
        "median_interval_s": 0.02001119000010476,
        "rows": 1353000
      },
      "motion_fraction": 0.9954325867369346,
      "night_gate_reasons": [
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19270970575318402,
      "reference_known_stage_minutes": [
        53.5,
        191.0,
        78.5,
        49.0
      ],
      "reference_unscored_minutes": 7.5,
      "signal_eligible_epochs": 738,
      "supported_hr_fraction": 1.0,
      "total_epochs": 759,
      "unscored_epochs": 15
    },
    "reasons": [
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_16"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 821,
        "interval_p05_p95_s": [
          1.0,
          399.4995599999944
        ],
        "max_gap_s": 48491.536640000006,
        "median_interval_s": 5.000030040999945,
        "rows": 4371
      },
      "labels": {
        "gaps_over_15s": 474,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 475
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.013537900000301306,
          0.021105064000130364
        ],
        "max_gap_s": 23443.20937873,
        "median_interval_s": 0.015528900001299917,
        "rows": 1188000
      },
      "reference_known_stage_minutes": [
        9.0,
        78.5,
        69.5,
        80.5
      ],
      "reference_unscored_minutes": 0.0,
      "total_epochs": 475,
      "unscored_epochs": 0
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_19"
  },
  {
    "audit": {
      "eligible_epochs": 110,
      "hr": {
        "gaps_over_15s": 1007,
        "interval_p05_p95_s": [
          2.0,
          600.7108804999816
        ],
        "max_gap_s": 37717.1279402,
        "median_interval_s": 7.0,
        "rows": 2379
      },
      "labels": {
        "gaps_over_15s": 959,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 960
      },
      "motion": {
        "gaps_over_15s": 4,
        "interval_p05_p95_s": [
          0.01000595000004978,
          0.020222187000001668
        ],
        "max_gap_s": 217055.63843017002,
        "median_interval_s": 0.019921064000072874,
        "rows": 422000
      },
      "motion_fraction": 0.13517361111111112,
      "night_gate_reasons": [
        "insufficient_stage_hr_coverage",
        "insufficient_stage_motion_coverage",
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.029027777777777777,
      "reference_known_stage_minutes": [
        102.5,
        194.5,
        66.5,
        109.0
      ],
      "reference_unscored_minutes": 7.5,
      "signal_eligible_epochs": 122,
      "supported_hr_fraction": 0.135,
      "total_epochs": 960,
      "unscored_epochs": 15
    },
    "reasons": [
      "insufficient_stage_hr_coverage",
      "insufficient_stage_motion_coverage",
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_20"
  },
  {
    "audit": {
      "eligible_epochs": 919,
      "hr": {
        "gaps_over_15s": 40,
        "interval_p05_p95_s": [
          1.0,
          9.000030000001061
        ],
        "max_gap_s": 9612.03754022,
        "median_interval_s": 5.0,
        "rows": 6009
      },
      "labels": {
        "gaps_over_15s": 980,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 981
      },
      "motion": {
        "gaps_over_15s": 4,
        "interval_p05_p95_s": [
          0.019715000000360305,
          0.02024602999972558
        ],
        "max_gap_s": 11655.073278945,
        "median_interval_s": 0.01996207999991384,
        "rows": 1567000
      },
      "motion_fraction": 0.9963642541624192,
      "night_gate_reasons": [
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19221882432891607,
      "reference_known_stage_minutes": [
        41.5,
        320.0,
        11.5,
        117.5
      ],
      "reference_unscored_minutes": 0.0,
      "signal_eligible_epochs": 919,
      "supported_hr_fraction": 0.9942235813795447,
      "total_epochs": 981,
      "unscored_epochs": 0
    },
    "reasons": [
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_21"
  },
  {
    "audit": {
      "eligible_epochs": 869,
      "hr": {
        "gaps_over_15s": 804,
        "interval_p05_p95_s": [
          2.0,
          317.0425624750005
        ],
        "max_gap_s": 132680.23845999996,
        "median_interval_s": 5.0,
        "rows": 7037
      },
      "labels": {
        "gaps_over_15s": 964,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 965
      },
      "motion": {
        "gaps_over_15s": 10,
        "interval_p05_p95_s": [
          0.01942399999825284,
          0.020223799998348113
        ],
        "max_gap_s": 418846.43097499997,
        "median_interval_s": 0.019948000001022592,
        "rows": 1654292
      },
      "motion_fraction": 0.9820034542314335,
      "night_gate_reasons": [
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19295336787564768,
      "reference_known_stage_minutes": [
        16.5,
        300.5,
        33.0,
        128.5
      ],
      "reference_unscored_minutes": 4.0,
      "signal_eligible_epochs": 873,
      "supported_hr_fraction": 0.9979274611398964,
      "total_epochs": 965,
      "unscored_epochs": 8
    },
    "reasons": [
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_22"
  },
  {
    "audit": {
      "eligible_epochs": 938,
      "hr": {
        "gaps_over_15s": 28,
        "interval_p05_p95_s": [
          1.9999698999999964,
          9.000030100000004
        ],
        "max_gap_s": 20195.09687017,
        "median_interval_s": 5.0,
        "rows": 6022
      },
      "labels": {
        "gaps_over_15s": 984,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 985
      },
      "motion": {
        "gaps_over_15s": 2,
        "interval_p05_p95_s": [
          0.019722940000065137,
          0.020319900002505165
        ],
        "max_gap_s": 22077.47117595,
        "median_interval_s": 0.02001094800004921,
        "rows": 1590000
      },
      "motion_fraction": 0.9991878172588833,
      "night_gate_reasons": [
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.1914382402707276,
      "reference_known_stage_minutes": [
        14.5,
        263.5,
        96.5,
        103.0
      ],
      "reference_unscored_minutes": 15.0,
      "signal_eligible_epochs": 958,
      "supported_hr_fraction": 0.996751269035533,
      "total_epochs": 985,
      "unscored_epochs": 30
    },
    "reasons": [
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_23"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 119,
        "interval_p05_p95_s": [
          1.0,
          9.999960900000223
        ],
        "max_gap_s": 13329.23263001,
        "median_interval_s": 5.0,
        "rows": 6380
      },
      "labels": {
        "gaps_over_15s": 971,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 972
      },
      "motion": {
        "gaps_over_15s": 3,
        "interval_p05_p95_s": [
          0.09955501959962021,
          0.10026719999950728
        ],
        "max_gap_s": 436.9243220999997,
        "median_interval_s": 0.09988309999971534,
        "rows": 295000
      },
      "reference_known_stage_minutes": [
        47.5,
        224.0,
        24.5,
        148.5
      ],
      "reference_unscored_minutes": 41.5,
      "total_epochs": 972,
      "unscored_epochs": 83
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_24"
  },
  {
    "audit": {
      "eligible_epochs": 888,
      "hr": {
        "gaps_over_15s": 1437,
        "interval_p05_p95_s": [
          2.0,
          396.6106939999995
        ],
        "max_gap_s": 44176.432029999996,
        "median_interval_s": 5.00003000000288,
        "rows": 7156
      },
      "labels": {
        "gaps_over_15s": 948,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 949
      },
      "motion": {
        "gaps_over_15s": 5,
        "interval_p05_p95_s": [
          0.01973110000108136,
          0.020298010000260547
        ],
        "max_gap_s": 80.05890083999998,
        "median_interval_s": 0.020005941000022176,
        "rows": 1456000
      },
      "motion_fraction": 0.9969441517386722,
      "night_gate_reasons": [
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19223744292237444,
      "reference_known_stage_minutes": [
        46.5,
        245.5,
        57.0,
        99.5
      ],
      "reference_unscored_minutes": 26.0,
      "signal_eligible_epochs": 931,
      "supported_hr_fraction": 1.0,
      "total_epochs": 949,
      "unscored_epochs": 52
    },
    "reasons": [
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_25"
  },
  {
    "audit": {
      "eligible_epochs": 722,
      "hr": {
        "gaps_over_15s": 1109,
        "interval_p05_p95_s": [
          1.9999699589999977,
          369.10797749999904
        ],
        "max_gap_s": 44836.01435000001,
        "median_interval_s": 5.000030100000004,
        "rows": 7129
      },
      "labels": {
        "gaps_over_15s": 965,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 966
      },
      "motion": {
        "gaps_over_15s": 17,
        "interval_p05_p95_s": [
          0.010200099997746293,
          0.02013489999808371
        ],
        "max_gap_s": 19323.242435,
        "median_interval_s": 0.019785000000410946,
        "rows": 1685000
      },
      "motion_fraction": 0.9248447204968944,
      "night_gate_reasons": [
        "insufficient_stage_motion_coverage",
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.19089026915113871,
      "reference_known_stage_minutes": [
        39.0,
        251.5,
        51.5,
        131.5
      ],
      "reference_unscored_minutes": 9.5,
      "signal_eligible_epochs": 740,
      "supported_hr_fraction": 0.9988957902001381,
      "total_epochs": 966,
      "unscored_epochs": 19
    },
    "reasons": [
      "insufficient_stage_motion_coverage",
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_26"
  },
  {
    "audit": {
      "hr": {
        "gaps_over_15s": 540,
        "interval_p05_p95_s": [
          1.9999700000007579,
          300.70015600002307
        ],
        "max_gap_s": 39172.03404,
        "median_interval_s": 5.000029799999538,
        "rows": 6346
      },
      "labels": {
        "gaps_over_15s": 944,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 945
      },
      "motion": {
        "gaps_over_15s": 14,
        "interval_p05_p95_s": [
          0.014885199998388998,
          0.0301949999993667
        ],
        "max_gap_s": 24519.59899285,
        "median_interval_s": 0.029930100005003624,
        "rows": 8980334
      },
      "reference_known_stage_minutes": [
        47.0,
        256.5,
        12.5,
        115.0
      ],
      "reference_unscored_minutes": 41.5,
      "total_epochs": 945,
      "unscored_epochs": 83
    },
    "reasons": [
      "motion_sampling_rate_outside_20_or_50_hz"
    ],
    "subject": "subject_30"
  },
  {
    "audit": {
      "eligible_epochs": 626,
      "hr": {
        "gaps_over_15s": 121,
        "interval_p05_p95_s": [
          1.0,
          10.0
        ],
        "max_gap_s": 21810.12910007,
        "median_interval_s": 5.0,
        "rows": 5553
      },
      "labels": {
        "gaps_over_15s": 719,
        "interval_p05_p95_s": [
          30.0,
          30.0
        ],
        "max_gap_s": 30.0,
        "median_interval_s": 30.0,
        "rows": 720
      },
      "motion": {
        "gaps_over_15s": 1,
        "interval_p05_p95_s": [
          0.010596099997201236,
          0.02014000000053784
        ],
        "max_gap_s": 228.49632999999812,
        "median_interval_s": 0.01960509999844362,
        "rows": 1710000
      },
      "motion_fraction": 0.9991203703703704,
      "night_gate_reasons": [
        "insufficient_stage_eligible_epochs"
      ],
      "nominal_motion_hz": 50,
      "observed_hr_fraction": 0.18564814814814815,
      "reference_known_stage_minutes": [
        35.5,
        214.5,
        13.0,
        97.0
      ],
      "reference_unscored_minutes": 0.0,
      "signal_eligible_epochs": 626,
      "supported_hr_fraction": 0.97,
      "total_epochs": 720,
      "unscored_epochs": 0
    },
    "reasons": [
      "insufficient_stage_eligible_epochs"
    ],
    "subject": "subject_31"
  }
]
```

### folds

```json
[
  {
    "held_out": "subject_04",
    "training": {
      "class_counts": [
        778,
        5854,
        1442,
        1996
      ],
      "iterations": 353,
      "max_abs_gradient": 1.8192463797472858e-05,
      "n_epochs": 10070,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_05",
    "training": {
      "class_counts": [
        842,
        5936,
        1300,
        1949
      ],
      "iterations": 338,
      "max_abs_gradient": 1.6036710079686545e-05,
      "n_epochs": 10027,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_07",
    "training": {
      "class_counts": [
        731,
        5989,
        1316,
        2007
      ],
      "iterations": 329,
      "max_abs_gradient": 1.7659816248211113e-05,
      "n_epochs": 10043,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_09",
    "training": {
      "class_counts": [
        826,
        5971,
        1355,
        1876
      ],
      "iterations": 350,
      "max_abs_gradient": 1.5131710723870206e-05,
      "n_epochs": 10028,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_11",
    "training": {
      "class_counts": [
        748,
        5923,
        1346,
        2006
      ],
      "iterations": 336,
      "max_abs_gradient": 1.6478232387956426e-05,
      "n_epochs": 10023,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_12",
    "training": {
      "class_counts": [
        781,
        5969,
        1387,
        1866
      ],
      "iterations": 342,
      "max_abs_gradient": 6.846684598527109e-05,
      "n_epochs": 10003,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_13",
    "training": {
      "class_counts": [
        774,
        6322,
        1286,
        2055
      ],
      "iterations": 580,
      "max_abs_gradient": 2.1434863000657778e-05,
      "n_epochs": 10437,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_17",
    "training": {
      "class_counts": [
        772,
        5938,
        1313,
        2022
      ],
      "iterations": 328,
      "max_abs_gradient": 1.9101374558572193e-05,
      "n_epochs": 10045,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_18",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_18",
    "training": {
      "class_counts": [
        800,
        5942,
        1261,
        2028
      ],
      "iterations": 359,
      "max_abs_gradient": 5.407745688786221e-05,
      "n_epochs": 10031,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_27",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_27",
    "training": {
      "class_counts": [
        802,
        5945,
        1271,
        2011
      ],
      "iterations": 311,
      "max_abs_gradient": 2.7773414000648033e-05,
      "n_epochs": 10029,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_28",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_28",
    "training": {
      "class_counts": [
        743,
        6045,
        1300,
        1962
      ],
      "iterations": 327,
      "max_abs_gradient": 1.6358037320737817e-05,
      "n_epochs": 10050,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_29"
    ]
  },
  {
    "held_out": "subject_29",
    "training": {
      "class_counts": [
        764,
        5897,
        1285,
        2081
      ],
      "iterations": 362,
      "max_abs_gradient": 1.5781458499092293e-05,
      "n_epochs": 10027,
      "n_subjects": 11,
      "solver_message": "CONVERGENCE: RELATIVE REDUCTION OF F <= FACTR*EPSMCH",
      "solver_success": true
    },
    "training_subjects": [
      "subject_04",
      "subject_05",
      "subject_07",
      "subject_09",
      "subject_11",
      "subject_12",
      "subject_13",
      "subject_17",
      "subject_18",
      "subject_27",
      "subject_28"
    ]
  }
]
```

## Prespecified acceptance

Thresholds are Pulso research conventions, not certification. Undefined required metrics fail. The method was not changed after evaluating results.

- FAIL: evaluated subjects: 12 < 20 (or undefined)
- FAIL: signal eligible / total epochs: 0.40362353459997796 < 0.9 (or undefined)
- FAIL: kappa_4class: 0.3567030110821469 < 0.4 (or undefined)
- FAIL: accuracy: 0.5513990115964555 < 0.6 (or undefined)
- FAIL: kappa_3class: 0.4358352217495365 < 0.45 (or undefined)
- FAIL: light.sensitivity: 0.44814702583625365 < 0.5 (or undefined)
- FAIL: deep.ppv: 0.41426601166982535 < 0.45 (or undefined)
- FAIL: wake.complete_pairs: 1 < 10 (or undefined)
- FAIL: wake.loa_low: None; required absolute value <= 60
- FAIL: wake.loa_high: None; required absolute value <= 60
- FAIL: light.complete_pairs: 1 < 10 (or undefined)
- FAIL: light.bias: -156.5; required absolute value <= 20
- FAIL: light.loa_low: None; required absolute value <= 60
- FAIL: light.loa_high: None; required absolute value <= 60
- FAIL: deep.complete_pairs: 1 < 10 (or undefined)
- FAIL: deep.bias: 103.0; required absolute value <= 20
- FAIL: deep.loa_low: None; required absolute value <= 60
- FAIL: deep.loa_high: None; required absolute value <= 60
- FAIL: rem.complete_pairs: 1 < 10 (or undefined)
- FAIL: rem.bias: 50.0; required absolute value <= 20
- FAIL: rem.loa_low: None; required absolute value <= 60
- FAIL: rem.loa_high: None; required absolute value <= 60
- FAIL: tst.complete_pairs: 1 < 10 (or undefined)
- FAIL: tst.loa_low: None; required absolute value <= 90
- FAIL: tst.loa_high: None; required absolute value <= 90
- FAIL: waso.complete_pairs: 1 < 10 (or undefined)
- FAIL: waso.loa_low: None; required absolute value <= 60
- FAIL: waso.loa_high: None; required absolute value <= 60

## Provenance, software and redistribution notice

Training-data attribution applies to this model and distribution: Parameters learned from PhysioNet sleep-accel 1.0.0. Only aggregate learned parameters are distributed as a Produced Work; the source database is not MIT licensed.

Dataset: [Walch 2019, sleep-accel 1.0.0](https://doi.org/10.13026/hmhs-py35). Paper: [Walch et al. 2019](https://doi.org/10.1093/sleep/zsz180). Platform: [Pollard et al. 2026](https://doi.org/10.1038/s44360-026-00096-z). Source licence: [ODC-By-1.0](https://physionet.org/content/sleep-accel/1.0.0/LICENSE.txt). MIT covers Pulso implementation, not source data. Database licence does not expressly classify ML weights or clear independent content rights. No training observations are redistributed.

The dataset was downloaded only by development tooling. Runtime uses installed coefficients only; absent/corrupt/synthetic evidence disables stages. The owner-facing title must remain ‘Estimated sleep stages — experimental’, and low agreement must be disclosed.

### Software and solver settings

```json
{
  "blas": "Build Dependencies:\n  blas:\n    detection method: pkgconfig\n    found: true\n    include directory: /opt/_internal/cpython-3.13.18/lib/python3.13/site-packages/scipy_openblas64/include\n    lib directory: /opt/_internal/cpython-3.13.18/lib/python3.13/site-packages/scipy_openblas64/lib\n    name: scipy-openblas\n    openblas configuration: OpenBLAS 0.3.34.237.2  USE64BITINT DYNAMIC_ARCH NO_AFFINITY\n      Haswell MAX_THREADS=64\n    pc file directory: /project/.openblas\n    version: 0.3.34.237.2\n  lapack:\n    detection method: pkgconfig\n    found: true\n    include directory: /opt/_internal/cpython-3.13.18/lib/python3.13/site-packages/scipy_openblas64/include\n    lib directory: /opt/_internal/cpython-3.13.18/lib/python3.13/site-packages/scipy_openblas64/lib\n    name: scipy-openblas\n    openblas configuration: OpenBLAS 0.3.34.237.2  USE64BITINT DYNAMIC_ARCH NO_AFFINITY\n      Haswell MAX_THREADS=64\n    pc file directory: /project/.openblas\n    version: 0.3.34.237.2\nCompilers:\n  c:\n    commands: cc\n    linker: ld.bfd\n    name: gcc\n    version: 14.2.1\n  c++:\n    commands: c++\n    linker: ld.bfd\n    name: gcc\n    version: 14.2.1\n  cython:\n    commands: cython\n    linker: cython\n    name: cython\n    version: 3.3.1\nMachine Information:\n  build:\n    cpu: x86_64\n    endian: little\n    family: x86_64\n    system: linux\n  host:\n    cpu: x86_64\n    endian: little\n    family: x86_64\n    system: linux\nPython Information:\n  path: /tmp/build-env-bjey6b7g/bin/python\n  version: '3.13'\nSIMD Extensions:\n  baseline:\n  - X86_V2\n  found:\n  - X86_V3\n  not found:\n  - X86_V4\n  - AVX512_ICL\n  - AVX512_SPR\n\n",
  "numpy": "2.5.5",
  "options": {
    "ftol": 0,
    "gtol": 1e-08,
    "maxcor": 10,
    "maxfun": 100000,
    "maxiter": 2000,
    "maxls": 50
  },
  "python": "3.13.16",
  "scipy": "1.18.1",
  "seed": 20261218,
  "solver": "L-BFGS-B",
  "threads": 1
}
```

### Verified source SHA256 manifest

```json
{
  "LICENSE.txt": "86c0ad300f6d380591298bc03652e30b81f65954bbf22435812bcfd46812ab06",
  "heart_rate/1066528_heartrate.txt": "31533209b9a515c331eb41800f676885e652ebda9077794d44ccbfb90342c3e7",
  "heart_rate/1360686_heartrate.txt": "ca7dea5968f0d2776e47144d8ef6b1b7925026fede03df352db02dacb90a2436",
  "heart_rate/1449548_heartrate.txt": "64bcca6fad58fb3af07deb7c83c75ed203ffeb4c56739a818df38b1fa1736c4f",
  "heart_rate/1455390_heartrate.txt": "745b88c668443eec40e3a072b619c899619a07ee524e4e1461f8d82170dcae58",
  "heart_rate/1818471_heartrate.txt": "38a6dff7ab41572123565c2d383e37eda1253b49d859944bfaf25f936d7d672d",
  "heart_rate/2598705_heartrate.txt": "8296752e1e35254089361d4e8061be97c96274f2f39b628eff2771b4f9c31a1e",
  "heart_rate/2638030_heartrate.txt": "b060cfd9e2762e0e8cb9c516de7e22886dd636fcf8143b6d423a3694b8715d96",
  "heart_rate/3509524_heartrate.txt": "e13e97da0d41bfe765b0fe10d73257a03a8b64fdb13d42d277892e3cd29c7f04",
  "heart_rate/3997827_heartrate.txt": "2f936506b0df3addc2b55f7475db9fbe6f7113c0a89cc16fdc325e6c6be116c2",
  "heart_rate/4018081_heartrate.txt": "be430ff7b9253c2c25ba4a1adb627964533c2339f46676b8a4da3c0331ac7987",
  "heart_rate/4314139_heartrate.txt": "7c97fc39acdde127ab2a53b792b59da193ac0b9a8c512cfe94716671418d8c27",
  "heart_rate/4426783_heartrate.txt": "a9d16fd4a08b8ea221e1cb5e9fb09a4482ff0c918690d92e6154744a2e9f9d5a",
  "heart_rate/46343_heartrate.txt": "d4a5607f38f2826bee7bfbfcf547e20f78552500a4dca92d234980b8bb2d2e35",
  "heart_rate/5132496_heartrate.txt": "ecc21fe3c2b69b4b2f219ca3d2ffa87b4d080e83616777965c74366df2f2fdde",
  "heart_rate/5383425_heartrate.txt": "9b6af9046a4c516f948f307e8e130a823b244056ae705e2bb8abd89bb3e76eb8",
  "heart_rate/5498603_heartrate.txt": "5c761d785824a5260b10bcd3db9003cd2e99c2bd2fcc19b33672bb18bf95545d",
  "heart_rate/5797046_heartrate.txt": "b604456fa323da8647a1be531970e9cb1bc2ecbe3332fab3956ee2099e5ab295",
  "heart_rate/6220552_heartrate.txt": "ccd00eb897af251d8f3b318338a5c5f30535666455a38fd7d0d7bb0f43367f97",
  "heart_rate/759667_heartrate.txt": "11acb925eff586d9d52c13518de7ab8f68666cc781d9652798cc1b70f4091ef9",
  "heart_rate/7749105_heartrate.txt": "dc79b8371afdbe00d32e71b7d022a0b5369f5fef3a585c3ab492f2e18912fceb",
  "heart_rate/781756_heartrate.txt": "bff3c34446b48bb0f7b3641385036c84197ca1d10b634d8eb6f3654ef89a03b1",
  "heart_rate/8000685_heartrate.txt": "e55de33f616651c28dde4ab6e39cdcfce09aea71134e6637fab5cfde4470d024",
  "heart_rate/8173033_heartrate.txt": "cf506dd0d701680ecff05f23e56c6ab155b294b5a8d1ff4f68e9e28ca0a36b3c",
  "heart_rate/8258170_heartrate.txt": "9b6916730ed38d5481c0d9bdf139ce9ec6f1a835bd0f090355dc312c76a63729",
  "heart_rate/844359_heartrate.txt": "192549983fab7d0c2ef95e752541c2f333f4c841b9e424f278e771533e7c2467",
  "heart_rate/8530312_heartrate.txt": "b0ca407ad0537f72988564bf6666320ccb52564e2d540d6c25b3cbe51242a4e8",
  "heart_rate/8686948_heartrate.txt": "22d737b6350bed5a70be35530820cd5c62f78847ea50550e131c7255b739f92d",
  "heart_rate/8692923_heartrate.txt": "f4b857aff674373a6a559c407529ff209bc60f238e26c4d18f661c68327c85bd",
  "heart_rate/9106476_heartrate.txt": "ee6a39842ff71e24e5dbd2e8ef12b70ce1afdd026d2e4ab4f378c7d819c12516",
  "heart_rate/9618981_heartrate.txt": "de4da3e112a473d5ae212b302b89b99542580793afc2794388fc49fbd047c731",
  "heart_rate/9961348_heartrate.txt": "9427e712ffb4d2ef3e83e6606f6e2a7fb78b8247de5fb5e16e58453b3708b5c6",
  "labels/1066528_labeled_sleep.txt": "528f424f7c02ba9a72aa7043e92ad070a72fc8ca5dd1bdaf3d7de79d3e181b43",
  "labels/1360686_labeled_sleep.txt": "345c6e658cea863b427da52d5ce39a4ebd168d3b465b9a32afaafc524c2d19d6",
  "labels/1449548_labeled_sleep.txt": "4ebf9e4506841e936a09e3e532e211697385f847d73f3bf779a37833866bc7d0",
  "labels/1455390_labeled_sleep.txt": "e9876130a8e60c7c7922c3cd075998fbe7487110b58717783e2040f1309db453",
  "labels/1818471_labeled_sleep.txt": "fa55e6b7adf687238cc30b6159fe72e18c60fd08d9bf6c3b1c23be9f259dac3a",
  "labels/2598705_labeled_sleep.txt": "57c01fb968a11efe9f6cf856de589bfcc700e8638d656e5746131ce26aee0f2d",
  "labels/2638030_labeled_sleep.txt": "d7ac001ab6596d98bf077648603c1c3f02b04520df62d8040f4c69a1d4c9b0cd",
  "labels/3509524_labeled_sleep.txt": "5355e9ac8f812ef38826fc37332798edba4583e8549516244fa1db1da2d13abd",
  "labels/3997827_labeled_sleep.txt": "cbc17a9fac7d3f45fe80c337b8f028421b4ca0d6d702457fd3ec2ae3b15b1aab",
  "labels/4018081_labeled_sleep.txt": "4021b20889f7ff56bfd24395616214144fd8794a26d7d2e214a00725729241bf",
  "labels/4314139_labeled_sleep.txt": "34c4a7d562bdbe0cfb307dd375597066720c928dfa3238e60fb878c677230db2",
  "labels/4426783_labeled_sleep.txt": "f12cd05a74a91014cbf9df327a54e32aa32ff7fe0c4959be610a32cea1af647d",
  "labels/46343_labeled_sleep.txt": "dcc450e4d04d4ddf39f3d6ed414142328503014ff20c31752a83cb3cb14b8c45",
  "labels/5132496_labeled_sleep.txt": "dcd97ad2dfb659f1ba135f8499ba9b721d12278bf5c480d145cd23d053d934ef",
  "labels/5383425_labeled_sleep.txt": "10af34ea9a31f2284dafa034827e3050c0ea584b71107133e694715c5990df1b",
  "labels/5498603_labeled_sleep.txt": "0bdc0d01ac2317acfb68fc6350e43e52cc4bedbf71884964c0c6d1efc970f404",
  "labels/5797046_labeled_sleep.txt": "65322b3f4809bf0db23d8c2c308e9e420e8dee3c00362e101bc9ed7cebe5a521",
  "labels/6220552_labeled_sleep.txt": "14e849b5a449fc436fdfddd4c72ed4b359482c4e5483e5bcbe2da8ee8f02fdf7",
  "labels/759667_labeled_sleep.txt": "e82238ed85367240b601edcd60802d640b820e1d542cbbbb17f3f0ce23d9d419",
  "labels/7749105_labeled_sleep.txt": "13be3a033e2316561a80f879e8e1a0780154db23346571946ef92b4b715f40cf",
  "labels/781756_labeled_sleep.txt": "afafe3b32980def187f34d8c09dbe88aaf7aae31e6908d9b95ad06d33f4a61c2",
  "labels/8000685_labeled_sleep.txt": "dd7a8d14dbf35c7e56e8391b7de15e30a05fc067427552a7eeb37ec922a90a71",
  "labels/8173033_labeled_sleep.txt": "f2d3fe32311a35161978d6d3bc85c65535e42081eda60948ee6b8cb6c25f1af7",
  "labels/8258170_labeled_sleep.txt": "caee858de45cd29b86cc21503a69e5991bfeeecd534052d03f346a3b049d3b44",
  "labels/844359_labeled_sleep.txt": "a54486d4870231a0c68452eeabbd7d57aabd7acc680c264f3802bdb9a6c65e42",
  "labels/8530312_labeled_sleep.txt": "de1de085634a200f8e30f078035098931d91600cddb3c3e3ffc84f87b4b6b721",
  "labels/8686948_labeled_sleep.txt": "0014bd67a50f729da036bcba954c0938e3dbed63804ac903286932d405777d2d",
  "labels/8692923_labeled_sleep.txt": "2572858c6644e660671236579c6d0f31333b285fe339e73f7c0b6ddf0ef7ff0d",
  "labels/9106476_labeled_sleep.txt": "21911940e6b8b314004d39a039fd4582b7d83bd63b6724d16e28a7e99fc6d629",
  "labels/9618981_labeled_sleep.txt": "68263f683415e11861005d32ff4f6ca1762e26ce519ef84bec9413b2afdb9187",
  "labels/9961348_labeled_sleep.txt": "e40ec17850e67c13e0c8b2e5fff9186777cc31d4d5fed98f144238df75af87ca",
  "motion/1066528_acceleration.txt": "853b212bef01aa63ace0f0c555b3b1c23f2be71e9a4d04de4c8e65f3f9ac98b3",
  "motion/1360686_acceleration.txt": "9f0aa31fd8e061fd24a0f9419ee2e0fb8e8f36088b89113f581ea6cf2be6a126",
  "motion/1449548_acceleration.txt": "c789cb685407f8d9a3fc5064a3d83c4d28ab51d028444dd6be4f40d8d0ccb02a",
  "motion/1455390_acceleration.txt": "3bb8ff976c4ba90b34a9549784892bf8f92d439dcf248f55da72f932564a3fc7",
  "motion/1818471_acceleration.txt": "0332f7f6c614a3c523178be3bca84816c1a07f601dfd3f0ef1c9d922bb909482",
  "motion/2598705_acceleration.txt": "481a5dff2c47933341d92efcc1e24d775bc2b6fe96194a604dd3f48b5570958a",
  "motion/2638030_acceleration.txt": "aa69641c5b95b00e957cd940f99e0d8ea8cae12f5e2547b44839b4baf1b261cc",
  "motion/3509524_acceleration.txt": "9559518fa668cbccd03b60c3acb836ed5a89cb57be5e37e8ecba157f408d24ab",
  "motion/3997827_acceleration.txt": "2bb3792009dd2fba479dc5ffca062d4c4f62bde2f5cf601609dfbf879d205445",
  "motion/4018081_acceleration.txt": "63843270171830acbf8df682cc9ce4cb93da88aec2a380479c152bc3d40bb697",
  "motion/4314139_acceleration.txt": "7623537df91b35c6a8cd5f1d62aaf8b8d8cd287aeb7c82f34a3d3e85fc07453f",
  "motion/4426783_acceleration.txt": "2ab468602b131372990368f5df7db547b5b9a82f5863934d057e5abcc566569c",
  "motion/46343_acceleration.txt": "08c23acebb3610ed2c201637ce1787b5d3646ab3dae4c2771d0dcae428e618e7",
  "motion/5132496_acceleration.txt": "7bc6488b53fc536a482b46cd55185429be5764bd1e3d77d2ec0ab860f0f5b580",
  "motion/5383425_acceleration.txt": "40e461c8b2da44a7cd780cbae28b1d7dbcf7d32d9172898ae94c85e3f69b366e",
  "motion/5498603_acceleration.txt": "bf96f61d3122d7acb7dd5166f5be246bc0892d6991771db01d2f6b9a8d80e7db",
  "motion/5797046_acceleration.txt": "091f6576fae2ce495eed80a0ff91d7dd5d9a4de7261b2898c7fb843e25d61a68",
  "motion/6220552_acceleration.txt": "523f7459ccc981e96588a9ead745f00992fe0a680fde3e3bb281fb20641cf9a1",
  "motion/759667_acceleration.txt": "e1d0a16cb9eee7b151470a5a68bf9f599a94baf50b43927f8c22fa9ffa8d51f7",
  "motion/7749105_acceleration.txt": "eea783b417766e7386639534bbdc2ed6e35827b8b131ad0d1f9536a5e7063c7e",
  "motion/781756_acceleration.txt": "e713127dae509ce68928d2117500d292abfedf044e33339854739912c6beae71",
  "motion/8000685_acceleration.txt": "4539a801542440c18a78663497055eec1b634dc61839a450b9afd35a6dad4cec",
  "motion/8173033_acceleration.txt": "f689a60f7f1d6b5583945104e2f1b055dc3d92566e3f5838960f6419f78c1249",
  "motion/8258170_acceleration.txt": "7f464b9cd84b7d9bc5646ba338ee193ff8631c1ed3782db1edcef1dedb5c452e",
  "motion/844359_acceleration.txt": "64f95ee0b1d5d06ee9bbcdae3a127e9b1fd3d5f1c1140212fb0736d84494967a",
  "motion/8530312_acceleration.txt": "4b8401ca6902072c5c9d2f6d30e8990d4701686a4c9d5d5efe83abcfed3c7f24",
  "motion/8686948_acceleration.txt": "985d1e30d7cfb2e9045335882464338cd7d0afa7b83cce713a8b74eb1580af9a",
  "motion/8692923_acceleration.txt": "c9809f6422f8de6ea11eeab4367178658f896ebfe7aa3a1eaee1c1fc7908e378",
  "motion/9106476_acceleration.txt": "b4698dc20703b88fb8defbf1634e49a5af48d68c61ca3340ec248db49dee4710",
  "motion/9618981_acceleration.txt": "6b45fdd550481c4c6f5618880a1797a68482d9d2a455ffdb9d92ee24f79f5121",
  "motion/9961348_acceleration.txt": "373d469e7ec17473e5dbc8a053abf456958ab97c8bdefa701e6274dc2a5aa4c6"
}
```


## Display confidence on strap data (2026-12-18)

The trained model's posterior probabilities are not calibrated on this strap's
input domain. A large posterior (including 98%) is not evidence of high PSG
agreement; zero predicted REM must not be presented with reassuring confidence.
For nights flagged `domain_shift_unvalidated`, the UI suppresses numeric
confidence in the summary, chart shading, hover readout and table. Stage estimates
remain explicitly experimental, with a low-agreement / uncalibrated-confidence
notice. Raw model probabilities remain available in the API for inspection; no
arbitrary numerical cap or claim of calibration is introduced.

## External validation: DREAMT

Frozen-model evaluation completed 2026-12-20; **indirect validation**, not WHOOP validation.

Source: Wang, Yang, Shetty & Dunn (2026), DREAMT v2.2.0, [DOI 10.13026/3f7y-2d80](https://doi.org/10.13026/3f7y-2d80). Original study: [Wang et al. (2024), PMLR 248:380-396](https://proceedings.mlr.press/v248/wang24a.html). PhysioNet platform: [Pollard et al. (2026), DOI 10.1038/s44360-026-00096-z](https://doi.org/10.1038/s44360-026-00096-z).

### Registered method and inputs

The current bundled `sleep_stage_lr_hmm_v1` was evaluated unchanged: no refit, threshold search, feature change or test-set model selection. All DREAMT subjects were external to its Apple Watch training data. The protocol was written before inference to `dreamt-derived/stages-preregistered.json`, outside the repository. Evaluation checks code, specification, model, manifest and cache hashes. Per-subject confusion matrices, metrics, exclusions and coverage remain in `stages-evaluation-with-f1.json` beside the restricted data; only aggregates appear here.

Model artifact SHA256: `26ca217833faede428f5e275efe1a7d2362f4d985b255d47339da2828cbee346`. Registration file SHA256: `25dda74330115ac46b4b54afff4cfae1eb4c08873fc4d4148ad9c70fc54ec21a`.

DPREP's one-second E4 acceleration vectors (axes divided by 64 to g) feed the unchanged five-second median/norm/orientation-change adapter and 32 features in science.md §6.6. The model does **not** consume activity counts. The supplied 1 Hz E4 HR, already derived from BVP by the device, feeds the unchanged bounded HR adapter. No new BVP peak detector is introduced. Held/resampled IBI cannot recover beat events or RMSSD; neither is a model input. Unsupported values stay missing. E4 resampling/filtering is not established as equivalent to Apple or WHOOP.

Bounds are DPREP's full PSG interval, including initial/terminal wake, aligned to its first non-preparation annotation, keeping complete 30-second epochs. Shared filters are recomputed inside those bounds. PSG maps W→wake, N1/N2→light, N3→deep, R→REM; unknown labels are excluded from scoring only. Inference never uses stage labels, onset or AHI. Recording availability is a wear proxy.

DPREP excludes <4 h recognized PSG, off-grid transitions and structural failures. Primary results additionally require **all frozen runtime night gates**, including original-HR coverage; scoring uses eligible, recognized epochs and Viterbi labels. Displayed results further apply the unchanged posterior ≥0.50 gate. This is conditional classifier agreement, not validation of the automatic sleep window. A diagnostic below includes night-gate failures and is not deployed performance.

Intervals are percentile 95% subject-bootstrap confidence intervals (2,000 draws, seed 20261220), never independent-epoch resampling. Pooled metrics sum confusion cells; subject means weight each defined subject metric equally. Undefined values remain unavailable. Sleep sensitivity equals wake specificity; sleep specificity equals wake sensitivity. Confusion among sleep stages is not a binary error. AHI groups use <5, [5,15), [15,30), ≥30 events/hour; no tuning within groups.

### Coverage and exclusions

Released: 100 subjects, 80,252 full epochs. DPREP excluded 3 subjects; 77,742 epochs remained. Frozen night gates excluded another 0 subjects; 97 passed (77,742 epochs). Primary scored: 77,687; displayed and scored: 73,812.

Exclusion reason counts overlap: {"preparation": {"stage_changes_off_psg_grid": 3}, "night": {}}

Primary scored / released epochs = 96.80%; displayed / primary scored = 95.01%. Agreement on displayed epochs must be read with this abstention denominator.

### Primary agreement

| Metric | Epoch pooled [95% CI] | Subject mean [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1800 [0.1582, 0.2015] | 0.1695 [0.1523, 0.1864] |
| accuracy | 0.3337 [0.3098, 0.3562] | 0.3324 [0.3090, 0.3550] |
| macro_f1 | 0.3321 [0.3095, 0.3540] | 0.2980 [0.2799, 0.3164] |
| wake F1 | 0.5902 [0.5477, 0.6309] | 0.5442 [0.5086, 0.5793] |
| light F1 | 0.2576 [0.2290, 0.2859] | 0.2428 [0.2150, 0.2704] |
| deep F1 | 0.1421 [0.0984, 0.1924] | 0.1135 [0.0786, 0.1525] |
| rem F1 | 0.3385 [0.2927, 0.3832] | 0.2902 [0.2447, 0.3371] |
| Wake sensitivity / sleep specificity | 0.5910 [0.5267, 0.6530] | 0.6130 [0.5672, 0.6577] |
| Wake specificity / sleep sensitivity | 0.8613 [0.8356, 0.8849] | 0.8570 [0.8297, 0.8825] |

Confusion matrix: reference rows and predicted columns in wake/light/deep/REM order.

```text
11565 1899 2366 3737
7479 7494 21266 11102
74 227 2140 259
506 1212 1639 4722
```

### Displayed subset agreement

| Metric | Epoch pooled [95% CI] | Subject mean [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1870 [0.1648, 0.2090] | 0.1757 [0.1581, 0.1927] |
| accuracy | 0.3360 [0.3120, 0.3592] | 0.3349 [0.3111, 0.3579] |
| macro_f1 | 0.3360 [0.3134, 0.3583] | 0.3013 [0.2824, 0.3202] |
| wake F1 | 0.6044 [0.5616, 0.6455] | 0.5559 [0.5204, 0.5919] |
| light F1 | 0.2455 [0.2174, 0.2739] | 0.2336 [0.2057, 0.2612] |
| deep F1 | 0.1451 [0.1009, 0.1963] | 0.1154 [0.0802, 0.1543] |
| rem F1 | 0.3490 [0.3029, 0.3952] | 0.2992 [0.2529, 0.3473] |
| Wake sensitivity / sleep specificity | 0.6090 [0.5434, 0.6712] | 0.6260 [0.5801, 0.6701] |
| Wake specificity / sleep sensitivity | 0.8617 [0.8362, 0.8858] | 0.8574 [0.8303, 0.8829] |

Confusion matrix: reference rows and predicted columns in wake/light/deep/REM order.

```text
11416 1640 2207 3483
7063 6670 20661 10381
70 215 2115 253
482 1045 1512 4599
```

Displayed confusion including abstentions (fifth column = unknown):

```text
11416 1640 2207 3483 863
7063 6670 20661 10381 2574
70 215 2115 253 47
482 1045 1512 4599 442
```

### AHI strata (primary, epoch pooled)

| AHI | Candidate / admitted subjects | Scored epochs | κ [95% CI] | Accuracy [95% CI] |
| --- | --- | --- | --- | --- |
| <5 | 26 / 26 | 20710 | 0.1783 [0.1408, 0.2170] | 0.3258 [0.2846, 0.3657] |
| 5-15 | 22 / 22 | 17999 | 0.1737 [0.1211, 0.2300] | 0.3287 [0.2791, 0.3825] |
| 15-30 | 24 / 24 | 19288 | 0.1780 [0.1415, 0.2187] | 0.3249 [0.2803, 0.3721] |
| ≥30 | 25 / 25 | 19690 | 0.1882 [0.1470, 0.2348] | 0.3550 [0.3102, 0.4029] |
| missing | 0 / 0 | 0 | unavailable | unavailable |

AHI <5: pooled F1 [95% CI]: wake 0.5673 [0.4997, 0.6348]; light 0.2472 [0.1911, 0.3008]; deep 0.1218 [0.0402, 0.2130]; rem 0.3644 [0.2736, 0.4430]. Sleep sensitivity 0.8911 [0.8581, 0.9208]; sleep specificity 0.5109 [0.4140, 0.6249].

AHI 5-15: pooled F1 [95% CI]: wake 0.5738 [0.4650, 0.6713]; light 0.2610 [0.2004, 0.3171]; deep 0.1844 [0.0837, 0.2776]; rem 0.3433 [0.2419, 0.4335]. Sleep sensitivity 0.8842 [0.8357, 0.9212]; sleep specificity 0.5510 [0.3891, 0.7346].

AHI 15-30: pooled F1 [95% CI]: wake 0.6183 [0.5330, 0.6952]; light 0.2250 [0.1662, 0.2868]; deep 0.1281 [0.0504, 0.2177]; rem 0.3570 [0.2557, 0.4615]. Sleep sensitivity 0.8759 [0.8394, 0.9072]; sleep specificity 0.6183 [0.5017, 0.7194].

AHI ≥30: pooled F1 [95% CI]: wake 0.5993 [0.5142, 0.6775]; light 0.2953 [0.2438, 0.3490]; deep 0.1296 [0.0400, 0.2310]; rem 0.2816 [0.2114, 0.3563]. Sleep sensitivity 0.7955 [0.7229, 0.8580]; sleep specificity 0.6924 [0.5946, 0.7777].

### Diagnostic and interpretation

Prespecified diagnostic including night-gate failures: 97 subjects, 77,687 eligible scored epochs; κ 0.1800 [0.1582, 0.2015], accuracy 0.3337 [0.3098, 0.3562]. This does not bypass product gates or justify displaying failed nights.

DREAMT is an apnea-heavy clinical E4 cohort; sensor, population and recording-boundary domain shifts limit transfer. These results cannot establish WHOOP PSG accuracy, calibrate WHOOP probabilities, validate wear detection, or diagnose a disorder. Gate-based exclusions and confidence abstention select easier observations; conditional agreement does not represent the entire cohort. Small AHI strata have uncertain generalization; a singleton empirical bootstrap cannot estimate between-subject uncertainty. No clinical acceptance claim or model promotion follows from this evaluation. Existing UI/API disclosure remains accurate: Apple training/testing, experimental low agreement, WHOOP unvalidated, confidence uncalibrated. No runtime or UI change was needed.

## Sleep window vs PSG (DREAMT)

Completed 2026-12-20. **Indirect validation** on DREAMT v2.2.0 (Wang et al., [DOI 10.13026/3f7y-2d80](https://doi.org/10.13026/3f7y-2d80)), a clinical, apnea-heavy Empatica E4 population. This does not establish WHOOP accuracy.

### Protocol, inputs and estimands

`tools/dreamt/validate_window.py` registered `window-preregistered.json` beside the external cache before computing results. Every admitted subject is held out: no fitting, parameter search or test-set tuning. The evaluator checks code, manifest and NPZ hashes. The original registration and evaluation are retained as `*.initial.json`: after the first run, an amendment only clarified Python types and Optional narrowing. The rerun is numerically identical; no statistical rule, input or threshold changed.

Final registration SHA256: `2dd833593a7738515c8282198a4bfedccb6e99038a26e3e2b5094085d0933ab6`.

Inputs use DPREP's complete recording including preparation, one-second acceleration in g and supplied E4 HR cleaned by the same `clean_hr` as `pipeline.py`. No IBI reconstruction or alternate activity-count model is used. Wear is an availability proxy (finite cleaned HR and all three axes), not measured wear state. All recordings use the partial-day branch. Relative recording zero anchors the minute grid because absolute clock/noon alignment is unavailable. The final incomplete minute is padded unknown; no missing seconds are interpolated. No synthetic daytime observations or filter padding are fabricated.

Unchanged production functions: `find_sleep_window`, `epoch_orientation_changes`, `sleep_wake_minutes(..., allow_partial=True)` with main window plus naps, and `account_sleep`. Their coverage gates, lower-bound TST/WASO and minute/boundary quantization are retained. Date selection in the pipeline cannot be tested without absolute time. This evaluates the recording-length partial-day path, not a 24 h detector.

PSG W is wake; N1/N2/N3/R are sleep; unscored epochs stay unknown. Reference TST is all sleep in the complete scored PSG interval. WASO counts wake between first and last sleep, excluding terminal wake. Window start/end are compared with first PSG sleep start and last PSG sleep end, **not lights-out/out-of-bed**. These are different constructs: a rest opportunity window may legitimately precede sleep onset. Automatic accounting uses the whole detected main window, which may include preparation outside PSG; TST differences therefore include boundary-selection and classification errors. They are not a matched-PSG-mask comparison.

True SOL and time-in-bed efficiency are unavailable: no verified diary/lights-out or rise times. Conditional **proxies** pass PSG recording start/end to `account_sleep` as bed/rise inputs; reference SOL is first PSG sleep minus recording start, and efficiency is PSG TST/recording duration. These proxies do not validate intention to sleep or the app's diary workflow. Missing prerequisites remain null, never zero.

For epoch agreement, each 30 s PSG epoch takes the production minute label at its midpoint. PSG labels are never rounded or majority-voted. This mapping retains the minute rule's lower resolution and unknowns; adjacent PSG epochs are not independent. All admitted recordings enter binary scoring, including the no-main-window recording (nap/outside-window labels follow production behavior). Sensitivity = detected sleep / known PSG sleep; specificity = detected wake / known PSG wake, conditional on known predictions. Coverage includes the abstention denominator.

Differences are Pulso minus PSG. Mean bias, MAE and descriptive limits of agreement (LoA = bias ±1.96 * sample SD, ddof=1) follow [Altman & Bland (1983), DOI 10.2307/2987937](https://doi.org/10.2307/2987937) and [Bland & Altman (1986), DOI 10.1016/S0140-6736(86)90837-8](https://doi.org/10.1016/S0140-6736(86)90837-8). Brackets below are 95% percentile confidence intervals from 2,000 resamples of **subjects**, fixed seed 20261220, separately within each stratum. No epoch bootstrap. LoA assume approximately homogeneous, normal differences; skew, censoring and domain shift weaken that interpretation. They are not individual clinical guarantees or acceptance thresholds. Empty/singleton groups have no sampling CI; singleton LoA are unavailable.

### Coverage and unavailable results

Released 100 subjects; DPREP excluded 3; admitted 97. Main windows: 96/97; one `no_main_candidate`. All 97 returned partial-mode flags, including the failed main candidate. Four admitted recordings have incomplete PSG reference, so whole-night paired metrics are unavailable; 92 have both a main window and complete reference. TST and WASO are available in production accounting for 96, paired against complete PSG for 92. Conditional SOL/efficiency each have 38 paired results. Predicted onset precedes the proxy bed time in 56 recordings (`bed_after_sleep_onset` / `diary_does_not_enclose_sleep`); one has no main candidate, and two further recordings lack complete reference. Overlapping exclusions are not additive.

Recognized PSG epochs: 77,738; known predictions: 77,686; unknown: 52. Only recognized epochs enter binary scoring; duration agreement additionally requires a complete reference and the unchanged accounting gates.

### Duration and boundary agreement

Each cell is estimate [95% CI]. Start <0 means earlier; end >0 means later. Efficiency differences are percentage points; all other differences are minutes.

#### All admitted

| Metric | Paired n | Bias | MAE | Lower LoA | Upper LoA |
| --- | --- | --- | --- | --- | --- |
| TST (min) | 92 | 6.15 [-7.50, 20.21] | 45.79 [36.35, 55.86] | -124.51 [-148.24, -98.83] | 136.81 [103.28, 168.44] |
| SOL proxy (min) | 38 | -4.82 [-10.99, 0.71] | 13.62 [9.78, 18.28] | -40.97 [-54.78, -26.91] | 31.34 [21.62, 38.88] |
| WASO (min) | 92 | 47.40 [35.28, 58.75] | 58.46 [49.05, 67.95] | -65.48 [-85.96, -44.27] | 160.27 [134.28, 183.30] |
| Efficiency proxy (percentage points) | 38 | -5.83 [-10.04, -1.74] | 10.39 [7.29, 13.49] | -31.83 [-38.72, -23.10] | 20.17 [13.85, 25.45] |
| Window start vs PSG sleep onset (min) | 92 | -88.25 [-99.41, -77.43] | 88.97 [78.31, 100.11] | -194.92 [-210.49, -178.23] | 18.42 [0.48, 33.66] |
| Window end vs PSG final awakening (min) | 92 | 3.54 [-1.90, 10.17] | 9.17 [4.12, 15.76] | -56.38 [-79.52, -19.03] | 63.46 [20.89, 97.72] |

#### AHI <5

| Metric | Paired n | Bias | MAE | Lower LoA | Upper LoA |
| --- | --- | --- | --- | --- | --- |
| TST (min) | 25 | 30.82 [6.04, 57.62] | 51.10 [31.25, 74.84] | -104.49 [-139.55, -58.81] | 166.13 [101.92, 220.56] |
| SOL proxy (min) | 8 | -10.11 [-27.30, 1.96] | 14.60 [5.61, 29.46] | -53.47 [-85.26, -11.58] | 33.25 [7.69, 44.07] |
| WASO (min) | 25 | 43.02 [20.88, 64.06] | 58.66 [43.66, 73.96] | -66.76 [-99.85, -25.04] | 152.80 [115.21, 179.56] |
| Efficiency proxy (percentage points) | 8 | -1.71 [-10.71, 7.16] | 9.79 [4.12, 16.10] | -28.66 [-39.84, -7.63] | 25.23 [10.42, 35.46] |
| Window start vs PSG sleep onset (min) | 25 | -99.53 [-121.20, -79.11] | 99.53 [79.11, 121.20] | -209.23 [-232.86, -178.89] | 10.17 [-32.58, 38.91] |
| Window end vs PSG final awakening (min) | 25 | 10.30 [-0.29, 24.51] | 13.01 [2.79, 26.78] | -55.43 [-80.32, -8.45] | 76.02 [7.81, 124.65] |

#### AHI 5-15

| Metric | Paired n | Bias | MAE | Lower LoA | Upper LoA |
| --- | --- | --- | --- | --- | --- |
| TST (min) | 21 | 13.02 [-13.17, 43.26] | 44.79 [26.19, 69.57] | -119.95 [-163.01, -63.84] | 146.00 [66.38, 223.44] |
| SOL proxy (min) | 9 | -12.46 [-23.75, -2.04] | 15.23 [6.85, 24.49] | -46.49 [-60.40, -20.19] | 21.57 [4.52, 31.94] |
| WASO (min) | 21 | 48.21 [18.66, 80.79] | 66.74 [46.19, 93.07] | -92.52 [-141.71, -35.16] | 188.95 [122.76, 255.07] |
| Efficiency proxy (percentage points) | 9 | 2.35 [-5.49, 9.57] | 8.37 [3.29, 13.45] | -21.48 [-35.04, -4.56] | 26.19 [10.44, 34.50] |
| Window start vs PSG sleep onset (min) | 21 | -89.53 [-114.47, -65.27] | 89.53 [65.27, 114.47] | -205.11 [-245.73, -156.94] | 26.05 [-13.91, 54.39] |
| Window end vs PSG final awakening (min) | 21 | 7.98 [-1.95, 27.63] | 11.40 [1.61, 30.74] | -79.82 [-116.97, -2.31] | 95.78 [-1.58, 171.81] |

#### AHI 15-30

| Metric | Paired n | Bias | MAE | Lower LoA | Upper LoA |
| --- | --- | --- | --- | --- | --- |
| TST (min) | 22 | -3.86 [-27.34, 20.75] | 41.05 [25.36, 58.98] | -121.06 [-156.03, -73.21] | 113.34 [50.93, 165.69] |
| SOL proxy (min) | 11 | -1.17 [-12.31, 8.11] | 13.42 [7.90, 20.42] | -36.56 [-56.02, -13.51] | 34.21 [17.36, 45.36] |
| WASO (min) | 22 | 42.48 [21.23, 61.68] | 49.61 [32.93, 67.37] | -55.46 [-90.48, -21.81] | 140.42 [94.75, 174.83] |
| Efficiency proxy (percentage points) | 11 | -9.78 [-16.00, -4.52] | 9.80 [4.54, 16.03] | -30.38 [-42.33, -12.16] | 10.82 [1.98, 15.50] |
| Window start vs PSG sleep onset (min) | 22 | -85.24 [-107.56, -63.07] | 85.96 [64.51, 107.57] | -189.49 [-213.35, -155.42] | 19.00 [-18.48, 45.07] |
| Window end vs PSG final awakening (min) | 22 | -6.44 [-17.42, -0.06] | 8.12 [2.00, 18.56] | -53.38 [-93.02, -5.04] | 40.51 [2.37, 61.43] |

#### AHI ≥30

| Metric | Paired n | Bias | MAE | Lower LoA | Upper LoA |
| --- | --- | --- | --- | --- | --- |
| TST (min) | 24 | -16.40 [-42.53, 7.11] | 45.48 [28.64, 64.92] | -140.54 [-185.05, -85.53] | 107.75 [68.55, 139.90] |
| SOL proxy (min) | 10 | 2.29 [-6.88, 11.04] | 11.59 [5.85, 17.15] | -27.59 [-40.14, -11.50] | 32.17 [14.63, 43.31] |
| WASO (min) | 24 | 55.75 [36.54, 78.13] | 59.12 [41.52, 80.27] | -51.04 [-74.33, -19.11] | 162.54 [118.23, 205.80] |
| Efficiency proxy (percentage points) | 10 | -12.15 [-20.00, -4.81] | 13.34 [6.91, 20.66] | -38.20 [-47.75, -20.90] | 13.90 [2.07, 20.33] |
| Window start vs PSG sleep onset (min) | 24 | -78.15 [-97.79, -58.68] | 80.26 [61.83, 98.68] | -177.88 [-199.91, -150.04] | 21.57 [-15.78, 49.35] |
| Window end vs PSG final awakening (min) | 24 | 1.77 [-1.16, 5.89] | 4.21 [1.57, 8.01] | -16.75 [-23.28, -3.33] | 20.30 [1.02, 34.06] |

AHI missing: no admitted subjects; all estimates unavailable.

### Epoch sleep/wake agreement

Rates are epoch-pooled with subject bootstrap CIs. Group boundaries are <5, [5,15), [15,30), ≥30 events/hour.

| AHI | Subjects/windows | Sleep sensitivity | Sleep specificity | Coverage |
| --- | --- | --- | --- | --- |
| All | 97 / 96 | 0.8421 [0.8182, 0.8656] | 0.5862 [0.5360, 0.6391] | 0.9993 [0.9992, 0.9995] |
| <5 | 26 / 26 | 0.8821 [0.8542, 0.9080] | 0.5064 [0.4433, 0.5839] | 0.9995 [0.9992, 0.9997] |
| 5-15 | 22 / 21 | 0.8678 [0.8234, 0.9060] | 0.6056 [0.4804, 0.7438] | 0.9993 [0.9990, 0.9996] |
| 15-30 | 24 / 24 | 0.8348 [0.7927, 0.8708] | 0.6138 [0.4988, 0.7152] | 0.9993 [0.9991, 0.9996] |
| ≥30 | 25 / 25 | 0.7847 [0.7168, 0.8432] | 0.6348 [0.5505, 0.7168] | 0.9992 [0.9988, 0.9995] |
| missing | 0 / 0 | unavailable | unavailable | unavailable |

Pooled counts (PSG rows wake/sleep; prediction columns wake/sleep/unknown):

```text
11484 8106 19
9174 48922 33
```

Class-specific known-prediction coverage: PSG sleep 0.9994 [0.9992, 0.9996], PSG wake 0.9990 [0.9986, 0.9994].

### Interpretation and limits

Small average TST bias masks wide individual errors; it is not evidence of accurate sleep accounting. WASO is overestimated and window starts precede PSG sleep onset substantially. The median-based partial-window feature can merge quiet preparation and wake into a long rest opportunity, while the stricter five-minute consecutive inactivity rule calls interrupted sleep wake. These mechanisms can coexist: false sleep outside PSG can offset missed sleep within PSG. This is an explanation consistent with the frozen rules and proxy failures, not a causal decomposition. No correction was fitted or shipped; see the dated proposal in `decisions.md`.

Selection by reference completeness, diary proxies and production gates changes the paired populations. SOL/efficiency results apply only to the selected 38 nights; neither is true diary-based validation. Preparation is not scored wake, and sleep outside PSG is unverifiable. No event beyond recording bounds can be assessed. Relative clock alignment, availability wear proxy, E4 vendor HR/filtering, 1 Hz resampling, clinical apnea burden and absence of WHOOP+PSG pairs limit transfer. No diagnosis, device promotion or threshold update follows. Runtime/UI are unchanged.

Restricted per-subject results and registrations stay in `dreamt-derived/`; `window-aggregate.json` contains aggregates only. Reproduce with `tools/dreamt/README.md`; synthetic tests are in `tests/test_dreamt_window.py`.

## Model v2 (Walch + DREAMT)

Evaluation completed 2026-12-20. **Indirect validation**, not WHOOP validation.

DREAMT v2.2.0 (Wang et al., DOI 10.13026/3f7y-2d80) and Walch sleep-accel 1.0.0 (DOI 10.13026/hmhs-py35; method paper DOI 10.1093/sleep/zsz180). Five subject-held-out folds in each cohort, DREAMT stratified by AHI. Seed 20261220 fixes subject shuffling; each fold trains on the other four folds of both cohorts. No hyperparameter search, test-fold scaling or outcome-driven exclusions.

Candidate: the unchanged 32 §6.6 HR/motion/elapsed-window features, training-only standardization, multinomial logistic regression with L2=1 and natural-prevalence loss (all epoch weights 1), followed by v1's learned transition HMM and decoder. The baseline uses balanced loss. Optimization, zero initialization and all solver settings are reused from v1; its deterministic fit seed is 20261218. This tests a combined change of cohort and loss, not their separate causal effects.

WHOOP's schema stores 1 Hz HR, gravity-dominated gx/gy/gz in g, skin temperature and record-indexed history R-R words (rr_ms, unix, idx); pipeline.load_rr retrieves sleep-period records; this does not verify beat timing or physiological ordering. Only HR and motion have supported counterparts in both training cohorts. E4 supplied vendor HR and averaged one-second axes feed shared adapters; Apple uses its HR and averaged 20/50 Hz axes. Temperature is absent from Walch and excluded. EDA, BVP, ECG, respiration, identity, demographics and AHI are not inference inputs. Elapsed time starts at the supplied interval boundary, never PSG-derived sleep onset; centered windows and within-night normalization are retrospective signal operations.

**R-R variant and gain: unavailable.** An actual E4 pulse interval in seconds would map dimensionally to WHOOP rr_ms by multiplying by 1000, but pulse intervals and WHOOP interval estimates have different detection/artifact processes. DREAMT's held/resampled IBI runs lack beat-event times and repeated equal intervals; they cannot support beat-to-beat HRV. Walch has no IBI stream. No beats were manufactured and HR variation is not labelled HRV. Only the without-R-R candidate was fitted.

Pre-registration was written before fitting outside the repository to dreamt-derived/model-v2-preregistered.json, with a SHA256 sidecar and code, cache, manifest and frozen-model fingerprints. Per-subject folds, exclusions, fits and evaluation remain external; no DREAMT-fitted parameters or traces are published. Registration SHA256: `c4eebb24aa227d4570627400b854f1afbc1e703ee0c3df33e9986a1cc61a1ca6`.

Unchanged DPREP and night/epoch gates precede scoring. Primary metrics use eligible recognized PSG epochs and Viterbi labels before confidence abstention. Unknown reference labels affect scoring only, never HMM continuity. REM/deep bias is predicted minus reference minutes on that matched scored mask, not whole-night duration agreement. Displayed matrices below include unknown in the fifth column; display still requires posterior ≥0.50. Probability calibration and automatic-window transfer have not been established.

DREAMT baseline is the frozen bundled v1. For Walch, that artifact has seen all subjects and is not a held-out comparator: the unchanged v1 training recipe is refitted on the other four Walch folds. Both Walch candidates therefore hold out the same subjects. This is a new matched five-fold comparison, not the original v1 LOSO estimate. V2 also sees only training-fold DREAMT subjects.

CIs are paired percentile 95% subject-bootstrap intervals, 2,000 draws, seed 20261220. Pooled metrics sum confusion cells; duration biases average subjects. Resampling is separately within each cohort or AHI stratum. Cross-validation training-set overlap and sensor-transfer error are not captured by these CIs. Released: 100 DREAMT and 31 Walch subjects; admitted: 97 DREAMT and 12 Walch. Total preparation/night exclusions across cohorts: 22. DREAMT preparation excludes off-grid annotations; Walch exclusions follow the original night coverage/eligibility gates. This selected subset is not all released nights.

### DREAMT

Subjects: 97; scored epochs: 77,687.

| Metric | v1 [95% CI] | v2 [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1800 [0.1573, 0.2027] | 0.2667 [0.2261, 0.3098] |
| accuracy | 0.3337 [0.3114, 0.3575] | 0.6767 [0.6533, 0.6994] |
| wake_f1 | 0.5902 [0.5465, 0.6332] | 0.5196 [0.4647, 0.5743] |
| light_f1 | 0.2576 [0.2289, 0.2882] | 0.7826 [0.7627, 0.8012] |
| deep_f1 | 0.1421 [0.0945, 0.1901] | 0.0000 [0.0000, 0.0000] |
| rem_f1 | 0.3385 [0.2923, 0.3815] | 0.0245 [0.0050, 0.0478] |
| sleep_sensitivity | 0.8613 [0.8356, 0.8848] | 0.9574 [0.9416, 0.9701] |
| sleep_specificity | 0.5910 [0.5283, 0.6585] | 0.3955 [0.3369, 0.4621] |
| rem bias (min, matched mask) | 60.5206 [46.8594, 73.6135] | -39.0412 [-44.5466, -33.5970] |
| deep bias (min, matched mask) | 127.3763 [111.3597, 142.6351] | -13.9175 [-18.9384, -9.3657] |

Paired pooled κ difference (v2 - v1): 0.0867 [0.0525, 0.1209].

v1 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
11416 1640 2207 3483 821
7063 6670 20661 10381 2566
70 215 2115 253 47
482 1045 1512 4599 441
```

v2 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
7582 11374 0 103 508
2233 44458 0 252 398
23 2645 0 31 1
100 7850 0 100 29
```

### Walch

Subjects: 12; scored epochs: 10,983.

| Metric | v1 [95% CI] | v2 [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.3574 [0.3000, 0.4185] | 0.1225 [0.0752, 0.1802] |
| accuracy | 0.5535 [0.5102, 0.5982] | 0.6180 [0.5779, 0.6489] |
| wake_f1 | 0.4670 [0.3865, 0.5615] | 0.4494 [0.3321, 0.5690] |
| light_f1 | 0.5757 [0.5232, 0.6227] | 0.7538 [0.7208, 0.7775] |
| deep_f1 | 0.5006 [0.3867, 0.5994] | 0.0000 [0.0000, 0.0000] |
| rem_f1 | 0.5864 [0.4947, 0.6751] | 0.1373 [0.0486, 0.2235] |
| sleep_sensitivity | 0.9327 [0.8980, 0.9632] | 0.9886 [0.9721, 0.9978] |
| sleep_specificity | 0.5488 [0.4318, 0.6683] | 0.3290 [0.2108, 0.4623] |
| rem bias (min, matched mask) | 39.0833 [1.8698, 78.1271] | -78.1667 [-95.9167, -61.3719] |
| deep bias (min, matched mask) | 61.1250 [36.2500, 92.0896] | -60.0833 [-73.1260, -44.7469] |

Paired pooled κ difference (v2 - v1): -0.2349 [-0.2968, -0.1711].

v1 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
449 133 91 146 32
511 2857 1537 1288 328
46 215 1081 29 71
85 403 99 1510 72
```

v2 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
279 532 0 37 3
93 6267 0 87 74
10 1425 0 0 7
9 1927 0 168 65
```

### DREAMT AHI <5

Subjects: 26; scored epochs: 20,710.

| Metric | v1 [95% CI] | v2 [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1783 [0.1416, 0.2159] | 0.2382 [0.1759, 0.3092] |
| accuracy | 0.3258 [0.2843, 0.3663] | 0.6502 [0.5981, 0.6989] |
| wake_f1 | 0.5673 [0.4988, 0.6331] | 0.4784 [0.3893, 0.5652] |
| light_f1 | 0.2472 [0.1896, 0.3062] | 0.7635 [0.7201, 0.8018] |
| deep_f1 | 0.1218 [0.0397, 0.2147] | 0.0000 [0.0000, 0.0000] |
| rem_f1 | 0.3644 [0.2767, 0.4423] | 0.0159 [0.0000, 0.0460] |
| sleep_sensitivity | 0.8911 [0.8564, 0.9214] | 0.9704 [0.9494, 0.9856] |
| sleep_specificity | 0.5109 [0.4153, 0.6187] | 0.3392 [0.2560, 0.4411] |
| rem bias (min, matched mask) | 68.4615 [46.2495, 89.0966] | -45.5577 [-57.7341, -33.3649] |
| deep bias (min, matched mask) | 132.3077 [106.0563, 159.8308] | -10.9038 [-20.2120, -3.1923] |

Paired pooled κ difference (v2 - v1): 0.0599 [-0.0043, 0.1304].

v1 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
2830 482 808 1175 356
1354 1581 5422 2885 743
6 33 486 36 6
170 242 470 1529 96
```

v2 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
1877 3568 0 72 134
383 11472 0 45 85
5 561 0 0 1
27 2454 0 21 5
```

### DREAMT AHI 5-15

Subjects: 22; scored epochs: 17,999.

| Metric | v1 [95% CI] | v2 [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1737 [0.1203, 0.2279] | 0.2415 [0.1478, 0.3446] |
| accuracy | 0.3287 [0.2794, 0.3831] | 0.6598 [0.6044, 0.7050] |
| wake_f1 | 0.5738 [0.4664, 0.6693] | 0.5082 [0.3453, 0.6489] |
| light_f1 | 0.2610 [0.2000, 0.3190] | 0.7700 [0.7229, 0.8057] |
| deep_f1 | 0.1844 [0.0896, 0.2776] | 0.0000 [0.0000, 0.0000] |
| rem_f1 | 0.3433 [0.2420, 0.4338] | 0.0412 [0.0000, 0.1037] |
| sleep_sensitivity | 0.8842 [0.8349, 0.9217] | 0.9568 [0.9178, 0.9849] |
| sleep_specificity | 0.5510 [0.3901, 0.7282] | 0.3877 [0.2247, 0.5786] |
| rem bias (min, matched mask) | 45.5455 [12.3619, 83.4551] | -41.7500 [-51.3875, -31.4085] |
| deep bias (min, matched mask) | 146.5455 [106.4881, 182.1614] | -20.5000 [-32.9097, -9.2955] |

Paired pooled κ difference (v2 - v1): 0.0678 [0.0023, 0.1387].

v1 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
2327 350 555 909 151
1438 1553 5418 1849 560
23 98 757 19 5
53 363 418 999 154
```

v2 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
1634 2515 0 22 121
551 10104 0 83 80
14 888 0 0 0
9 1930 0 42 6
```

### DREAMT AHI 15-30

Subjects: 24; scored epochs: 19,288.

| Metric | v1 [95% CI] | v2 [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1780 [0.1395, 0.2170] | 0.2956 [0.2215, 0.3645] |
| accuracy | 0.3249 [0.2809, 0.3701] | 0.7001 [0.6544, 0.7450] |
| wake_f1 | 0.6183 [0.5306, 0.6880] | 0.5471 [0.4481, 0.6273] |
| light_f1 | 0.2250 [0.1687, 0.2902] | 0.8005 [0.7586, 0.8371] |
| deep_f1 | 0.1281 [0.0503, 0.2238] | 0.0000 [0.0000, 0.0000] |
| rem_f1 | 0.3570 [0.2471, 0.4569] | 0.0000 [0.0000, 0.0000] |
| sleep_sensitivity | 0.8759 [0.8408, 0.9078] | 0.9672 [0.9466, 0.9810] |
| sleep_specificity | 0.6183 [0.4963, 0.7182] | 0.4145 [0.3123, 0.5200] |
| rem bias (min, matched mask) | 61.2917 [37.9354, 85.4182] | -39.3750 [-51.6901, -27.6646] |
| deep bias (min, matched mask) | 136.3750 [109.8953, 163.9385] | -13.4792 [-23.9167, -5.7911] |

Paired pooled κ difference (v2 - v1): 0.1176 [0.0446, 0.1925].

v1 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
2904 514 427 719 167
1570 1490 5661 2662 620
31 44 488 65 19
90 207 324 1175 111
```

v2 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
1906 2694 0 7 124
421 11496 0 10 76
4 643 0 0 0
22 1883 0 0 2
```

### DREAMT AHI ≥30

Subjects: 25; scored epochs: 19,690.

| Metric | v1 [95% CI] | v2 [95% CI] |
| --- | --- | --- |
| kappa_4class | 0.1882 [0.1452, 0.2323] | 0.2975 [0.2158, 0.3769] |
| accuracy | 0.3550 [0.3095, 0.4007] | 0.6971 [0.6633, 0.7302] |
| wake_f1 | 0.5993 [0.5188, 0.6772] | 0.5455 [0.4529, 0.6349] |
| light_f1 | 0.2953 [0.2401, 0.3467] | 0.7960 [0.7681, 0.8217] |
| deep_f1 | 0.1296 [0.0418, 0.2314] | 0.0000 [0.0000, 0.0000] |
| rem_f1 | 0.2816 [0.2080, 0.3552] | 0.0426 [0.0000, 0.1033] |
| sleep_sensitivity | 0.7955 [0.7256, 0.8574] | 0.9349 [0.8910, 0.9698] |
| sleep_specificity | 0.6924 [0.5978, 0.7775] | 0.4488 [0.3472, 0.5506] |
| rem bias (min, matched mask) | 64.7000 [35.0180, 93.8405] | -29.5600 [-38.7610, -20.8595] |
| deep bias (min, matched mask) | 96.7400 [68.0780, 130.0020] | -11.6800 [-20.0205, -4.5000] |

Paired pooled κ difference (v2 - v1): 0.1093 [0.0479, 0.1712].

v1 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
3355 294 417 680 147
2701 2046 4160 2985 643
10 40 384 133 17
169 233 300 896 80
```

v2 displayed confusion: reference rows wake/light/deep/REM; prediction columns wake/light/deep/REM/unknown.

```text
2165 2597 0 2 129
878 11386 0 114 157
0 553 0 31 0
42 1583 0 37 16
```

### DREAMT AHI missing

Unavailable: fewer than two subjects.

### Promotion decision

Ship rule: DREAMT pooled held-out κ improves by ≥0.05 over frozen v1, paired difference CI excludes zero on the positive side, AND Walch held-out κ declines by no more than 0.02. All conditions must pass.

Result: **FAIL — no runtime model shipped**.

Clinical apnea burden, E4/Apple-to-WHOOP sensor differences, cohort size, PSG recording wake margins versus automatic runtime windows, and selection by signal gates limit generalization. The candidate was fixed after earlier v1 DREAMT results were known; this is internal held-out development evidence, not an untouched independent confirmatory cohort. No medical or diagnostic claim follows.
