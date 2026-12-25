# Contribution study: evidence and limits

Run `python run_contribution_study.py --runs 30`. It writes per-seed observations
to `results/contribution_raw.csv` and paired differences with percentile bootstrap
95% intervals to `results/contribution_paired.csv`. Positive F1 differences favour
the first method; negative timeout/activation differences favour the first policy.
Intervals resample seed-level differences, not individual events.

The learner uses protocol-derived labels and confidence weights. Oracle labels
are confined to the oracle comparator and synthetic dataset/evidence generator.
Protocol evidence is constructed from known fault classes, not observed from a
running message-level network. Therefore zero label noise here is not independent
validation of self-labelling in real networks. Unresolved examples are excluded;
coverage is reported. Oracle training uses all examples, including those excluded
from protocol training. Held-out seeds differ from training and adaptation seeds.

Three local engines start with identical parameters. They adapt on independent
Regime B samples. DualLoop exchanges encoders every 20 samples using the existing
drift-aware aggregator, keeping heads local. FastOnly receives the same local
samples without exchanges; Frozen receives no Regime B updates. Encoder exchange
is direct in this learning experiment, not Raft-log replicated. It measures final
held-out F1, not recovery latency or communication costs. Report-level confidence
is currently fixed at one; individual training examples retain their confidence.

## Observed run: seeds 42 through 71

Protocol-labelled and oracle classifiers tied on held-out F1. DualLoop, FastOnly,
and Frozen also tied. All these F1 scores saturated at 1.0. These results expose
an easy synthetic benchmark and do not establish a drift-adaptation advantage.

CauseAware reduced link provisional activation rate by 1.0 relative to the
fallback policy. Planned crash timeout was about 89.26 ms lower on average
(paired bootstrap interval approximately -91.47 to -87.12 ms). These are planner
outputs driven by learned probabilities. No actual elections, FL stalls, client
update losses, or recovery latency are measured by this comparison.

## Claims still requiring experiments

1. Automatic labels replace manual labels: collect message-derived telemetry and
   independent injected-fault truth, retaining ambiguous and censored cases.
2. DualLoop beats Frozen after drift: evaluate prequential predictions before
   delayed label updates across latency/loss schedules, without swapping feature
   meanings or tuning test distributions to force a win.
3. Gating improves FL continuity: apply policies to identical message-level Raft
   and FL workloads, measuring completed rounds, stall durations, and lost updates.

Tests check reproducibility and result contracts, never require a proposed method
to win. This study is a diagnostic addition, not a reproduction of published
baselines or a substitute for the three-laptop trial.
