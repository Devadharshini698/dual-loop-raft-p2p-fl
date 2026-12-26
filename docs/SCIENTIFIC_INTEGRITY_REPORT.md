# Scientific integrity report

> Historical checkpoint. See the [data leakage report](DATA_LEAKAGE_REPORT.md)
> for revised evaluation methods and results. The values below describe the
> earlier implementation only.

## Decision on the evidence

Withdraw the original RQ3 ranking and both original RQ5 comparisons. The old
experiments cannot establish a causal benefit of dual-loop training or gating.
The corrected seed-42 run shows a trade-off, and the small smoke runs establish
that the measurement pipeline works. They do not establish population effects.

The audit covered the research entry points, protocol and workload code,
secondary runners and summaries, Observatory API and frontend, tests, README,
and `outputs/current_manuscript/Manuscript_Native_Validation.tex`. The latter
already separates prescribed diagnoses, classifier replay, and single-host
process experiments. Its separate studies require their own raw evidence.
The audit did not change Raft votes, quorum, term progression, log matching,
the failure model, encoders or alarm policies.

## Preservation and provenance

The archive in `results/legacy/pre-integrity/` contains 259 pre-existing files
(40,215,642 bytes) from the flat RQ, demo and contribution outputs and the
`matched`, `recovery` and `recovery_classifier` trees. All 259 copies matched
the original bytes. Original paths remain intact for historical readers. Other
historical logs, manuscripts and presentation exports remain in place. Treat
legacy numbers as records of what was reported. Their presence does not
establish validity.

Fresh RQ runs use `results/rq/<run-id>/`. Other studies usually use
`results/experiments/<study>/<run-id>/`. Each invocation gets a distinct
directory. Explicit CSV and demo output paths use exclusive creation. Raw
data, summaries and intermediate results from earlier runs remain available.
The latest run is selected by artifact time, never by score. A failed or
partial run can leave diagnostic files without a completed summary.

`experiment_artifacts.py` records the seed or seed set, configuration, Git
HEAD, experiment type, input source, measurement method, Python and NumPy
versions, source hashes and artifact SHA-256 in adjacent provenance JSON.
Native process logs and operational state use run-level provenance. A
deterministic input with no PRNG can have a null seed. The RQ record also
includes the Flower backend. A checkout with uncommitted changes requires the
actual source files as well as the commit. Here HEAD was
`167c1bf9a510ff5797fa7a9542520751be12d92c` with a modified working tree.
Checksums detect accidental changes. They cannot authenticate the origin of
the data. For publication, archive the exact source snapshot, environment,
input data, raw trials and sidecars together.

## Problems and corrections

| Area | Previous behavior | Current measurement and interpretation |
|---|---|---|
| RQ1 | The supplied class selected synthetic fault evidence. Every twentieth row was withheld. Noise and coverage largely followed the fixture. The oracle received more rows. | Both models see the same resolved gaps from simulated messages. The held-out injected state is scored independently of the resolved label. Training uses seeds 0–23, six passes and identical initialization. The protocol arm uses confidence weights, the oracle uses unit weights. |
| RQ2 | Timing methods ran on one interval stream. ML used a different relabelled feature distribution. The recovery criteria differed. Suspicion counts and a nominal 235 ms interval were used as election rates. | The same 12 streams feed all six methods. Score binary alarms against sampled node state after the first 40 samples. Recovery is the first 20-sample window with at least 85% accuracy that maintains that level through the end. Report recovered and unrecovered cases, missed crashes and false episodes per healthy hour. |
| RQ3 | Training exposure, label quality, regime and repetition differed. One ablation received corrupted labels. The trained model's own score was described as cold start. | The four arms use identical ordered per-peer data, labels, starting weights, base rate, update budgets and test set. The cold score uses a separate model with a fresh head. |
| RQ4 | Elapsed wall time was called CPU time. Parameter bytes were called memory and message overhead. A missing target could look like zero latency. | Time eight available rounds with a wall clock. Count model and accepted client parameter bytes separately. Preserve a missing target as unavailable. Record the actual accuracy curve. |
| RQ5 | The fixed arm added one handover per loop and appended 225 ms. The gated arm counted provisional activations using prescribed scores and treated a 135 ms planner timeout as stall. | Count observed vote requests, replacement leaders and buffer releases separately. Use the virtual clock at verified round commitment relative to work readiness. Retain noncompletion and reference digests. |
| Matched studies | A small-sample interval helper returned the first value as the mean. A clipped feature stood in for contact age. Some false-duration totals excluded censored samples. | Use the mean of every observed value, omit bootstrap limits below ten observations, measure age from reply timestamps and include all false samples in total duration. Report missing pairs and censored episodes. |
| Calibration and encoder studies | The requested fault override could be ignored. Some validation scripts asserted equal outcomes across formats. | Apply the requested schedule and record it. Preserve observed differences and failures. Keep the Flower backend, model consistency and safety checks. |
| Observatory | Scripted probabilities, counters, timing and a synthetic recovery curve were mixed with benchmark tables. The verification headline could claim ten passes regardless of results. | Mark scripted playback as illustrative. Derive the displayed check count, confidence, timeout, buffer count, model bytes, drift and sample accuracy from the component state. Read research results from saved artifacts. |

### RQ3 matched protocol

| Arm | Old examples × epochs | Old updates | New updates | New treatment |
|---|---:|---:|---:|---|
| FastLoopOnly | 20 × 2 | 40 | 500 | Local drift adaptation |
| SlowLoopOnly | 100 × 2 | 200 | 500 | Fixed local rate with shared encoder |
| DualLoop_NoDriftWeighting | 600 × 4 | 2,400 | 500 | Local adaptation and uniform sharing |
| FullDualLoop | 840 × 8 | 6,720 | 500 | Local adaptation and drift-weighted sharing |

The full arm had 168 times the local-only update budget. It also repeated
regime B. The unweighted arm rotated every other B label and replaced every B
crash label with link failure. The new comparison applies no label corruption.
All arms train five peers on 60 A and 40 B examples each, one pass, with the
same 0.05 base learning rate and no arm-specific tuning. Each peer starts
with the same seeded parameters. Sharing arms aggregate every 20 steps using
the existing trimmed aggregator. Personal heads stay local. The local-only
arm has no peer exchange by design. An equal update budget does not imply
equal communication cost or information exchange.

The training and held-out synthetic class priors are 45% link, 5% crash and
50% healthy-slow. The held-out B set contains 500 distinct examples. Scores
pool five peer predictions per example. The independent sample size is the
number of distinct examples, not the prediction count. All fresh heads start
at seed + 7000. Sharing arms receive the final encoder, while the local-only
control starts from initialization. The zero-shot score measures an encoder
with an untrained head. It cannot establish restart performance. The separate
matched study tests restored heads and adaptation after 15 samples.

### RQ5 event definition

The two arms replay the same four seeds (1168–1171 for seed 42), two faults
and two training stages. Both use five voters, four clients, the same initial
receipt, message delays, fault schedule, input features and preflight probes.
The fixed arm keeps ordinary Raft timing and activates provisional buffering.
The gated arm uses an offline classifier trained on seeds 0–23 and the
existing planner. Neither receives the scripted diagnosis used by controlled
replay. The harness knows the fault onset and calls the decision at +60 ms
with readiness supplied. Remaining training time is an input. This is a
controlled recovery experiment with a frozen classifier.

The trial observes leader and commit transitions on message receipt, with
5 ms inspections as a backstop. A completion requires a committed round whose
digest matches the uninterrupted reference. Stall is the commitment timestamp
minus the work-ready timestamp. Completion latency starts at fault injection.
The 1,560 ms observation horizon leaves an unfinished trial with a null stall
and an explicit incomplete count. Crash means are conditional on completion.
Election starts count distinct candidate-term vote requests. Link handovers
count distinct replacement leader terms during a link-fault trial. A buffer
release counts the transfer out of the provisional queue. These three events
can differ. The legacy 20 and 0 figures were labelled handovers, and neither
was a measured election count.

## New observations

The following values come from `results/rq/a41c5e1291c64fd8acfb1a805ea86c89/`.
The four artifact checksums were verified. The RQ1–4 observation file contains
labels, predictions, per-scenario detector records and round accuracies.
The RQ5 trial file includes event times, features, terms, completion and
reference digests. The summary and CSV are derived from that execution.

* RQ1 scored 19 resolved gaps, with zero label errors. Both classifiers
  scored 0.773810 binary macro-F1. Four link gaps were classified as crashes.
  A zero error count on selected resolved gaps leaves uncertainty about
  unresolved cases and other distributions.
* RQ2 recovered in 10 of 12 scenarios for each method. The average recovery
  time is conditional on those ten cases. The online arm is a local learner.
  The rate is an extrapolation from short simulated exposures.
* RQ3 evaluated 23 distinct crashes. Fast-only caught 111 of 115 peer
  predictions, with 15 false crash calls and fresh-head macro-F1 0.537123.
  Each sharing arm caught 115 of 115 with zero false crash calls and
  fresh-head macro-F1 **0.000000**. The tied sharing arms give no evidence
  of an incremental drift-weighting benefit. The zero-shot transfer result
  warrants investigation before any warm-start claim.
* RQ4 observed one unavailable round, 168 model parameter bytes and 7,560
  accepted client parameter bytes. The synthetic task reached its target at
  2,000 virtual ms. This run measured 1.684388 wall ms per available round.
  These values exclude process memory, packet headers, retries and network time.

| RQ5 outcome | Fixed + provisional | Classifier + gated |
|---|---:|---:|
| Completed trials | 16/16 | 16/16 |
| Completed crash trials | 8/8 | 8/8 |
| Mean crash stall, simulated ms | 160.125 | 115.125 |
| Election starts on eight link trials | 8 | 6 |
| Replacement leaders on link trials | 4 | 6 |
| Buffer releases | 8 | 8 |
| Reference digest matches | 16/16 | 16/16 |
| Duplicate contributions applied | 0 | 0 |

The gated arm had 14 fallbacks and two link actions. It had fewer link election
starts and more link-related leader changes. The timing difference cannot be
attributed to successful crash classification. Four seed blocks are too few
for a general performance claim.

## Fixtures and research boundaries

`run_live_demo.py`, `server/sim_bridge.py` and the Observatory playback contain
intentional teaching inputs. The sample shift, labels, witness replies, boot
IDs, role changes, term numbers, encoder versions, peer reports, imposed
outlier, telemetry lag, log lengths, planner probabilities, topology and
story milestones are scripted. The shift counter counts samples since the
fixture changed. The illustrative clock advances in 50 ms ticks. The
probability cards display prescribed inputs. The demo's confidence alarm,
training accuracy and planner outputs are computed on those inputs. The
legacy arena is excluded from the active view. Demo checks exercise component
contracts and have no hypothesis-testing role.

`src/evaluation_protocol.py` and `run_contribution_study.py` remain
class-conditioned fixtures. The oracle now sees the same 228 retained rows
as the protocol arm. The remaining comparisons describe synthetic predictions,
planned timeouts and activation flags. The controlled mode of
`run_recovery_replay.py` uses prescribed diagnoses. Its classifier mode uses
held-out observations. The secondary recheck experiment changes evidence,
timing and training exposure (one versus two vectors per training trace).
It cannot isolate a recheck-only effect.

The Observatory reads RQ CSV data with provenance and checksum verification.
Missing RQ data produces an empty table and instructions. Tampering returns
HTTP 409. Matched, classifier replay and native comparison panels distinguish
historical data from current artifacts. The process panel reads saved local
logs. A saved result is evidence of a past run. It does not establish
current execution or physical multi-machine operation.

## Changed assertions

| Test file | Removed condition | Replacement |
|---|---|---|
| `tests/integration/test_rq_experiments.py`, H1 | Oracle gap ≤ 0.08, F1 ≥ 0.90, noise < 0.10 | Recount held-out gaps and discrepancies, check both F1 ranges |
| Same file, H2 | Faster recovery than static ML and fewer alleged elections than fixed | Common denominators, missing recovery, nonnegative misses and episode rates |
| Same file, H3 | Full strictly wins recall and cold F1 | Record actual ordered training calls for all arms, verify labels, update totals, prediction shapes, hit counts, false calls and support |
| Same file, H4 | Accuracy ≥ 80%, target always reached, model < 10,000 bytes | Reproduce the workload independently and verify the curve, final accuracy, target or absence, parameter sizes, one deliberately unavailable round and nonnegative time |
| Same file, H5 | Gated strictly wins both stall and handovers | Replay identical traces twice, verify feature parity, reconstruct times and counts, check digests, duplicate rejection and incomplete trials |
| Same file, output test | Only file size and section presence | Retain format checks and verify distinct paths, provenance, hashes and raw observations |
| `tests/integration/test_rare_guard.py` | Enhanced actions ≥ baseline and false actions ≤ baseline | Matched support, feasible action counts and recall reconstructed from the matrix |
| `tests/integration/test_partition_guard.py` | Equal crash delays, zero misses, zero false duration in one case and positive duration in another | Repeatability, duration quantization, bounds and outage accounting for each arm |
| `tests/integration/test_live_demo.py` | Shift accuracy > 85% and final accuracy ≥ 80% | Valid accuracy bounds, retain drift, gating, handover and timeout checks |
| `tests/integration/test_observatory_api.py` | Implicit built-in benchmark availability | Missing artifact, seed 73 fixture, null preservation, checksum rejection and explicit demo mode |
| `tests/unit/test_fast_loop.py` | Synthetic post-shift accuracy > 85% | Check classifier output against a separate forward calculation and training counts. Keep readiness and drift checks |
| `tests/unit/test_self_labeler.py` | Agreement > 90% and noise < 10% on scripted evidence | Exact expected labels and zero mismatches for 200 known inputs |
| `tests/unit/test_contribution_study.py` | Two-seed interval required | No interval for two pairs, finite mean, interval arithmetic on ten deterministic fixture pairs |

Fixed-input protocol tests remain useful for regression. The gradient,
timing budget, quorum, log, receipt, retry, safety-floor and exact recovery
checks remain in place. A test passing establishes the specified behavior
on its inputs. It does not confirm a research hypothesis.

## Files modified and remaining reruns

* Research core and measurement helpers — `src/evaluation.py`,
  `src/evaluation_protocol.py`, `src/rq_studies.py`, `src/matched_metrics.py`,
  `src/witness_study.py`, `experiment_artifacts.py`, `run_evaluation.py`,
  `run_repeated_evaluation.py`, `run_contribution_study.py`,
  `run_recovery_replay.py`, `run_matched_study.py`, `run_rare_study.py`
  and `run_partition_study.py`.
* Secondary experiments — `run_flower_network_validation.py`,
  `run_raft_fl_independent.py`, `run_integrated_alarm_validation.py`,
  `run_adaptive_contact_study.py`, `run_refined_contact_study.py`,
  `run_compound_alarm_holdout.py`, `run_confidence_alarm_holdout.py`,
  `run_incremental_validation.py`, `run_election_retry_fresh.py`,
  `run_double_retry_validation.py`, `run_jitter_retry_validation.py`,
  `run_stable_retry_validation.py`, `run_short_coalesce_validation.py`
  and `run_retry_barrier_validation.py`. Other secondary runners use the
  shared study writer. The `summarize_*` scripts read explicit inputs or
  historical data. They preserve error counts and conditional summaries.
* Local measurements — `benchmark_latency.py`, `run_physical_demo.py`,
  `physical_testbed/demo.py`, `physical_testbed/load_trial.py`,
  `physical_testbed/snapshot_smoke.py`, `run_mininet_study.py`,
  `run_loopback_flower_probe.py`, `run_loopback_flower_resume.py`,
  `run_matched_native_validation.py`, `summarize_validation.py` and
  `summarize_native_profile.py`.
* Presentation — `README.md`, `run_live_demo.py`, `server/app.py`,
  `server/sim_bridge.py`, `frontend/src/App.jsx`, `BrainMonitor.jsx`,
  `EvidencePanel.jsx`, `MatchedStudy.jsx`, `RecoveryComparison.jsx`,
  `LoopbackEvidence.jsx`, `Ledger.jsx`, `VerificationPanel.jsx` and Vite
  production assets. The test files are listed above.

Withdraw the old flat RQ tables, the corresponding repeated statistics and
any slides, reports or screenshots that use them as experimental evidence.
The old 100% RQ1 and zero-noise claim, RQ2 election rates and mixed recovery
ranking, RQ3 superiority and cold-start claims, and RQ5 225/135 ms and 20/0
comparisons require replacement. The 135 ms planner floor remains a valid
configuration value for the demo. Historical RQ4 CPU, memory and network
interpretations require new instrumentation. Recompute matched contact ages,
censored durations, small-cohort means and calibration studies using the
correct schedules. Retain the raw attempts behind any conditional summary.

Before publication run the full repeated RQ study, full matched study and
classifier replay with preregistered seeds. Keep training and evaluation
disjoint. Use paired seed-level differences, disclose missing pairs, and
report uncertainty alongside absolute results. The repeated runner provides
per-arm bootstrap intervals using 2,000 resamples for at least ten observed
seeds. These are descriptive, conditional on the sampled scenarios and
shared training corpus. They are not paired significance tests.

The native manuscript's separate controlled, classifier and single-host
results must be reconciled with their own raw trials. No native recovery,
Mininet, CIFAR-10 or multi-machine study was rerun here. The synthetic
feature distributions encode class information. The injected suspicion time,
short horizon, scripted training delays, limited seeds, reused training
corpus and selected schedules limit generalization. The native suspicion
path uses timing and witnesses. Shared local storage and explicit Flower
resubmission constrain the process trials. Encoder payload sizes alone
cannot explain total traffic differences. Keep native and simulator claims
separate. The current smoke evidence is insufficient for publication claims
of superiority.

## Verification transcript

Commands were run in the repository root in PowerShell. The virtual
environment supplied the Python interpreter.

| Command | Outcome |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | Final run 167 passed in 22.50 s, zero warnings |
| `.\.venv\Scripts\python.exe run_evaluation.py` | Seed 42, all five RQs, 6.33 s, four verified artifacts |
| `.\.venv\Scripts\python.exe run_repeated_evaluation.py --runs 2 --seed 43` | Seeds 43 and 44, raw rows and summary, no confidence intervals |
| `.\.venv\Scripts\python.exe run_matched_study.py --seeds 2` | Two primary seed blocks, separate 30-seed partition study. Both monitors missed six of 30 short restarts. Recomputed held-out means 302.5 and 252.5 ms matched the saved rows |
| `.\.venv\Scripts\python.exe run_recovery_replay.py --classifier --start-seed 100 --seeds 2` | Four policies, eight completions and eight fallbacks each |
| `.\.venv\Scripts\python.exe run_contribution_study.py --runs 2` | Fixture raw and paired CSV, no confidence intervals |
| `.\.venv\Scripts\python.exe -X utf8 run_live_demo.py --pause 0 --no-color` | Ten illustrative checks passed |
| `.\.venv\Scripts\python.exe summarize_incremental_validation.py` | New conditional summary of historical inputs, no new trials |
| `npm.cmd run build --prefix frontend` | Vite built 2,209 modules |
| `.\.venv\Scripts\python.exe -m compileall -q -f -x "node_modules|work|outputs|\.venv|results|\.git" .` | Successful syntax check |

Earlier checks exposed Windows text decoding errors, a duplicate feature
observation and a test that inspected the RQ4 task before construction.
Those were corrected before the final run. PowerShell lacked `wc`. A Python
line count and AST walk covered all 34 source modules. The largest module
was 249 lines (`src/core/raft_node.py`) and the longest function was 42 lines
(`stream` in `src/fault_stream.py`). No core dependency was added.
