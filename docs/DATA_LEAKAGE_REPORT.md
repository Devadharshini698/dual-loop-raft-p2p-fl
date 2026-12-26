# Experimental data leakage correction

## Verdict

The previous native Flower accuracy measured training examples. The earlier
failure studies also used injected causes as training labels, scripted evidence
or class-conditioned feature vectors. Those results cannot establish deployment
accuracy or generalization. The corrected runs expose a substantial failure of
the protocol-trained classifier on the selected held-out gaps.

The [scientific integrity report](SCIENTIFIC_INTEGRITY_REPORT.md) describes
the preceding checkpoint. This report supersedes its score interpretations.
The original artifacts and the 259-file legacy archive remain available.

## Measured results

The main run used seed 42. Its four checksummed artifacts are in
[`results/rq/6a61315ea5794a2f9c92a36b6b785f10`](../results/rq/6a61315ea5794a2f9c92a36b6b785f10/).
The [observations](../results/rq/6a61315ea5794a2f9c92a36b6b785f10/rq1_4_observations.json)
include predictions, labels, truth and per-class scores. The
[recovery trace](../results/rq/6a61315ea5794a2f9c92a36b6b785f10/rq5_trials.json)
records the decision and commitment events. All four artifact checksums and
the recorded source hashes matched the working files at verification.

### RQ1 — held-out protocol classification

Training used 1,581 resolved gaps from seeds 0–23. The held-out seed was 1042.
The population includes jitter as well as burst loss, restart, asymmetric
loss, partition and crash. The 67 scored gaps contain 14 link failures,
5 crashes and 48 healthy/slow observations.

| Actual class | Predicted link | Predicted crash | Predicted healthy/slow |
|---|---:|---:|---:|
| Link failure | 14 | 0 | 0 |
| Crash | 5 | 0 | 0 |
| Healthy/slow | 48 | 0 | 0 |

The protocol-trained MLP predicted link failure for every gap. Its macro-F1
was **0.115226** and crash recall was **zero**. The oracle upper-bound
reference scored **0.573024** and also missed all five crashes. It correctly
identified 12 link failures and 47 healthy/slow cases. The oracle is a
privileged training reference, with no guarantee that it wins.

The labeler disagreed with the scoring ledger on **24 of 67 gaps (35.82%)**.
All 24 were healthy/slow events labelled as links. A witness can confirm
that a peer remains alive while the direct path is slow. The labeler can
interpret that evidence as a link failure. The classifier's errors and the
labeler's errors are separate measurements. These results cover resolved
gaps only. The previous binary score of 0.773810 used 19 gaps and omitted
the healthy/slow class. The change in population and taxonomy prevents a
direct before-and-after estimate of the effect of leakage alone.

### RQ3 — transfer and cold start

Each arm received 500 updates. The 500-example held-out set had 11 distinct
crashes. All four arms detected all 55 peer predictions on those crashes,
with zero false crash calls. The five predictions per crash are correlated.

| Arm | Fresh-head macro-F1 |
|---|---:|
| Fast only | 0.124864 |
| Slow only | 0.000000 |
| Dual, uniform sharing | 0.085048 |
| Dual, drift weighting | 0.085048 |

The separate [matched smoke study](../results/experiments/matched/7eaf066234b54502aeebede15dbc6c8c/summary.json)
used seeds 300 and 301. Its first-peer rare-crash recall averaged zero for
fast, slow and combined training. The study uses a different training
schedule and evaluation unit from RQ3. Both results matter. A perfect score
on eleven crashes does not establish reliable crash discrimination.

### RQ4 and RQ5 — workload and recovery

RQ4 measured 100% final test accuracy on the synthetic linear task. Its
eight-point curve came from validation. This is separate from failure
classification. The classes are generated around well-separated centers.

| RQ5 outcome | Fixed timeout | Classifier gate |
|---|---:|---:|
| Completed trials | 16/16 | 16/16 |
| Mean crash stall, simulated ms | 146.375 | 110.375 |
| Link-related replacement leaders | 6 | 0 |
| Duplicate updates applied | 0 | 0 |

The gated classifier selected **likely link on all 16 trials**, including
the eight crashes. This is a policy outcome on four seed blocks. It supplies
no evidence of accurate crash recognition. Successful Raft recovery and
correct diagnosis are different outcomes.

### Flower and calibration

The [in-process Flower SDK check](../results/experiments/flower_split_smoke/e4629670c7574d27811f47f086f0a792/metrics.json)
used actual Flower 1.40.0 client fit/evaluate messages and server aggregation,
with a local Raft status fixture. Five clients contributed 450 training rows
per round. Round one validation scored 150/150 with loss 0.566109. Round two
test scored 150/150 with loss 0.354047. The check used a single synthetic
seed. It did not exercise networked Flower processes.

The [calibration run](../results/experiments/matched/728f331500e5428aaba05e7283360e51/flower_calibration.json)
contains 180 rows, covering 30 evaluation seeds, three encoder formats and
two calibration conditions. All 60 calibration seeds were disjoint from
evaluation. For original encoding, mean expected calibration error changed
from 0.351593 to 0.141528 and mean Brier score from 0.239662 to 0.053563.
The observed crash count was 20/20 in both conditions, with three and two
false episodes respectively. Mean final application test accuracy was
0.999778 for each format and condition. The control faults were simulated.
The application exchanged parameters through local UDP sockets.

## Corrections and information boundaries

### Application partitions

The native `flowerapp/dual_loop_flower/client_app.py` previously evaluated on
`x_train` and `y_train`. Each partition now uses independent NumPy
`SeedSequence` streams keyed by root seed, client partition and split.
The default client receives 90 training examples, 30 validation examples
and 30 reserved test examples. Each split retains a dominant class with
probability 0.70 and two minority classes with probability 0.15 each.
These probabilities describe the generator. Sample counts vary naturally.
The client rejects overlapping feature rows and training-set evaluation.
Fit uses only training data. Evaluation leaves the fitted weights unchanged.

The server requests validation until the last scheduled round, then test.
The intermediate stop in the resume runner sets `final-test=false`.
Sample-weighted evaluation reports the split and rejects mixed splits.
Historical log readers mark old training-shard scores explicitly. A new
run requires a fresh checkpoint and a consistent seed, client mapping and
configuration across the healthy and resumed paths.

The in-process Flower adapter and `physical_testbed/flower/` use separate
holdouts too. `src/fl/shards.py` generates the split streams. Round curves
and target-time calculations use validation. The final application score
uses the held-out test. The optional CIFAR-10 pilot now reserves 3,200
training, 400 validation and 400 test examples from the first training
batch. This remains a pilot split. It is distinct from the official
CIFAR-10 test set. No CIFAR-10 run was made here.

### Failure evidence and scoring

`src/fault_stream.py` returns four objects in order. They are immutable
observation frames, resolved protocol evidence, a pending count and a
separate scoring ledger. Observations contain delivered heartbeat timing,
witness replies, extracted features and optional alternate-path evidence.
They contain no injected cause, crash flag or future delivery timestamp.
The simulator owns the fault schedule. Scoring reads the condition at the
heartbeat send instant, never a future fault inside the resolution window.
`src/label_quality.py` holds the separate offline fault-history evaluator.
The protocol labeler freezes feature copies and accepts direct observations,
witnesses and expiration times.

The previous `derive_protocol_dataset` accepted truth and manufactured
matching replies. The replacement generates schedules and collects evidence
from actual simulated message delivery. It uses independent streams for
train, validation, test and adaptation, with sample identities consisting of
trace seed and observation time. Its training projection returns only
features and protocol labels. Confidence weights come from the labeler.
The scoring projection retains truth for comparison. Sampling follows
resolved observations without selection by correctness. The rare schedule
allocates 5% probability to restarts. The resulting crash prevalence is
measured separately.

The shared classifier training corpus uses 180 observed gaps, seed 39021.
It replaces the old vectors drawn directly from class centers. The explicit
oracle reference in RQ1, the stable study and contribution study uses
injected labels only on the training partition. These fitted oracle models
are kept out of the recovery planner and online update path.

### Prequential order

`src/evaluation_protocol.py` predicts with the current parameters and yields
a copy of the probability vector before releasing labels due at that tick.
Labels resolved later cannot affect a prior prediction. Unresolved evidence
never reaches the optimizer. RQ2 saves the pre-update probabilities and
separate actual classes. The matched RQ3 training loop records predictions
before each update on its already resolved training corpus. Its test set
remains frozen. The native learning adapter logs scores and update counts
at suspicion creation and trains on the frozen snapshot after resolution.
Stale witness evidence from before the suspicion is ignored.

The recovery replay now waits for two heartbeat intervals of observed silence
and collects witness evidence for 20 ms. It no longer sets the prediction
from the injected cause or uses the fault onset as the witness cutoff.
Client delivery uses the simulated network. The recovery trainer accepts
direct evidence and negative witness reports through the existing labeler.
Unconfirmed examples are omitted. The trainer uses seeds 0–23 and rejects
overlapping replay seeds. The simulator still owns fault injection, event
accounting and verification. Planner inputs remain local probabilities,
entropy, readiness and available timing information.

### Taxonomy and calibration

The classifier has three classes. Link failure is 0, crash is 1 and
healthy/slow is 2. Healthy and slow share one class. Unresolved evidence
is -1 and excluded from training. A prediction abstention is a separate
column in the confusion matrix. Macro-F1 averages the three class scores,
with zero for a class with no true or predicted examples. Binary alarm
scoring uses crash versus all other conditions. The two-fault recovery
study reports a conditional link-versus-crash score with a third prediction
counted as a miss. These metrics have different denominators.

Feature normalization uses fixed protocol scales and a trailing window.
No test-set normalization, threshold search or hyperparameter tuning
occurs in the corrected runs. The existing 0.60 action threshold and
other configured parameters were held fixed. Prior exploratory policy
selection remains a limitation. Calibration uses a frozen model and
separate validation seeds 101000–101059. The calibrator rejects test
fitting and reused seeds, and the evaluation runner checks disjointness.
The previous calibration table remains historical. Without an explicitly
fitted calibrator, the monitor reports the raw score.

## Historical values requiring action

| Evidence | Required treatment |
|---|---|
| Native distributed 99.78% in the manuscript, prior native logs and Observatory comparisons | Relabel as training-shard accuracy. Rerun the healthy and interrupted native jobs with fresh checkpoints before claiming held-out accuracy. |
| Earlier 100% RQ1, zero noise, 0.773810 binary F1 and stable classifier tables | Retain only as historical fixture or binary results. Rerun on disjoint message traces with all three classes and report support and coverage. |
| RQ3 historical rare recall, fresh-head and restart F1, including the earlier 23-crash result | Rerun using protocol-derived labels and separate evaluation streams. Report distinct crashes separately from peer predictions. |
| Earlier RQ2, rare-guard, partition, calibration, compact-encoder, alarm and recheck studies | Recompute from fixed training partitions with chronological updates. Earlier class-conditioned training and binary collapse affect both predictions and downstream metrics. |
| Prescribed diagnostic replay and prior 70% classifier accuracy, 24/120 actions, 96 fallbacks and associated timings | Retain as controlled or oracle-supervised historical studies. Rerun with the observed-silence trigger and protocol training. |
| Previous application FL curves, target times, CIFAR-10 pilot and final scores including 99.967% and 99.850% | Relabel the curves by their actual population. Rerun with separate validation and test data. New client streams change training digests, so recompute paired recovery and traffic results together. |
| Demo accuracy and prescribed evidence | Illustrative component checks only. Exclude them from scientific comparisons. |

The current manuscript and previously generated PDFs and slides are historical
documents. The new experiments do not retroactively validate their claims.
Past committed-prefix and digest checks remain evidence of those executions.
The corrected data path needs its own multi-process verification.

## Verification and limitations

The suite retains the 167 earlier cases and adds 12 tests in
`tests/integration/test_data_leakage.py`. The tests cover split reproducibility,
row and identity overlap, changing evaluation labels without changing fitted
weights, native split routing, SDK aggregation, hidden-state substitution,
future fault invariance, delayed learning, frozen feature replay, recovery
input isolation, multiclass scoring and calibration guards. The earlier
stream consumers and binary test now pass the separate ledger and declare
their scoring scope explicitly.

| PowerShell command | Outcome |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | 179 passed in 35.92 s, zero warnings |
| `.\.venv\Scripts\python.exe run_evaluation.py --seed 42` | Five RQs, 9.17 s, four verified artifacts |
| `.\.venv\Scripts\python.exe run_matched_study.py --seeds 2` | Completed. Both partition monitors missed nine of 30 short restarts in the separate partition cohort |
| `.\.venv\Scripts\python.exe run_contribution_study.py --runs 2` | Completed with paired raw results, no small-sample interval |
| `.\.venv\Scripts\python.exe run_recovery_replay.py --classifier --start-seed 100 --seeds 2` | Four policies, eight completions each. Four of eight cause-specific actions were correct per policy |
| `.\.venv\Scripts\python.exe run_calibration_study.py` | 180 observations, 60 validation seeds and 30 disjoint evaluation seeds |
| `npm.cmd run build --prefix frontend` | 2,209 modules built |
| `.\.venv\Scripts\python.exe run_loopback_flower_resume.py --raft-manifests --port 21860` | Blocked after Raft election. Windows Application Control denied the Flower worker launch with WinError 4551. The healthy CLI timed out after 260 s |

The failed attempt is retained in
[`work/loopback-df0128ed/superlink.log`](../work/loopback-df0128ed/superlink.log).
It produced no completed Flower training or recovery measurement. The local
SDK check ran through `sdk_rounds` in the new integration test module.
The environment used Python 3.12.10, NumPy 2.5.4 and Flower 1.40.0.
PowerShell lacked `wc`. Python line counting and an AST walk covered all
37 source modules. The maximum module size was 249 lines, and the maximum
function size was 44 lines. No Raft voting, quorum or log-matching change
was required.

The remaining research risks are selection of resolved gaps, overlapping
conditions, fixed synthetic workloads, prior tuning on related scenarios
and small independent seed counts. The single-laptop test has no evidence
of physical multi-machine tolerance. Before submission, freeze the chosen
protocol and run a new held-out cohort with paired seed-level uncertainty,
unresolved coverage and full native recovery verification on an approved
environment. The corrected smoke studies do not establish superiority.
