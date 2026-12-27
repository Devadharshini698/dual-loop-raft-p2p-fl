# Matched native recovery policy pilot

## Executive assessment and provenance

Prompt 9.8B's published source baseline is `bce5a26076c93eb5b1ab252dd92a69e1ba2597a2`. Its single-host UDP runs verified local classifier updates, committed learned encoder exchange, installation and replay. Two native Raft–Flower recovery cases reconstructed the exact two-round model after faults. They did not establish a comparative ML recovery advantage: the first applied two likely-link timer changes, while the final-source rerun applied none. The surviving peers relied on one host's shared local SQLite storage and runner-managed Flower resubmission. No independent-host result exists.

The [frozen machine-readable protocol](../results/experiments/native_validation/matched-policy-9.8c/protocol.json) was written before opening Prompt 9.8C pilot outcomes. It predeclares development seed 42, calibration seed 52 and evaluation seeds 101–103. Application seed is `peer seed + 10000`, passed separately to Flower. The 60-cycle learning warm-up for local and dual treatments was selected from **development-only** Prompt 9.8B observations: 8 and 30 cycles produced no ready predictions; 60 cycles produced readiness. Standard and witness arms have no deliberate learning warm-up. Warm-up duration and resource cost must be reported separately and included in total system cost. The synthetic Flower task has five clients, disjoint 90/30/30 train/validation/test examples per client, two logical rounds, two local epochs and FedAvg. The predeclared initial fault is the existing compound Raft leader and ServerApp interruption. It is not a simple single-leader crash.

## Four treatment definitions

| Arm | Runtime policy | Warm-up cycles | Encoder sharing | Intended recovery action |
| --- | --- | ---: | --- | --- |
| Standard | `standard` | 0 | off | Conventional Raft timeout; no applied ML advice |
| Witness | `witness` | 0 | off | Bounded positive-witness timeout only |
| Local | `ml` | 60 | off | Local classifier advice through the existing safety gates |
| Dual | `ml` | 60 | on | Local classifier advice plus committed shared encoders |

All four use the same Raft log, voting, quorum, manifest, checkpoint and Flower application mechanisms. `run_matched_policy_pilot.py` records each exact command, exit code, run location and independent verification result. `verify_loopback_recovery.py` rejects a healthy reference with a different application seed. `verify_native_learning.py` replays local and dual prediction/training events and committed aggregates. The actual observations, not configuration names, determine whether an arm activated its intended treatment.

## Cold start and observation population

The unchanged readiness rule requires at least 15 trained labels, including at least two crash and two link-failure examples. The 9.8B native 8- and 30-cycle pilots had zero ready predictions; the 60-cycle pilot had 156 ready prediction events but only 29 applied likely-link advice events. Initial suspicions still abstained for not-ready models, high entropy or ambiguous silence. Crash and complete partition can produce indistinguishable early observations, so abstention is appropriate. Encoder installation and peer restarts further change which version is used, although the replay verifier checks persistence and head preservation.

The default native pilot generated no healthy/slow training labels. One reason is mechanical: follower suspicion starts after roughly 1.5 heartbeat intervals, while the self-labeller's healthy/slow resolution window is approximately 1.0–1.5 intervals with supporting slowdown evidence. The optional `slow_observations` path is off by default; enabling it for only one treatment would be unfair. This pilot does not synthesize or inject healthy/slow labels. Independent fault labels remain outside the operational learner; protocol labels alone cannot establish classifier accuracy.

## Measurement contract

Each arm gets a compatible healthy reference, followed by the same declared compound fault type. The verifier requires staged contributions, observed uncommitted proposal, quorum commitment, ordered fault markers, separate leader replacements, equal committed prefixes, two logical rounds, five distinct contributions per round and exact checkpoint equality. A process exit code alone does not imply a delivered fault. Each failed, timed-out or invalid run remains in `trial.json` and `controller.log`.

The primary measured recovery interval is fault start to committed round manifest (`commit_after_fault_s`). The observed second failover and explicit final Flower resubmission intervals are distinct. Advice coverage is counted per prediction and per unique suspicion episode; advice during warm-up is not credited as recovery benefit. The treatment collector uses the fault marker and final recovery evidence timestamps to separate those intervals. This single-host wall-clock boundary is approximate and should not be treated as a general failure-detection latency.

The native status stream exposes UDP payload counters by message category and sampled process CPU time. It does not completely measure Flower TCP bytes, full-machine CPU, process peak RAM or storage write amplification. Resource claims must state these omissions. A synthetic held-out accuracy of 1.0 is an application integrity health check, not evidence of real-data generalization.

## Prior negative-transfer evidence

The separate controlled simulator study found mixed encoder sharing: pooled macro-F1 rose from 0.3806 to 0.4377 without replay, but fell from 0.4796 to 0.4328 when replay was included. Peer-level effects varied, and a rare cohort contained only three crashes. These figures do not determine the native policy comparison. The pilot will compare local and dual learning using the same warm-up budget and fault family, while reporting their actual resolved-label counts and any missing operational advice.

## Development pilot outcomes

The four-arm **development seed 42** pilot completed in the predeclared order standard, dual, witness, local. Each arm ran a healthy reference and a delivered compound Raft–Flower interruption with peer seed 42 and application seed 10042. The fault controller targeted the leader observed at the trigger, so treatment runs shared a fault **definition**, not identical leader identities or packet-level timing. The underlying source hashes relevant to Raft, Flower and learning matched across the four arms. All four fault runs passed `verify_loopback_recovery.verify_fault`; local and dual also passed `verify_native_learning.verify`. Every recovered checkpoint had the same SHA-256 `3fbf15a0575b58e44d2cff4eb712eccc0e53121bddac37641e7c4ebc50008152`, two logical rounds, five unique contributions per round and held-out synthetic test accuracy 1.0. Fault markers, uncommitted proposal evidence and equal committed prefixes were present. These are four bounded single-host observations, not a general proof of Raft safety. The fixed execution order within one block could also confound timing; multiple blocks with balanced order would be required for inference.

| Arm | Fault → committed manifest | Learning updates | Ready prediction events | Applied advice, whole fault run | Applied advice during recovery | Recovery elections | Encoder installs | Result |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Standard | 1.203 s | 2 | 0 | 0 | 0 | 2 | 0 | verified |
| Witness | 1.219 s | 0 | 0 | 0 | 0 | 2 | 0 | verified |
| Local | 1.328 s | 147 | 121 | 16 | **0** | 2 | 0 | verified |
| Dual | 1.906 s | 138 | 112 | 19 | **0** | 2 | 130 | verified |

The 16 local and 19 dual advice events happened during the broader fault run, principally the 60-cycle learning warm-up. Local recorded 256 prediction events across 169 suspicion episodes, so applied-advice coverage was 16/256 per prediction; dual recorded 252 predictions across 161 episodes, with 19/252 per-prediction coverage. These event counts are correlated and are not independent trials. **No advice occurred during the measured recovery window**: 0/5 local predictions and 0/4 dual predictions. In that window local had five ready predictions and all five fell back for high entropy; dual had four ready predictions, three high-entropy fallbacks and one ambiguous-silence fallback. The witness arm applied no bounded witness timeout in this delivered scenario. The two observed recovery elections per arm correspond to the planned consecutive leader replacements; unnecessary election counts remain unverified because this pilot did not independently classify every earlier election. In the standard fault run, passive telemetry and local training produced two healthy/slow labels despite no ML timer action. Therefore its sampled CPU cost is not a pure Raft implementation with all classifier code removed. The native learner was **not drained** during combined Flower execution; `finish_udp_trial` drains only `--udp-only` trials, and combined status traces show `learning_draining=false`. The absence of recovery-phase advice reflects the observed probability/evidence gates, not disabled execution.

The local and dual arms had the same **scheduled** 60-cycle warm-up, but process timing produced different actual training counts (147 versus 138). The pilot did not equalize or fabricate labels. Standard and witness skipped deliberate warm-up. The local run recorded 122 link, 25 crash and zero healthy/slow resolved labels plus 16 unresolved. Dual recorded 116 link, 22 crash, zero healthy/slow and 20 unresolved. No independent ground-truth classifier evaluation set was available in these native trials, so macro-F1, crash recall, Brier score, calibration error and selective risk are **unverified**, not calculated against the self-generated labels. The standard run's two healthy/slow labels show that the class is reachable under another event population; they do not repair the zero-class warm-up problem for local or dual.

### Paired differences and resource scope

On this single development block, dual minus standard fault-to-manifest time was **+0.703 s**; dual minus witness **+0.687 s**; dual minus local **+0.578 s**; and local minus witness **+0.109 s**. Positive means slower in this particular run. No treatment applied advice during the recovery window, so these differences cannot be credited to or blamed on an ML decision. Native scheduling, different elected leaders and process load remain confounders. One seed supplies no defensible confidence interval, significance result or recovery-success rate beyond 1/1 per arm.

| Arm | Fault-trial duration | Startup + warm-up | Sampled Raft UDP payload | Sampled peer CPU | Flower TCP / peak RAM |
| --- | ---: | ---: | ---: | ---: | --- |
| Standard | 201.1 s | 0 | 8.82 MB | 50.6 s | unmeasured |
| Witness | 229.1 s | 0 | 9.26 MB | 64.2 s | unmeasured |
| Local | 255.6 s | 67.8 s | 10.23 MB | 79.6 s | unmeasured |
| Dual | 292.3 s | 74.0 s | 61.56 MB | 142.3 s | unmeasured |

These are sums of the last per-process **sampled** status counters across restarted peer streams, not complete wire traffic or full-machine resource use. Flower TCP bytes, packet framing, peak memory, held-out loss and write amplification were not measured. The dual run's UDP categories include 0.87 MB `ENCODER_REPORT` and 57.76 MB `HEARTBEAT` payload. Heartbeats can carry encoder versions, but their frequency, sizes, retransmissions, election activity and longer run duration vary. The 51.3 MB dual-versus-local total difference must **not** be attributed solely to encoder sharing without a category- and event-matched decomposition. Persisted SQLite checkpoint contents and model digest matched; storage write volume was not measured.

### Research hypotheses and decisions

| Research hypothesis | Verdict | Supporting evidence | Limitation |
| --- | --- | --- | --- |
| Native recovery remains correct across four treatments | Supported for this bounded pilot | Four fault/healthy pairs verified exact two-round models and committed prefixes | One seed, one compound fault family, shared local storage, explicit resubmission |
| Witness recovery improves upon standard Raft | Inconclusive | Witness run verified recovery, but applied no witness timer change during the measured fault | No targeted positive-witness recovery event in this pilot |
| Local ML improves upon witness rules | Not supported under tested conditions | Five ready recovery predictions, zero applied advice; local fault-to-manifest interval was longer in one run | No replicated evaluation, no causal ML intervention |
| Dual sharing improves upon local ML | Not supported under tested conditions | Dual installed committed encoders, but had zero recovery advice, higher sampled traffic and longer interval | Different resolved-label counts and process timing; no independent classifier accuracy |
| Full dual loop improves upon standard Raft | Not supported under tested conditions | Both recovered exactly; dual had no recovery advice and one-run interval was longer | One seed cannot establish inferiority or superiority |

**Mandatory verdicts:** matched native benchmark execution **PARTIAL** (the four-arm development pilot passed, but the predeclared independent evaluation blocks and other fault families were not run); standard Raft recovery **PARTIALLY VERIFIED**; witness-based recovery **PARTIALLY VERIFIED**; local-learning recovery **PARTIALLY VERIFIED**; full dual-loop recovery **PARTIALLY VERIFIED**. Collaborative ML operational advantage: **NOT SUPPORTED UNDER TESTED CONDITIONS**. Prompt 9.9 readiness: implementation can support a narrower follow-up that deliberately supplies observable positive-witness and high-confidence cases, but no superiority claim is ready. Prompt 10 statistical readiness: **NOT READY**.

The three predeclared evaluation seeds were deliberately left unopened. A full four-arm healthy/fault block consumed roughly 16 minutes of native process time and yielded no recovery-phase treatment action; another three blocks of the same fault would estimate timing variability but not the causal effect of advice. The next justified experiment should first validate an independently defined directional-loss scenario that actually triggers a positive witness and possible bounded advice, without modifying the classifier to force it. If the gates still abstain, witness-based uncertainty-aware recovery remains the simpler systems contribution and collaborative learning should be retained as an experimental treatment with explicitly negative or neutral results. This pilot does not justify changing Raft algorithms or tuning against evaluation data.

The retained [machine-readable analysis](../results/experiments/native_validation/matched-policy-9.8c/runs/development/seed-42/pilot_analysis_v3.json) includes all four arms, actual commands, seeds, outcome counters and category traffic. Earlier analysis files (`pilot_analysis.json` and `pilot_analysis_v2.json`) remain preserved as intermediate interpretations; `v3` corrects the warm-up boundary. Every original trial and controller log remains under the run directory. No trial was selectively removed.

## Evidence, regression and remaining limits

The active checkout passed `python -m pytest -q`: **258 passed in 36.13 s**, with no warning summary. An isolated extraction of the [final source snapshot](../results/experiments/native_validation/matched-policy-9.8c/source-snapshot-final.zip) passed **258 tests in 36.03 s**. Its [source manifest](../results/experiments/native_validation/matched-policy-9.8c/source-manifest-final.json) records 227 files and SHA-256 `5a727e0122671458d0d80ccd0b8b121cde8283d87f7020d6c68d66308390174f`. All 55 `src` Python modules remain under 250 lines (maximum 249), and no `src` function reaches 45 lines. A preliminary source snapshot omitted the optional `formal/` test import and failed during collection; it was corrected before the isolated green run, not counted as a passing snapshot.

The [final sanitized evidence archive](../results/experiments/native_validation/matched-policy-9.8c/pilot-evidence-sanitized-final.zip) contains 471 file entries plus its own manifest, including eight native run directories' selected process logs, raw event streams, Raft state, fault markers, checkpoint SQLite backups, controller records and trial analyses. Its SHA-256 is `840562070471030489024ad2bdf76d84d3899e4897e17a575cec76848d0071e6`; the [archive manifest](../results/experiments/native_validation/matched-policy-9.8c/pilot-evidence-manifest-final.json) records original and sanitized member checksums. ZIP integrity, member hashes and checkpoint DB integrity were checked. A scan found no personal home path, project email, private-key header or common GitHub token pattern. Flower's service cache database was excluded; the verified checkpoint DBs were retained. Original ignored `work/` runs remain on the authorized host. ZIP marker timestamps have lower precision than original NTFS timestamps; `fault-marker-times.json` retains nanosecond timestamps for inspection, and verifier conclusions were computed on the original run directories. The source snapshot itself is separate from the evidence ZIP.

The development pilot had **no unsuccessful recovery trials** among its eight runs. The preliminary source-archive collection failure and intermediate analysis revisions remain documented rather than presented as experimental failures. No independent evaluation seed, calibration seed, second fault family, physical host, or publication-scale statistical study was executed. Detection latency, unnecessary elections, full Flower TCP traffic, peak memory and held-out loss were not independently established. This phase makes no superiority claim and does not revise the manuscript. No changes were committed or pushed.

## Reproduction

Run from the repository root using a virtual environment with Python 3.12.10, NumPy 2.5.4, Flower 1.40.0 and pytest. The actual runs used the parent workspace's `.venv/Scripts/python.exe` on Windows 11. The output directory for an arm must not already exist; this prevents accidental overwrites. Use distinct free port bases for separately invoked arms. The exact executed child commands and source hashes are in each `trial.json` and native `provenance.json`.

```powershell
& .venv/Scripts/python.exe -m pytest -q
& .venv/Scripts/python.exe run_matched_policy_pilot.py --phase development --seed 42 --arm standard --port 21000
& .venv/Scripts/python.exe run_matched_policy_pilot.py --phase development --seed 42 --arm dual --port 21300
& .venv/Scripts/python.exe run_matched_policy_pilot.py --phase development --seed 42 --arm witness --port 21600
& .venv/Scripts/python.exe run_matched_policy_pilot.py --phase development --seed 42 --arm local --port 21900
& .venv/Scripts/python.exe summarize_matched_policy.py --phase development --seed 42
```

All stated native results are single-host process/socket results. No simulator output substitutes for a native trial. Publication-scale Prompt 10 and manuscript rewriting are outside this phase.
