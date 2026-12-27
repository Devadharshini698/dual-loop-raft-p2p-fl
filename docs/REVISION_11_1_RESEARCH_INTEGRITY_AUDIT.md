# Revision 11.1 research integrity audit

This is a development-only correction on branch `revision11/prompt-11-1`. It does not replace the frozen Prompt 9.8E or Prompt 10 records or revise their original manuscript claims in place. The new 420-trial ledger is at `results/revision11/11_1/development-51000-51009-funnel-final/`.

Files inspected include `AGENTS.md`, `README.md`, `manuscript/main.md`, the final baseline protocol and archived trial ledger; `src/baselines/benchmark*.py`, `src/calibration_training.py`, `src/gap_diagnostics.py`, `src/ml/{fast_loop,online,self_labeler,features,slow_loop}.py`, `src/core/{clock_network,streams,witnesses,raft_node}.py`, `src/fl/{planner_gate,update_receipts}.py`, `physical_testbed/{learning,learning_state,encoder_exchange}.py`, and the corresponding baseline/native regression tests. Modified source paths are listed in the Git diff and the reproduction report; new report and raw-result paths are named above.

## Independently confirmed

- The historical 600-row final benchmark (`results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/trials.jsonl`) has 150 trials per method. Both `local` and `dual` report 45,665 cumulative `online_updates` summed over trial copies. Training produces 304 inherited samples per trial, so **45,600 were inherited** and **65 were additional online labels** per treatment. These are not 45,665 new trial observations. Replay gradient steps do not increase `trained_labels`.
- `benchmark_training.copies()` copied the model and `trained_labels`; `benchmark.result()` exported the cumulative value as `online_updates`. The field remains for compatibility. `training_accounting` now separates inherited samples, new online labels, primary gradients, replay gradients, encoder aggregation/commit/install counts, and final cumulative samples. Successful pretrial aggregation is counted once per version, while installation is counted per peer. Native status now separates restored cumulative samples from labels and replay updates since process start; native encoder event logs remain the authoritative record for committed versions.
- The old `witness` path acted on one fresh positive report. The ML path required two fresh reports and complete agreement. This makes the old witness-versus-ML comparison confounded by protocol eligibility. The new six treatments share one eligibility function; D/E/F have identical witness gates and differ only after evidence eligibility.
- The original label training set has 304/304 resolved observations, with 135 of 222 healthy/slow truths labeled link failure. This is 55.59% overall agreement under the project's existing three-class truth mapping. The labeler is unmodified; see the diagnostics report.
- The old `handovers` attribution treated all non-crash replacements during full leader isolation as unnecessary. The new measure counts a handover as unnecessary only when the original leader has a theoretically reachable majority under the injected crash and hard-drop schedule at that event time. This is a scoring-only correction, not an operational input. Packet loss can still disrupt an otherwise theoretically reachable quorum.

## Rejected or qualified findings

- Exact byte-level reproducibility did **not** fail in the tested code path. Identical new-seed runs matched within one process and under `PYTHONHASHSEED=0` and `37`; four sampled historical rows also matched their archived total byte counts exactly. This does not explain an external replay's discrepancy without its exact environment, revision and command.
- Five-node trimmed mean is **not** automatically inactive: with five valid reports and trim ratio 0.2 it removes one value at each coordinate tail. Regime selection is inactive because it requires at least six reports and no target regime is supplied.
- Witness-1, Witness-2 and Witness-2-with-agreement gave the same outcomes in this development cohort because all actionable positive evidence met all three gates. The tests show these gates differ on one-positive and mixed-reply inputs; this cohort cannot estimate the benefit of stricter witness thresholds.

## Feature activation in this five-peer benchmark

| Mechanism | Status | Evidence and scope |
|---|---|---|
| Personalized heads | Exercised in dual pretraining | `Exchange.commit()` verifies head hashes remain unchanged on encoder install. |
| Encoder sharing | Exercised in pretraining only | Five committed versions, installed on five peers; no trial-time encoder report is exchanged. |
| Trimmed mean | Exercised in dual pretraining | Five reports, trim ratio 0.2, one coordinate value removed from each tail. |
| Regime-aware selection | Inactive | `_select_regime()` bypasses below six reports; no `target_regime` supplied. |
| Drift adaptation | Implemented; effect not isolated here | Fast-loop training calls the detector, but the matched comparison does not ablate or count drift-triggered actions. |
| Replay memory | Inactive | Both matched ML methods use zero replay capacity and recorded zero replay steps. |
| Class weighting | Inactive | Both matched methods use default `LearningOptions`. |
| Calibration | Inactive | Temperature is 1.0. |
| Workload-aware timeout | Inactive | `workload=False` in all six methods. |
| Online encoder sharing | Inactive | The online trial updates personal copies; slow-loop exchange is pretrial. |

The new source changes are confined to benchmark accounting, common witness eligibility, post-run metrics, native status/event counters and tests. No Raft voting, term, quorum, log-matching, duplicate-application, classifier architecture or training threshold was changed.

## Research implications

The new development cohort supports a witness-only intervention effect under delay, directional loss and partial observer-link failure. It does **not** demonstrate an additional operational benefit from local or dual ML: both made zero installed interventions and matched the standard Raft outcomes. The old final comparison must not be cited as a fair estimate of ML's incremental benefit. The 10 new seeds and seven scenarios are a diagnostic cohort, not a replacement final evaluation or a physical-machine validation.

For Prompt 11.2, first settle the delay-versus-link taxonomy and independently validate self-label weights. Then design an untouched confirmatory cohort with informative mixed witness evidence, report selective prediction risk and coverage, and keep the already fixed thresholds until a separate validation set justifies a change. Do not tune on this development ledger or add a model merely to create interventions.
