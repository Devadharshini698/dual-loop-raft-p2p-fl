# Selective failure discrimination and calibration

**The pilot showed a classification gain in some configurations and no
measurable ML recovery benefit.** Every classifier abstained on all 20
held-out recovery trials. The witness heuristic eliminated eight
unnecessary handovers while increasing median recovery time by 5.04 ms.
The strongest reported pooled macro-F1 among protocol-trained arms was
0.4796 with local replay. No model was selected from those test outcomes.

[Root causes](CLASSIFIER_ROOT_CAUSE_ANALYSIS.md) ·
[Protocol label quality](SELF_LABEL_QUALITY.md) ·
[Negative transfer](NEGATIVE_TRANSFER_ANALYSIS.md)

## Experiment design

The training set used seeds 5000–5024, five blocks per peer. The five
validation seeds were 6000–6004. A development pilot froze each model's
head and encoder digests, class counts, temperature and thresholds before
opening seeds 7000–7004. The separate rare cohort used seeds 7100–7104
and the existing mixed regime-B schedule with a 5% restart probability.
The two frozen settings files matched byte for byte. The pilot used 437
validation gaps. Test included 438 gaps from all 12 scenarios. The rare
cohort included 167 gaps. Repeated gaps sharing a seed or fault history
are correlated. No publication-scale test or significance claim is made.

The learner sees only the frozen observation, resolution time, protocol
label and weight. Predictions precede releases at equal timestamps.
Unresolved records remain in evaluation. Only the explicitly named oracle
uses injected training targets. Neither the oracle nor the majority
reference enters operational recovery.

The optional class weighting scales confidence by the square root of
the ratio of the least frequent class count plus one to the target class
count plus one. The factor has a 0.25 floor and weights stay in [0.1, 1].
Replay retains at most eight earlier examples per class in this pilot.
At most one historical minority example is consumed per new label. Replay
does not advance readiness. The same 10–16–8–3 NumPy network, local heads,
learning rates and drift mechanism are used throughout.
[Training implementation](../src/calibration_training.py) ·
[Learning options](../src/ml/online.py)

## Calibration and threshold selection

Temperature scaling normalizes log probabilities divided by a positive
temperature. The validation search minimizes multiclass negative log
likelihood over 41 logarithmically spaced temperatures from 0.25 to 4.
The transform preserves class order. Multiclass Brier is the mean summed
squared distance to the one-hot target. Expected calibration error (ECE)
uses ten equal-width confidence bins with the final bin including 1.
Empty bins have null means. Macro-F1 and balanced accuracy average equally
across the three classes. Risk is the error fraction among issued answers.
Zero coverage leaves risk undefined.

The link threshold search compared 0.60, 0.70, 0.80, 0.90 and 1.00.
It used paired validation interventions with recovery cost equal to
completion time plus 250 ms per unnecessary handover. Incomplete runs
receive 3,120 ms plus the same penalty. These are explicit experiment
costs. The five thresholds tied for every model because no calibrated
case passed the entropy and evidence checks. The conservative tie rule
picked 1.00. The earlier interpretation that the cost penalty alone
explained abstention was incomplete. The witness heuristic actually had
lower mean validation cost, 321.93 ms versus 344.93 ms for standard Raft.

The slow-class diagnostic charges four units for a false answer and one
for a missed slow case. Its grid also tied. No crash-specific operational
threshold could be identified from ambiguous silence. The crash threshold
remains 0.60 with mandatory abstention when evidence cannot establish the
cause. An observed boot change resolves the label after return. It does
not start an election. Temperature, class thresholds, evidence requirements,
replay and weighting are individually configurable.
[Calibration](../src/ml/calibration.py) · [Validation costs](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/training_history.json)

## Held-out discrimination

The population contained 147 links, 45 crashes and 246 healthy/slow gaps.
Five unresolved crashes remained in the scoring denominator. The table
reports pooled predictions. The extra optimizer steps in the replay arms
are included in the transfer report.

| Arm | Macro-F1 | Balanced accuracy | Brier raw → scaled | ECE raw → scaled | Temperature |
|---|---:|---:|---:|---:|---:|
| Majority link | .1675 | .3333 | 1.3288 | .6644 | — |
| Local | .3806 | .5354 | .8743 → .6597 | .4103 → .1933 | 4.000 |
| Class weighting | .4170 | .5594 | .7667 → .6452 | .3308 → .1889 | 2.828 |
| Replay | .4796 | .5913 | .8333 → .6474 | .4349 → .1132 | 3.482 |
| Weighting and replay | .4380 | .5574 | .7037 → .6286 | .2775 → .2386 | 2.297 |
| Fixed-rate sharing | .3208 | .5306 | .7947 → .6417 | .3675 → .2033 | 2.297 |
| Dual mean | .4377 | .5720 | .8618 → .6517 | .4459 → .1309 | 3.732 |
| Dual robust | .4377 | .5720 | .8786 → .6558 | .3977 → .1416 | 4.000 |
| Dual weighted | .4170 | .5594 | .7697 → .6464 | .3183 → .1717 | 3.031 |
| Dual replay | .4328 | .5533 | .8393 → .6492 | .4361 → .0885 | 3.732 |
| Dual combined | .4345 | .5547 | .7108 → .6336 | .2487 → .1329 | 2.462 |
| Oracle training reference | .5062 | .6129 | .7714 → .6373 | .3481 → .2846 | 3.031 |

All trained arms had first-gap crash recall 45/45 and crash precision
45/105. The same 60 links were falsely predicted as crashes. In the rare
cohort all arms caught three of three crashes. Subsequent boot changes
confirmed three of three at 300–500 ms. This is too little rare-event
support for a reliability claim. The original 0.2028 protocol macro-F1
came from a different population and training procedure. The table's
within-cohort comparisons are the relevant contrasts.

| Model | Link precision / recall | Crash precision / recall | Healthy/slow precision / recall |
|---|---|---|---|
| Local | .246 / .476 | .429 / 1.000 | .653 / .130 |
| Dual robust | .272 / .476 | .429 / 1.000 | .776 / .240 |
| Local replay | .270 / .367 | .429 / 1.000 | .752 / .407 |

The dual robust confusion matrix has rows and columns ordered link,
crash, healthy/slow. Its rows are [70, 60, 17], [0, 45, 0] and
[187, 0, 59]. The calibrated model's populated reliability bins were

| Confidence interval | Count | Mean confidence | Observed accuracy |
|---|---:|---:|---:|
| [0.3, 0.4) | 128 | .388 | .539 |
| [0.4, 0.5) | 280 | .462 | .375 |
| [0.6, 0.7) | 30 | .613 | .000 |

Lower ECE did not remove high-confidence errors. For raw dual robust
predictions, confidence cutoffs of 0.60, 0.80 and 0.90 retained 288, 184
and 30 gaps with 205, 139 and 30 errors respectively. Selective risk
rose from 71.2% to 75.5% to 100%. Confidence alone was insufficient.

With evidence checks and the original 0.60 thresholds, dual robust
issued 121 diagnostic classifications. Of these, 30 were correct links
and 91 were slow cases classified as links. It abstained on all 45 crash
gaps. Coverage was 27.63%, abstention 72.37% and selective risk 75.21%.
The calibrated gate issued zero classifications. Its 438 abstentions
comprised 125 ambiguous observations, 132 conflicts with evidence and
181 high-entropy predictions. These diagnostic classifications use the
pulse study. Operational actions below use a separate recovery workload.
[Full test metrics, class distributions and risk curves](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/test_metrics.json) ·
[Rare cohort](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/rare_metrics.json)

## Recovery experiment

The recovery comparison used five independent seed blocks, each with
both fault types and two client readiness stages. All arms shared the
same leader, observer, initial receipt, fault, client workload and 45 ms
probe window. Each ran actual simulated Raft elections, log replication,
receipt deduplication and FedAvg. Standard Raft kept its original timer.
The witness heuristic used the bounded link timeout on two or more fresh
same-boot positive replies with no contradictory response. A classifier
also needed readiness, confidence and entropy checks. Timing advice is
restricted to the matching follower and term.

| Method | Completed | Applied | Unnecessary handovers | Election starts | Median recovery ms | P95 ms | Median stall ms | Transmitted messages |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Standard Raft | 20/20 | 0 | 8 | 20 | 345.07 | 391.36 | 105 | 6,284 |
| Witness heuristic | 20/20 | 10 | 0 | 10 | 350.11 | 401.36 | 110 | 6,152 |
| Each of 16 ML configurations | 20/20 | 0 | 8 | 20 | 345.07 | 391.36 | 105 | 6,284 |

Every arm sent 60 witness requests. The reference deliberately collects
the same evidence for comparison. All completed models matched the reference
digest and no duplicate updates were applied. The raw local gate abstained
on ten ambiguous silences, two high-entropy predictions and eight below
threshold. The robust gate abstained on ten ambiguous and ten high-entropy
cases. Temperature-only local and robust settings returned high entropy
on all 20. Total process CPU for the paired simulation was 16.3125 s.
This includes the runner and workload. It gives no isolated inference
overhead estimate. The result shows a handover and latency tradeoff for
the witness heuristic. The pilot provides no evidence that the ML
intervention improves recovery.
[Recovery traces](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/recovery.json) ·
[Operational metrics](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/recovery_metrics.json)

## Native pilot and reproduction

The separate eight-cycle, five-process UDP pilot used seed 9001, optional
class weighting, bounded replay, two-witness confirmation and native slow
observations. It used raw scores at temperature 1 and thresholds 0.60.
The simulated calibration was kept out of native decisions. The first run
ended with two peers one index behind. A drain step now stops new learning
work and waits for outstanding replication. The second run passed the
audit with 204 training updates, 22 replay steps, 16 committed encoders,
80 installations and three restarts. The 222 predictions were reproduced.
Only node1 became ready. Its 14 ready calls had ten high-entropy and four
ambiguous cases. There were zero timer changes. The remaining 208 calls
were unready. The pilot measured protocol observations without independent
native class truth. Flower was outside this UDP run. The previous Windows
worker block remains documented.
[First attempt](../work/loopback-6c28a685/learning-audit.json) ·
[Final audit](../work/loopback-489d8030/learning-audit.json) ·
[Native replay](../results/experiments/native_replay/2bc7f421266442ebbacf123ba63514cd/verification.json)

From the repository root, run the following commands using PowerShell.
For a fresh run substitute the new printed output paths.

```powershell
.\.venv\Scripts\python.exe run_classifier_calibration.py --pilot
.\.venv\Scripts\python.exe run_classifier_calibration.py --held-out results/experiments/calibration_pilot/c9122fba19e845ba89ad7a676a1a0635
.\.venv\Scripts\python.exe run_recovery_replay.py --classifier --start-seed 7000 --seeds 5
.\.venv\Scripts\python.exe run_loopback_flower_resume.py --learn-cycles 8 --udp-only --port 25500 --peer-seed 9001 --learning-options docs/validation/native_learning_pilot.json
.\.venv\Scripts\python.exe verify_native_learning.py work/loopback-489d8030
.\.venv\Scripts\python.exe summarize_classifier_calibration.py results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1 work/loopback-489d8030
.\.venv\Scripts\python.exe -m pytest -q
```

The first full suite exposed a smoke-test conflict with optional slow
labels. Slow observations are now opt-in for ordinary deployments. A new
regression also caught provisional activation during low-confidence
fallback. The corrected evidence-aware path preserves existing timers
and provisional state. The final suite passed 217 tests with zero
warnings in 62.59 seconds. Python line counts and AST inspection verified
47 core modules, 249 lines maximum and 44 lines for the longest function.
PowerShell lacked wc. The experiment and replay checksums verified.
Subsequent native runner and fallback repairs changed source hashes
after the frozen simulation. The original sidecars remain attached
to the exact runs.
