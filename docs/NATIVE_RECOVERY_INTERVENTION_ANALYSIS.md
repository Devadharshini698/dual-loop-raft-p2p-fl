# Native recovery intervention analysis — Prompt 9.8D

## Executive finding and scope

The 9.8C Raft–Flower recovery observations remain intact: all four arms recovered two logical rounds, five unique contributions per round, equal committed prefixes and the same final model digest in one single-host development block. Their measured fault-to-committed-manifest intervals were standard **1.203 s**, witness **1.219 s**, local ML **1.328 s** and dual-loop **1.906 s**. **Neither learned arm applied timer advice during that measured recovery interval.** Those timings are bounded implementation observations, not causal evidence of an ML recovery benefit or general inferiority.

Prompt 9.8D then checked a more suitable intervention: a live leader with a one-way UDP outage to one follower, followed separately by a real leader process stop. Four single-host native UDP trials used the same development seed and a 300 ms full-drop rule. The witness arm installed one timeout extension, yet its affected follower still elected a new leader. Local and dual-loop learners were ready and saw positive witnesses, but **post-restart model freshness** blocked timer advice. All four runs ended with equal committed Raft prefixes and a successor after the process stop. **These four verified 9.8D trials did not run Flower.** Two separate attempted directional Flower trials failed during their healthy phase, before any injected fault; both are retained below.

The operational hypothesis is therefore **not supported under the tested conditions**. The evidence package demonstrates the decision path, treatment controls and a repeatable negative/abstaining outcome. It does not establish a prevented election, improved Flower continuity or collaborative-learning benefit.

## Provenance and evidence classification

- Source reference at the start of 9.8D: Git `bce5a26076c93eb5b1ab252dd92a69e1ba2597a2`, with preserved uncommitted 9.8C files. The 9.8D changes are also uncommitted. No commit or push was made.
- Development peer seed: **42**. Matched Flower application seed: **10042**. Evaluation seeds 101–103 from the frozen 9.8C protocol were not opened.
- The [9.8C report](MATCHED_NATIVE_POLICY_BENCHMARK.md), [9.8B remediation](NATIVE_ML_RECOVERY_REMEDIATION.md), [combined recovery report](COMBINED_NATIVE_RECOVERY_VALIDATION.md), [calibration report](CLASSIFIER_CALIBRATION.md), [root-cause analysis](CLASSIFIER_ROOT_CAUSE_ANALYSIS.md), [negative-transfer analysis](NEGATIVE_TRANSFER_ANALYSIS.md), [ablation study](ABLATION_STUDY.md), [evidence guard](EVIDENCE_GUARD_ANALYSIS.md) and [research direction assessment](RESEARCH_DIRECTION_ASSESSMENT.md) were reviewed as prior context. Earlier simulator classifier scores do not substitute for native held-out classifier evaluation.
- 9.8C exact model recovery, committed encoder installation and replay are **implementation evidence** for one compound fault family. The 9.8C four-arm timing comparison and this 9.8D one-seed UDP pilot are **exploratory measurements**. ML superiority, physical multi-machine recovery, full traffic savings from encoder compression and native classifier accuracy remain **unsupported claims**.
- The prior research-direction summary described encoder sharing as lowering pooled macro-F1 both with and without replay. The detailed negative-transfer study is mixed: without replay pooled macro-F1 rose **0.3806→0.4377**; with replay it fell **0.4796→0.4328**. The rare cohort had only three crashes. Neither result establishes a native recovery effect.

## Native operational chain and actual intervention

1. `physical_testbed/runtime.py` binds actual UDP send/receive and validated Raft messages to `PhysicalLearningLoop` for witness and ML treatments. `physical_testbed/telemetry.py` records locally observable heartbeat and protocol evidence; `physical_testbed/learning.py` creates a suspicion after a missing-contact grace period and snapshots its ten features. No scenario label enters the learner.
2. `_suspect` records a pre-witness prediction and sends correlated witness requests. An unconfirmed silence is deliberately marked `ambiguous_silence`. `DurableRaftNode._valid_reply` checks request identity, term, boot identity, sender membership and bounded age. `PhysicalLearningLoop.witness` additionally requires fresh positive contact with the same target incarnation before its second prediction.
3. The ML planner checks readiness, model freshness, role/leader identity, feature availability, link/crash probabilities and normalized entropy (`src/fl/planner_gate.py`). The native `_advice_timeout` installs an ML timer change **only** for a confirmed positive witness and `likely_link`. A proposed timeout is not counted as an intervention; `schedule_follower_timeout` must receive a positive remaining duration. The witness-only rule can install its bounded **375 ms** timeout without ML inference.
4. Election timeout still invokes the ordinary Raft candidate path, term increment and voting rules (`DurableRaftNode._on_election_timeout`). The native `likely_crash` planner's `start_election` suggestion is not used to initiate an immediate election. This native mechanism primarily tests **avoiding a premature election after confirmed live-leader evidence**, not accelerating a fully crashed leader's election.
5. Flower ServerApp ownership is separate from Raft leadership. The 9.8C compound runner explicitly resubmitted Flower after interruption using shared host-local SQLite payloads and checkpoints. An elected Raft successor alone does not launch Flower or create a missing payload.

The per-suspicion [9.8C decision ledger](../results/experiments/native_validation/intervention-9.8d/decision-ledger.json) covers all four original arms and records source-log hashes, probabilities, readiness, witnesses, fallbacks and timer application. In its measured recovery window, standard had 4 logged predictions/0 advice and witness 4/0; local had 5 ready predictions/0 advice; dual had 4 ready predictions/0 advice. Eight learned predictions fell back for **high entropy** and one for **ambiguous silence**. No positive witness confirmation appeared in those recovery episodes. This is a fault-suitability problem, not proof that the classifier was inaccurate when an eligible action was available. The original window uses marker-file modification times rather than a process-shared monotonic clock, so sub-second causal ordering is approximate.

## Scenario suitability

The full [scenario-to-hypothesis catalog](NATIVE_FAULT_SCENARIO_HYPOTHESES.md) separates A healthy execution; B leader process crash; C a live leader with a directed follower outage; D recoverable delay/loss; E partition; F healthy but slow processing; and G combined Raft–Flower recovery. The predeclared full-drop development grid was **100, 150, 225, 300, 450, 600 ms**; 9.8D executed **only 300 ms** across all four arms. No duration curve or optimal boundary is inferred.

The new `after_learning` case in `loopback_scenario.py` uses existing project-owned local UDP peer processes, writes a bounded controller fault ID, and requires observed `emulated_drop` events. It then stops the live leader and observes a successor in a separate window. It does not inject Flower TCP loss or run Flower. A `between_rounds` scenario was added to continue a normal Flower session after an isolated outage, but its two attempted runs did not reach fault injection because the healthy phase failed. The existing 9.8C G case remains the verified compound Flower recovery reference. Native standalone latency/jitter, fractional packet loss, bidirectional partition, controlled processing slowdown and independent-host durability were not executed; G's stopped peers must not be called a network partition.

| Scenario | 9.8D status | Directly observed evidence | What remains unverified |
| --- | --- | --- | --- |
| A, healthy Flower gate | **Failed twice** | One Flower object push error; one run returned only four consistent client views and no checkpoint | A successful new 9.8D healthy/held-out Flower reference |
| B, leader process stop | **Verified for UDP/Raft** | Every arm recorded the stopped process, successor and equal final committed prefixes | Flower round continuation in this new scenario |
| C, directed live-leader loss | **Verified for UDP/Raft at 300 ms** | 3–4 actual dropped UDP messages per arm; valid positive witness in witness, local and dual arms | A prevented election and matched Flower continuation |
| D, delay/loss grid | **Partial** | One full-drop duration only | Remaining predefined durations; fractional loss, delay and jitter |
| E and F | **Not executed** | No isolated partition or controlled slow-processing injector | Their research hypotheses |
| G, compound Raft–Flower | **Preserved from 9.8C** | Exact two-round recovered checkpoint in all four original arms | An ML-caused recovery advantage or independent-host durability |

## Treatment isolation and readiness

The preserved 9.8C standard arm trained two passive labels, so its old resource comparison was contaminated. The minimal correction stops scheduling and telemetry learning for standard, gates training to ML, and makes witness-only prediction a rule-only branch. The [treatment-isolation report](TREATMENT_ISOLATION_VERIFICATION.md) and four new focused tests verify those controls. Raft voting, quorum, log matching, incremental replication and encoder algorithms were not changed.

The unchanged readiness criterion is at least 15 trained labels with at least two link and two crash examples. Previous development observations found zero ready events after 8 or 30 learning cycles and 156 ready events after 60. Thus local and dual retained the predeclared 60-cycle warm-up; standard and witness had none. Immediately before the 9.8D directed outage, **all five local peers** were ready and **four of five dual peers** were ready. The affected observer was ready in both learned arms: local **20 link / 4 crash / 0 healthy-slow**, dual **16 / 6 / 0**. Across the new full UDP runs local logged **118 link, 24 crash, 0 healthy-slow, 11 unresolved** labels; dual logged **99, 24, 0, 16**. These are protocol-derived labels, not independently verified classifier ground truth.

The zero healthy/slow count recurred because the default native `slow_observations` path was off and the implemented suspicion/healthy-slow windows have little overlap without genuine slowdown evidence. No labels or readiness flags were inserted. The observer restarted during warm-up in both learned arms. `physical_testbed/learning_state.py` restores trained counts, weights and versions, but does **not** persist or reconstruct `last_update`; `PhysicalLearningLoop` initializes that value to `None`. Raw node1 traces show local boot 3 restored **24** updates at 12:08:10.212, then predicted at 12:08:15.179 before its first new label at 12:08:15.189. Dual boot 3 restored **22** updates at 12:09:34.693, predicted at 12:09:36.199 and first trained at 12:09:36.208. Thus each model was **ready but stale** for the observed post-witness decision. This is a confirmed lifecycle interaction and conservative abstention; changing the freshness rule or persistence semantics would be a separate research/engineering decision, not a 9.8D optimization.

## Bounded matched native UDP pilot: actual outcomes

`run_native_udp_intervention_pilot.py` ran four arms sequentially with five independent local Raft peer processes, actual UDP sockets, peer seed 42, the same 300 ms leader-to-first-follower fault rule and a subsequent leader process kill. The controller selected whichever peer was the valid current leader, so leader identities and packet-level timing differed by arm. `pilot-summary.json` is derived from raw trial JSON and process traces; all four trial records and the two failed Flower attempts remain available. A standard run has no comparable classifier-suspicion counter because its classifier telemetry is intentionally disabled; its election is still observable.

| Arm | Delivered drops | Affected-observer suspicion / positive witness | Installed outage advice | Outage election timeouts | Leader changed while original lived | Process-stop successor time |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Standard | 4 | Not instrumented / none queried | 0 | 1 | Yes | 0.432 s |
| Witness | 3 | 1 / 1 | **1** | 1 | Yes | 0.328 s |
| Local ML | 3 | 1 / 1 | 0 | 1 | Yes | 0.539 s |
| Full dual-loop | 4 | 1 / 1 | 0 | 1 | Yes | 0.432 s |

The witness arm installed a 375 ms bounded timeout with **219 ms remaining** on the affected follower. That follower started an election about **224 ms** later, shortly after the directed outage ended, and became leader. The installed advice therefore did **not** prevent the handover in this trial. The local observer's positive-witness second prediction had `p_link=0.7057`, entropy `0.7174`; dual had `p_link=0.6846`, entropy `0.7482`. Both met the unchanged 0.60 link threshold and 0.75 entropy gate, but fell back for `stale_model` after restart, so **neither installed advice**. Their earlier unconfirmed predictions had high entropy. During the subsequent actual leader-stop window, witness and learned arms installed no timeout extension; each arm observed a valid successor. These single observations cannot compare failover distributions or prove no harmful delay in general.

One witness timeout was installed; no explicit timer-cancellation event was recorded for it, and no learned timer was installed in the measured windows. Subsequent heartbeat and election events are retained in the traces. The current logs do not distinguish every timer cancellation or supersession, so a cancellation rate is **unmeasured**, not zero. Likewise, all four observed live-leader handovers at 300 ms are adverse outcomes under the controller's live-leader condition, but they are not four independent fault samples or a population unnecessary-election rate.

### Resource accounting

| Arm | Trained labels | Encoder installs | Sampled Raft UDP payload | Sampled peer CPU |
| --- | ---: | ---: | ---: | ---: |
| Standard | 0 | 0 | 0.049 MB | 3.6 s |
| Witness | 0 | 0 | 0.070 MB | 4.0 s |
| Local ML | 142 | 0 | 1.70 MB | 35.2 s |
| Full dual-loop | 123 | 100 | 14.71 MB | 43.2 s |

These last-status sums cover **different total durations** because local and dual include 60 learning cycles and standard/witness do not. They are deployment-path totals, not matched per-decision overhead or causal traffic differences. The dual trace recorded 13,058,412 bytes of `HEARTBEAT` payload and 644,918 bytes of `ENCODER_REPORT`, versus local's 700,025 heartbeat bytes; encoder carriage, run length, heartbeats, elections and retransmission all vary. Overall traffic cannot be attributed solely to encoder compression or sharing. Flower TCP bytes, peak RAM, storage write amplification and energy were not measured in these UDP trials.

## Failed native Flower attempts and integrity boundaries

Two separate standard-arm `between_rounds` directional Flower attempts were retained. Attempt 1 reached Flower ServerApp startup but failed while pushing initial model parameters with Flower 1.40.0 `ObjectPushError`; the subsequent controller check found no two-round checkpoint. Attempt 2 registered and trained five clients per Flower round, but the Raft gate selected only **four consistent client views** in round 1 (`insufficient_consistent_clients`), saved no checkpoint and then rejected round 2 as `round_out_of_order`. Both failures occurred **before** `directional-fault.json` or delivered drop events. Their respective upstream causes are unresolved from current per-client logs; neither may be counted as a directional policy result. The controller logs, Flower logs and process exits are preserved. There was no fabricated fallback to simulation.

For the four verified UDP trials, the verifier required an actual fault ID on dropped UDP messages, a nonzero stopped-process exit, a distinct successor and identical final committed prefixes at all five peers. `verify_native_learning.py` replayed local and dual learning and checked committed encoder versions and personalized heads. This does **not** independently prove every quorum vote in every intermediate term. The 9.8C Flower verifier, not the new UDP pilot, established at-most-once contribution application, exact checkpoint reconstruction and held-out synthetic application accuracy in the compound recovery runs. A healthy 9.8D Flower reference, active-round interruption, same-seed final model comparison and independent physical-host fault tolerance remain unverified.

## Reproducibility and verification

The machine-readable [pilot summary](../results/experiments/native_validation/intervention-9.8d/pilot-summary.json), local per-trial JSON, [9.8C decision ledger](../results/experiments/native_validation/intervention-9.8d/decision-ledger.json) and [9.8D decision ledger](../results/experiments/native_validation/intervention-9.8d/pilot-decision-ledger.json) retain unsuccessful and inconclusive outcomes. The [sanitized evidence ZIP](../results/experiments/native_validation/intervention-9.8d/pilot-evidence-sanitized.zip) contains **255** selected log/state/trial entries; SHA-256 `997a4e6d085ba83f7dae66ab3c5604023de7fe510576efad648ff41f98ef747a`. The [source snapshot](../results/experiments/native_validation/intervention-9.8d/source-snapshot-9.8d.zip) contains **231** exact source/config entries; SHA-256 `511af8835bffbaf2213fa4080d88e0a736d6a729a1066d1877396566d2c9819a`. Repeating the archive generator produced identical SHA-256 hashes; member hashes and ZIP CRC checks passed. Raw local runs remain under `work/loopback-*`, and raw `runs/` trial folders containing local paths are Git-ignored; the sanitized archive retains their evidence for publication. No credentials, personal home path or private-key header was found in archived text.

Runtime: Python **3.12.10**, NumPy **2.4.4**, Flower **1.40.0** on single-host Windows. The final active checkout ran `python -m pytest -q`: **265 passed in 36.10 s**, with no warning summary. An initial extracted source snapshot failed two tests because the archive omitted the 9.8C protocol JSON; the archive generator was corrected and the final extracted snapshot ran **265 passed in 38.00 s**. All **55** `src` Python modules remain below 250 lines (maximum 249), and no `src` function reaches 45 lines. Neither failed native Flower attempt was removed.

Exact development commands (distinct ports; all executed from the publication checkout):

```powershell
python run_native_intervention_pilot.py --arm standard --case directional --duration-ms 300 --seed 42 --port 22500
python run_native_intervention_pilot.py --arm standard --case directional --duration-ms 300 --seed 42 --port 23500 --attempt 2
python run_native_udp_intervention_pilot.py --arm standard --duration-ms 300 --seed 42 --port 24500
python run_native_udp_intervention_pilot.py --arm witness --duration-ms 300 --seed 42 --port 24600
python run_native_udp_intervention_pilot.py --arm local --duration-ms 300 --seed 42 --port 24700
python run_native_udp_intervention_pilot.py --arm dual --duration-ms 300 --seed 42 --port 24800
python summarize_native_intervention.py
python archive_native_intervention.py
python -m pytest -q
```

The two Flower attempts and four UDP runs already exist in the retained evidence directory. These commands use unique folders and intentionally refuse to overwrite them; a repetition must use a separately declared run identifier and preserve the originals. The [candidate 9.8E protocol](../results/experiments/native_validation/intervention-9.8d/candidate-protocol-9.8e.json) is **not approved or executed**. It freezes possible seeds, arms, duration grid and validity checks without a performance target.

## Research direction decision and required gate

The intended native intervention is bounded positive-witness timeout extension. A legitimate crash lacks a positive witness, so a crash-only or consecutive-crash scenario chiefly tests recovery **safety and integrity**, not whether ML prevents an unnecessary election. The native observations were sufficient to generate training labels, readiness and an operational link score, but not a useful installed ML decision in this 300 ms case. Collaborative sharing installed real committed encoders; it did not create an incremental recovery action. The absence of a post-restart freshness timestamp explains this specific abstention, while the zero healthy/slow class and prior simulator label noise continue to limit any classifier-quality claim. No new alarm, model, threshold, retry or Raft algorithm was introduced.

Before a causal independent-seed 9.8E study, the healthy Flower gate must succeed for isolated directional runs; the freshness-after-restart semantics must be explicitly specified; and the remaining predeclared fault durations plus independent seeds must be run without outcome selection. A future negative-result study may retain abstentions as an outcome rather than force an intervention. Do not infer benefit from the 9.8C or 9.8D one-seed timings.

**Required verdicts:**

| Question | Verdict | Basis |
| --- | --- | --- |
| Recovery mechanism intervention | **PARTIAL** | Witness-only installed one bounded timer; learned treatments installed none in the new measured window. |
| Native fault-scenario suitability | **PARTIAL** | Directed UDP drops, fresh witness evidence and real process stop were delivered; isolated Flower case failed before fault, and only one grid point ran. |
| Treatment isolation | **VERIFIED for the new UDP pilot** | Standard trained zero labels; witness used no ML; local installed no shared encoder; dual installed committed encoders. Older combined-cost data remain contaminated. |
| Learned recovery benefit | **NOT SUPPORTED UNDER TESTED CONDITIONS** | No learned timer was installed and all four live-leader cases elected a replacement. |
| Collaborative incremental benefit | **INCONCLUSIVE** | Distinct learned encoder installation occurred, but no distinct operational recovery effect was observed. |
| Readiness for Prompt 9.8E causal study | **NO GO** | Failed Flower healthy gate, no useful ML action in the measured case, one seed and one duration; the candidate protocol remains unexecuted. |
