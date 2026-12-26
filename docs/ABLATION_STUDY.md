# Controlled dual-loop ablation study

The runner uses the same incremental Raft, simulated network and committed
FedAvg workload as the baseline benchmark. The pilot crosses three voter
counts and includes matched contrasts at five voters for fault-distribution
heterogeneity and observation count. Training inputs are identical across
arms within each cell. A common distribution repeats the same sequence of
scenario types at each peer with independent transport seeds. A
heterogeneous distribution rotates three of those scenario types across
peers. Each training block uses the first four or ten observed gaps.
The cap includes unresolved gaps. Extra replay updates come exclusively
from resolved historical examples. The raw training files record actual
unique counts and repeated optimizer steps.

The simulator separates training seeds beginning at 12000, validation
seeds beginning at 13000 and pilot recovery seeds 15100–15101. Predictive
evaluation uses a separate seed per peer and recovery seed. Every learned
arm uses the same initial model. Temperature minimizes validation negative
log likelihood before any test observations are opened. The temperature
can differ across model ablations because calibration is part of the
shared procedure. The calibration-off arm uses exactly the full model's
training path and evaluates its raw probabilities.

| Contrast with full | Isolated change |
|---|---|
| No fast adaptation | Keeps local learning, replay, drift detection and drift-weighted aggregation. Disables the drift-triggered local learning-rate boost. |
| No slow sharing | Keeps the local learner and observation budget. Removes encoder transport and installation. |
| No drift | Removes detection, the resulting rate boost and drift-dependent weighting. Local training and replay continue. |
| No witness | Removes witness requests and live features from their replies. Uses the same starting model and retains standard timing on insufficient evidence. Training corpus remains fixed to isolate operational witness availability. |
| No calibration | Uses raw softmax probabilities and the same threshold. |
| No personalized head | Averages heads at synchronization and installs them from the same committed command. Local heads can diverge between synchronizations. |
| Simple averaging | Uses the equal arithmetic mean of eligible encoders. |
| No workload awareness | Keeps the same buffer and bounded witness-backed advice with a fixed extension. |
| No compression | Sends raw float64 encoder arrays using the same simulated sender identities and commit procedure. |
| Int16 | Runs the existing quantized codec on each report and aggregate. |
| Rule only | Removes the classifier from the gate and skips learning. Keeps positive-evidence requirements, workload timing and buffering. |

For local versus shared learning the observation budget is already matched.
The runner records actual network and CPU costs without charging imaginary
traffic to the local arm. Head sharing adds real serialized fields. Encoder
compression changes transferred bytes and int16 can change learned values.
All codecs check decoded committed weights and record reconstruction error.
No full-log comparator is used.

The guard comparisons isolate freshness, agreement, whether bounded advice
can be applied, workload awareness, and buffering. Negative or absent
witnesses never justify a crash intervention. Even the freshness ablation
requires a correlated same-incarnation reply whose sighting postdates the
observer's last direct contact. It removes only the separate contact-age
limit. The planner still checks leadership and term before acting.

The outcome summaries retain failures, class-specific precision and recall,
eligibility and fallback reasons, traffic by message kind, process CPU,
application accuracy, duplicate applications, and observed work stages.
Paired recovery deltas exclude a latency value for unsuccessful pairs and
retain their counts and statuses. Bootstrap intervals resample entire seed
blocks. Two seeds can yield a narrow or degenerate interval by construction.
These intervals are diagnostic and provide no publication-level inference.
Per-message memory and isolated decision CPU were outside the pilot.
The benchmark's earlier allocation profile remains separate.

```powershell
.\.venv\Scripts\python.exe run_ablation_study.py
.\.venv\Scripts\python.exe -m pytest -q
```

The separate [full configuration](validation/ablation_full.json) is
available through `--config docs/validation/ablation_full.json`.
The results below cover simulation only. The native Flower worker block
is documented in the native integration report.

## Correctness pilot and contributions

All 660 trials completed across 22 arms and five cells. Every model
matched its uninterrupted reference and every shared committed position
agreed. Duplicate model application was zero. All 227 regression tests
passed in 35.07 seconds with zero warnings. Python checked 55 core modules,
with a maximum of 249 module lines and 44 function lines. Artifact digests
matched their provenance files.

| Voters | Distribution | Observation cap per block | Resolved training observations | Elections, standard → guard | Recovery median ms, standard → guard |
|---:|---|---:|---:|---:|---:|
| 3 | Common | 4 | 60 | 17 → 9 | 507.4 → 468.4 |
| 5 | Common | 4 | 100 | 10 → 5 | 490.4 → 451.7 |
| 5 | Heterogeneous | 4 | 100 | 10 → 5 | 490.4 → 451.7 |
| 5 | Heterogeneous | 10 | 150 | 10 → 5 | 490.4 → 451.7 |
| 7 | Heterogeneous | 10 | 204 | 14 → 8 | 492.0 → 471.4 |

Witness-only matched the evidence guard in every cell. The full learned
method applied zero timer changes and matched standard Raft on these
recovery and election metrics. The three-voter paired guard-minus-full
recovery interval was [−242.94, −78.36] ms. The five-voter interval was
[−80.11, −50.75] ms and the seven-voter interval [−23.32, −1.05] ms.
These are seed-block bootstrap ranges of the mean across scenarios.
The three five-voter cells reuse the same recovery seeds and are not
independent system replications.

| Component or contrast | Measured pilot result |
|---|---|
| Witness evidence and bounded timing | Fewer election starts and faster partial-outage recovery. Witness-only and guard tied. |
| Local adaptation | Turning off rate acceleration left macro-F1 and recovery unchanged in this pilot. |
| Shared encoder | Local-only improved macro-F1 by 0.0252 and 0.0052 in the five-voter heterogeneous cells at caps four and ten. Other cells tied. |
| Drift detection | Removal reduced macro-F1 by 0.0189 and 0.0041 in those same heterogeneous cells. No operational effect. |
| Personal heads | Pooling heads reduced macro-F1 by 0.0879 and 0.1663 in those cells and by 0.1347 at seven voters. |
| Robust aggregation | Simple averaging improved macro-F1 by 0.0052 in one cell and tied elsewhere. |
| Calibration | Temperature scaling preserves argmax. Neither calibrated nor raw arms took an operational action. |
| Workload timing and buffering | Added delay on the guarded partial-outage path. No positive independent evidence in these cases. |
| Compression | Seven-voter exchange used 271,480 raw, 261,332 lossless and 95,424 int16 ML bytes. The largest committed int16 error across cells was 0.00002010. Predictive macro-F1 and recovery tied across these formats. |

The larger configuration has not run. See the [guard analysis](EVIDENCE_GUARD_ANALYSIS.md),
[workload analysis](WORKLOAD_AWARE_RECOVERY.md) and
[architecture recommendation](FINAL_ARCHITECTURE_RECOMMENDATION.md).

[Pilot artifact directory](../results/experiments/ablation/6845189719c64221b5c2af5914a7fcd6) ·
[Five-voter heterogeneous summary](../results/experiments/ablation/6845189719c64221b5c2af5914a7fcd6/cell-3/summary.json) ·
[Seven-voter detailed trials](../results/experiments/ablation/6845189719c64221b5c2af5914a7fcd6/cell-4/trials.jsonl)
