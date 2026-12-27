# Final held-out classifier evaluation

The final benchmark used disjoint simulator training seeds 8100–8124, validation seeds 8300–8304 and a held-out classification cohort derived from evaluation seed 18000. The cohort has **439 protocol gaps**: 150 link failures, 45 crashes and 244 healthy/slow. Training used delayed protocol labels; independent fault truth scored the held-out set. Pretraining installed five collaborative encoders in the dual arm and none in local. The deployment decision threshold remained 0.60; no tuning used this cohort. [Machine-readable metrics](../results/final10/classifier-summary.json) include confusion matrices, per-peer scores, reliability bins and risk curves; [raw classification output](../results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/classification.json) is preserved.

| Model | Macro-F1 | Balanced accuracy | Brier | ECE | Link P/R/F1 | Crash P/R/F1 | Healthy/slow P/R/F1 |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| Training-majority link reference | 0.170 | — | — | — | — | — | — |
| Local | 0.439 | 0.557 | 0.831 | 0.428 | .243/.360/.290 | .429/1.000/.600 | .679/.311/.427 |
| Dual | 0.370 | 0.539 | 0.883 | 0.398 | .262/.527/.350 | .429/1.000/.600 | .667/.090/.159 |

Rows of the confusion matrices are truth and columns are link, crash, healthy/slow and abstention. Local rows: `[54,60,36,0]`, `[0,45,0,0]`, `[168,0,76,0]`. Dual rows: `[79,60,11,0]`, `[0,45,0,0]`, `[222,0,22,0]`. Both caught all 45 crash examples **as raw classifications**, but each also predicted crash for 60 links, giving crash precision 0.429. Operational advice correctly applied additional witness, entropy and threshold checks and took **zero ML actions** in the recovery trials. Raw recall must not be called operational crash detection.

At the descriptive 0.60 confidence cutoff, local coverage was 0.654 with selective risk 0.711; dual coverage was 0.658 with risk 0.740. These are scoring diagnostics, not the full operational eligibility gate. Five peer macro-F1 values ranged 0.322–0.483 local and 0.322–0.447 dual. Dual macro-F1 was 0.069 lower than local on this single cohort, consistent with possible negative transfer. The cohort is one five-peer held-out population, not 30 independently trained classifier replications; the class and peer results are not population-level confidence estimates. The earlier [calibration pilot](CLASSIFIER_CALIBRATION.md) is historical exploratory evidence, not a new confirmatory test.
