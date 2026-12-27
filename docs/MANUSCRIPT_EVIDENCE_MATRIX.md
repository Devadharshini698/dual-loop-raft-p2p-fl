# Manuscript claim to authoritative artifact matrix

| Defensible claim | Authoritative source | Limits for manuscript wording |
| --- | --- | --- |
| Final design: 30 seeds × 5 conditions × 4 arms | [Frozen protocol](FINAL_EVALUATION_PROTOCOL.md), [source/design manifest](../results/final10/frozen-source-and-design.json) | Development seed 9250 excluded |
| 600 completed simulator trials | [Raw JSONL](../results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/trials.jsonl), [flat CSV](../results/final10/trials.csv) | Deterministic virtual network, not physical traffic |
| Witness prevented four live-leader handovers under delay/asymmetric loss | [Seed-block primary contrast](../results/final10/analysis.json), [metric-validity interpretation](FINAL_STATISTICAL_EVALUATION.md) | Four events over 30 seeds. Isolation handovers are not automatically unnecessary. |
| Crash successor and model recovery | Same raw JSONL and analysis, workload `digest/reference_digest`, committed-prefix and duplicate fields | Virtual milliseconds; single synthetic application |
| Local and dual ML made no advisory actions | Raw trial `decisions`, [classifier report](FINAL_CLASSIFIER_EVALUATION.md) | Raw classifier recall differs from operational action |
| Dual lower macro-F1 than local | [Held-out classification output](../results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/classification.json), [summary](../results/final10/classifier-summary.json) | One independent synthetic cohort, not 30 model retrainings |
| Dual pretraining sharing cost | Raw `learning.json` in same run directory | 175,436 simulated ML bytes; excludes native transport |
| Single-host native recovery | [Audited 9.8E table](../results/experiments/native_validation/native-matched-9.8e/audited-trials.csv), [original and posthoc records](NATIVE_MATCHED_EVALUATION_RESULTS.md) | 35/40 verified; five pre-fault failures; shared storage |
| Bounded safety exploration | [Formal result](../results/formal9_10/python-bounded.json), [formal report](FINAL_FORMAL_VERIFICATION_REPORT.md) | 103,000 states through depth seven; TLC unexecuted |
| Figures | [Handovers](../results/final10/figure-live-leader-handovers.svg), [successor](../results/final10/figure-crash-recovery.svg), [classifier](../results/final10/figure-classifier-f1.svg) | Read alongside underlying CSV/JSON and sample sizes |

Legacy flat RQ tables, older training-shard scores and the 660-trial historical ablation pilot are not interchangeable with this frozen final evaluation. No simulation and native samples are pooled. The authoritative 9.8E recovery interpretation uses the audited posthoc records while preserving the original verifier verdicts.
