# Matched evaluation guide

Run from the repository root in the showcase environment. The dashboard reads the most recently published results from results/matched/summary.json.

```powershell
python run_matched_study.py
python run_matched_study.py --images work/cifar10.bin.tar.gz
npm run build --prefix frontend
python run_observatory.py
```

The optional image command takes the [CIFAR-10 binary archive](https://www.cs.toronto.edu/~kriz/cifar-10-binary.tar.gz). The supplied pilot used the first 4,000 complete records of data_batch_1.bin from a partial download. No official test-set scores are claimed. A full archive works with the same reader. The first 3,200 images train four non-IID clients and the remaining 800 form a fixed validation split. Mean pooling gives 8×8 RGB inputs to a linear softmax model.

## Classifier and elections

The paired study uses the current gate and four traces per seed, crossing link/crash with ready/training. Earlier seeds 100–129 and fresh seeds 300–329 are separate cohorts. Each uses the same scheduled faults and application data for both versions. Rows in previous.json and heldout.json include predictions, decisions, probes and completion. An election start counts a unique vote-request sender and term. A handover counts a new leader term observed during the link trial. The observation period is 1,560 virtual ms. The classifier comparison changes evidence, training snapshots and timing together. A component ablation would be needed to isolate each effect.

The experimental recheck uses the same ten-input network size. Two unused replay RTT coordinates encode reply fraction and freshest witness age. The missed-run slot encodes direct contact age. Ages saturate at 160 ms. These replay-specific models have distinct feature meanings and must be trained separately. The model uses seeds 0–23 with early and later snapshots, while the original trains on early snapshots. Both use simulator labels. A fallback can trigger one new probe after 25 ms and one reassessment within another 45 ms. A new term, new leader or direct contact cancels the check. Classification keeps the 0.60 threshold, and a second action requires two replies. The harness still supplies suspicion timing. The original comparator uses fault onset for witness freshness.

The confusion matrix scores the highest class. Action counts separately require a matching planner decision. Seed-level paired bootstrap intervals in the effects fields use 2,000 resamples. Outcomes for the same seed are dependent. The stable comparison uses resolved heartbeat gaps only and compares protocol and injected training labels over the same resolved set.

## Fault detection and transfer

Each of 12 schedules uses 30 seeds and 40 warm-up samples followed by 120 observations at 100 ms spacing. Faults include latency, jitter, burst and directional loss, transient partition, sustained crash, reboot, correlated crashes, rotating witness outages, changed links, long observer isolation and long leader isolation. Churn here means witness departures and returns. Topology changes affect network paths. The voter set is fixed. Heartbeats and witness reports use separate simulated messages. Ground truth comes from the injected node state at suspicion. Every missed sequence opens one episode. An immediately available witness can resolve it within the same sample. Resolution times have 100 ms granularity. Pooled noise depends on the schedule mix.

Detector metrics follow the [Chen et al. definitions](https://www.microsoft.com/en-us/research/wp-content/uploads/2002/05/ieeetc02_fdqos.pdf) on a finite grid. Detection is the start of sustained suspicion through the observed crash interval. A missed crash has no sustained detection. Mistake rates count false suspicion episodes per healthy hour. Duration averages completed mistakes, and recurrence measures successive starts within a trial. Recovery uses the first 20-sample window with at least 85% binary correctness sustained through the horizon. An empty estimate indicates censoring or no eligible events. The adaptive model uses delayed protocol labels. The timing baselines and both learned models share observation times and the binary target. The separate transfer experiment exercises encoder aggregation.

The transfer study uses five model instances, identical initial parameters and 100 synthetic training examples per peer, with 5% crash probability. Fast only trains locally. Slow only performs local SGD and shares every 20 examples without drift acceleration. Combined adds drift detection and weighting. Fresh clients get a new head. Restart recreates a model with saved head and encoder. Scores are measured before and after 15 identical calibration examples. This is model-state restoration in simulation.

## FL and overhead

Four independent recovery delays drive four consecutive deadlines in an eight-slot Flower workload. A missed slot expires permanently and contributes no training step. Model versions advance only on completed steps. Availability measures the fraction of scheduled time outside modeled aggregation stalls. Each successful slot is scored at its end. Stall is completion delay beyond the modeled training-ready time, capped at one slot. The continuous workload reuses measured delays and does not carry a Raft term across interruptions. The 80% target may remain unreached. Final accuracy parity requires a separate statistical non-inferiority margin.

Resource trials compare paired process CPU time and peak traced allocations over ten rounds. Each client performs one synthetic classifier update per round with one encoder exchange per ten rounds. JSON payloads include client updates and model broadcasts. Transport framing, consensus traffic, device RSS and production throughput require separate measurements. Counts 5–50 refer to FL clients.

## Optional network pilot

On an isolated Linux Mininet host with OVS, tc, the project dependencies and network namespace privileges, run `python run_mininet_study.py --peers 5 --runs 20`. This adapter starts UDP Raft peers and injects delay, jitter and loss on the first virtual host. It records qdisc state and peer logs under results/mininet. Linux execution and hardware validation remain pending. PySyncObj, dynamic Raft membership, reliability-based candidate ranking and adaptive label horizons are separate research variants.

## Confirmation sensitivity study

In Fault detection, switch Training labels between the default 2-second rule and the experimental 3-second confirmation rule. Both use the same 30 seeds and 12 schedules. Only the latter excludes silence-only crash labels. A higher boot ID confirms a restart. The policy changes both the horizon and the evidence requirement, so the comparison cannot isolate either effect. The 3-second window was chosen after observing the 2.4-second partitions.

Of 2,037 gaps, the original resolved 1,917 with 120 errors. Confirmation resolved 2,007 with zero observed binary errors, excluding all 30 permanent crashes. Online detection missed 11 permanent crashes instead of 10. Keep the original default until testing independent durations and improving permanent crash detection. The training horizon does not set Raft election timing.
 
## Rare and persistent crash comparison

Run `python run_rare_study.py` after generating the matched summary. The Rare crashes tab presents three separate experiments on seeds 300–329. These are exploratory comparisons using previously inspected seeds. Production policy is unchanged.

* Five peers train on 100 synthetic examples each. The enhanced classifier keeps local per-class means using the same examples and encoder exchanges. Two observations of each binary class are required. A crash must be within Euclidean distance 0.35 and closer than half the distance to the nearest other observed class. The resulting advisory score is uncalibrated. Top-choice hits were 162 vs 692 of 731. At 0.60 the counts were 48 vs 692. Both had zero threshold false calls among 14,269 non-crash samples. Well-separated synthetic classes make this easier than realistic telemetry.
* On the twelve protocol schedules both arms share the same confirmation-only labels and online scores. After three seconds with at least two negative witnesses every sample and no fresh leader evidence, a separate alarm reports sustained unavailability. Permanent detections rose from 19 to 30 of 30. The eleven additional detections took 3,090 ms each. A separate five-second leader partition raised false episodes from 31 to 42 and completed false duration from 101.1 to 123.1 seconds across seeds. This alarm never feeds training or election decisions.
* In Raft, both arms train on identical simulated fault labels from 57 link and three crash traces, two vectors per trace, 30 epochs. Each runs 60 crash and 60 link trials with the existing witness recheck. The prototype raised likely-crash actions from 24 to 26. Link trials produced 10 election starts and eight handovers per arm. These results do not guarantee unchanged elections outside these traces. This study uses a different training prevalence from the balanced recheck study.

Per-seed files are rare_transfer.json, rare_detection.json, rare_stress.json and rare_votes.json in results/matched.

## Long partitions and overlapping faults

Run `python run_partition_study.py` after the matched study. Open Long partitions in the matched simulation panel. Raw rows are in results/matched/partition_trials.json. Both arms consume the same primary observations, online scores and confirmation labels. The previous arm uses the sustained alarm. The new arm also clears alarms on a direct heartbeat and suppresses them for up to 300 ms following a current alternate reply. Neither arm triggers elections. No votes or rare-class predictor changes were evaluated here.

An independent SimNetwork shares the virtual clock and leader crash schedule. A missing direct heartbeat at +55 ms triggers one request, with a response due by +90 ms, matched by tick. The alternate link has 8 ms mean one-way delay and 1 ms jitter. Its independence is an assumption. The lossy scenario uses 3–18% loss per direction. The full isolation case blocks both networks. The second path adds 31,553 simulated message attempts including drops across the fresh trials.

The initial pilot (seeds 71000–71029, partition_pilot.json) produced 308 false episodes on a lossy path without a hold period. After fixing the rule, we evaluated seeds 72000–72029 across nine scenarios. Primary partitions range from 3.6 to 10.5 s. Two witnesses can fail for 1.2–3.9 s. Overlapping crashes begin 0.5–2.9 s after partition onset. Temporary outages last 0.5–2.2 s. The original 5 s rerun on seeds 300–329 is separate.

| Scenario (30 runs each) | False episodes before → after | Outages detected before → after | Mean delay among hits, ms |
|---|---|---|---|
| Variable partition | 38 → 0 | — | — |
| Lossy alternate path | 38 → 4 | — | — |
| All paths blocked | 38 → 38 | — | — |
| Partition and witness outage | 38 → 0 | — | — |
| Crash during partition | 25 → 0 | 30 → 30 | 500 → 693 |
| Restart during partition | 54 → 0 | 26 → 26 | 275 → 498 |
| Permanent crash | 0 → 0 | 30 → 30 | 1360 → 1360 |
| Crash and witness outage | 0 → 0 | 30 → 30 | 2130 → 2130 |
| Short restart | 0 → 0 | 24 → 24 | 528 → 528 |

False exposure counts all healthy alarm ticks, including censored episodes. Across 270 pairs it fell from 979.7 to 201.0 seconds. The paired mean reduction was 2.884 seconds per trial (95% bootstrap interval 2.609–3.158, resampling seeds across the scenario mix). Detection requires an alarm sustained through the end of the outage. The old alarm was already active before 44 crash onsets, which can make its delay appear shorter. No paired detection was lost. The 10 missed temporary outages remain unresolved. Only the short restart scenario produced training labels (30, zero errors), so these tests cannot estimate label accuracy under complete isolation.

## Adaptive probing and restart confirmation

Run python run_adaptive_probe_study.py and repeat with --fresh. A gap starts with 100 ms probing. After three seconds without any alternate reply in that gap, the interval increases to 500 ms. Direct heartbeat recovery resets the gap. Boot IDs obtained from direct heartbeats or alternate responses record an observed restart after recovery. They are retrospective evidence and provide no live alarm or election authority.

| Cohort | Fixed probe attempts | Adaptive attempts | False episodes (both) | False duration (both) | Live missed outages (both) | Confirmed restarts |
|---|---:|---:|---:|---:|---:|---:|
| 72000–72029 | 31,553 | 26,120 | 42 | 201.0 s | 10 | 60/60 |
| 73000–73029 | 30,776 | 25,425 | 40 | 195.9 s | 8 | 60/60 |

Both cohorts use nine scenarios and 270 paired trials. Boot tracking confirms the missed temporary outages after recovery. The previous fixed probe arm also delivers enough boot evidence when instrumented. Full isolation remains ambiguous until communication resumes. The new probe is experimental and primary protocol label and election decisions remain independent of it.

## Multi-witness fusion

Run python run_fusion_study.py. The experimental monitor adds an alarm after 400 ms without direct or alternate contact when at least two witnesses reply and none reports the leader alive. It reuses existing observations and sends no additional probes.

| Cohort | Misses before / after | Permanent hits before / after | False episodes before / after | False seconds before / after | Message attempts (both) |
|---|---:|---:|---:|---:|---:|
| 72000–72029 | 10 / 0 | 90 / 90 | 42 / 34 | 201.0 / 219.7 | 26,120 |
| 73000–73029 | 8 / 0 | 90 / 90 | 40 / 35 | 195.9 / 210.1 | 25,425 |

The experimental rule detects all temporary outages in these cohorts, but increases total false alarm exposure. Consequently it remains optional and should not replace the established monitor under a strict no-increase criterion. Complete isolation and a crash can generate identical negative witness reports. Raw paired rows are fusion_72000.json and fusion_73000.json.

## Bounded early alarm with witness confirmation

Run python run_adaptive_fusion_study.py. Positive direct, alternate or witness evidence clears the alarm. Early alarms based on two negative witness replies apply between 400 and 2,400 ms since the last positive observation. Beyond this window the existing monitor supplies alarms. The window was chosen in relation to the previously tested short-outage durations.

| Cohort | Prior fusion false seconds | Bounded fusion false seconds | False episodes before / after | Misses | Permanent hits | Messages |
|---|---:|---:|---:|---:|---:|---:|
| 72000–72029 | 219.7 | 214.3 | 34 / 43 | 0 | 90/90 | 26,120 |
| 73000–73029 | 210.1 | 206.5 | 35 / 41 | 0 | 90/90 | 25,425 |

The bounded alarm reduces exposure relative to the initial fusion rule but exceeds the pre-fusion exposure targets (201.0 and 195.9 seconds). Splitting false alarms also increases episode counts. The policy remains experimental. Both cohorts were previously inspected, so the result is an exploratory paired comparison. Raw rows are adaptive_fusion_72000.json and adaptive_fusion_73000.json.

## Restart-aware compound alarm

The adaptive rule tracks observed boot IDs and repeated alternate-link interruptions. During the four seconds following a restart, two previous alternate interruptions extend the silence threshold to 800 ms. Complete witness silence without previous alternate contact allows an advisory alarm after 100 ms. No additional messages are sent.

| Cohort | False episodes before / after | False seconds before / after | Mean detection ms before / after | Crash hits |
|---|---:|---:|---:|---:|
| 145200–145229 | 66 / 61 | 15.3 / 13.5 | 260 / 210 | 20/20 |
| 179100–179129 | 82 / 69 | 19.2 / 16.4 | 265 / 215 | 20/20 |

All three formats matched. The fresh cohort used seeds 179100–179129 and the same compound fault families. Mean Flower accuracy was 99.978% in all formats. Original, lossless and integer-16 payload plus UDP/IP header bytes averaged 149850, 145161.67, and 64223.33 respectively. Earlier interval variants missed one crash and were discarded. These results measure relative improvement on paired inputs. Fresh false episodes exceeded the earlier cohort's absolute count of 66. The alarm is advisory and these measurements are loopback experiments. Reproduce using python run_adaptive_contact_study.py. Raw rows are results/matched/adaptive_contact_holdout.json.

## Refined restart grace

After a confirmed boot-ID increase and alternate-path contact, the refined monitor permits a 900 ms silence for six seconds following restart. The previously validated adaptive monitor remains selectable for paired comparisons. No additional messages are transmitted. This is a bounded heuristic evaluated on restart and intermittent-path compound faults.

| Cohort | False episodes before / after | False seconds before / after | Mean detection ms before / after | Crash hits |
|---|---:|---:|---:|---:|
| 179100–179129 | 69 / 61 | 16.4 / 14.4 | 215 / 215 | 20/20 |
| 191100–191129 | 64 / 54 | 15 / 13 | 190 / 190 | 20/20 |

Fresh seeds use the same compound fault families with independently generated timings. All three encoder formats matched. Mean Flower accuracy was 99.9667% on the fresh cohort, with mean loopback bytes 149850, 145255 and 64230 for original, lossless and int16 respectively. Per-seed accuracy curves and message byte counts were identical before and after the alarm change. Run python run_refined_contact_study.py. Data are in results/matched/refined_contact_holdout.json. The restart grace could delay a subsequent crash shortly after recovery, which was outside the evaluated fault schedules.

## Independent checkpoints and architecture freeze

Two independent seed cohorts cover consecutive crashes, common-path isolation, bursty asymmetry, rolling witness outages, long jitter and mixed recurrence. Each contains 180 runs. The first uses the same raw classifier scores and observations for nine alarm checkpoints.

| Alarm checkpoint | Detections / 180 | False episodes | False seconds | Mean delay among hits (ms) |
|---|---:|---:|---:|---:|
| Raw | 150 | 214 | 481.1 | 254 |
| Sustained | 156 | 232 | 565.1 | 459.2 |
| Alternate | 146 | 50 | 186.8 | 657.1 |
| Fusion | 166 | 46 | 203.5 | 456.9 |
| Bounded | 160 | 52 | 199.9 | 578.8 |
| Calibrated reporting | 160 | 52 | 199.9 | 578.8 |
| Compound | 152 | 46 | 199.3 | 381.4 |
| Adaptive | 152 | 46 | 199.3 | 381.4 |
| Refined | 114 | 44 | 198.9 | 347.0 |

The refined restart grace causes 38 additional misses (19 in each of back-to-back and mixed recurrence). Restore adaptive as the normal default and retain refined only as a research comparison. The adaptive rule also misses 28 outages, and basic fusion catches 166 with higher delay, so no single policy dominates. The 95% seed-block bootstrap interval for refined additional misses per seed is [0.933,1.600] (mean 1.267). Compared with raw classification, adaptive removes 5.60 false episodes per seed (95% CI 4.267–7.034). The adaptive and compound schedules tie exactly on the first independent cohort; their previous narrow-cohort differences justify retaining both research checkpoints. The grace selection refactor preserves every checkpoint metric exactly. Probe ablation compares fixed and adaptive probes using the same monitor: 22,680 vs 20,040 alternate attempts, identical 152 detections and 46 false episodes. The seed-block difference is -88 messages per seed in all 30 seeds, a feature of these durations.

On the second independent cohort seeds 290100–290129 all three encoder formats detect 166/180, 51 false episodes, 201.9 s healthy exposure, mean detection time 373.735 ms and application accuracy 99.978%. Mean bytes 149850,145190,64217. Actual localhost UDP application and encoder messages are measured; control faults are simulated, and the application workload is uninterrupted. Neither experiment measures Raft vote traffic or actual handover. The alarm policy comparison freezes the classifier, so it isolates alarm stages rather than retesting every learning-related RQ. Previous matched transfer, rare-crash and label studies remain distinct experiments.

Reproduce using run_independent_checkpoints.py, run_independent_probe_ablation.py and run_independent_encoder.py. Raw JSON files use matching independent_* names. The earlier manuscript is preserved; Manuscript_Independent_Validation.tex appends the independent results in IEEE format.

## End-to-end Raft and interrupted Flower validation

The end-to-end harness uses seeds 380100–380119, three fault families and five actual simulated Raft voters. Cases are consecutive leader crashes (two successive failures of whichever node is leader), primary partition followed by a crash, and repeated directional-loss bursts. Ground truth is used only to inject faults and score outcomes. A single observer acquires actual heartbeat, witness and separate-path responses. Only timeout advice may enter Raft; terms, voting and commit rules remain unchanged. Each policy uses the same seeded schedule, with fault targets selected from the current leader at injection time. Hence policies can alter subsequent leader identities and message histories. Historical alarm stages are adapted to this observer and use common probe instrumentation; fixed timeout also includes instrumentation and supplies no ML alarm. The alarms are scored by at least one active observation during a crash before target tracking moves to another leader. Failover means another leader was observed before the crashed node restarted, and is distinct from the alarm coverage metric.

Three Flower SDK rounds with four clients are issued via network messages. Each round starts from the observer's committed state. Client updates are retried after leader loss, and exact final digests are compared to uninterrupted training. The 25-ms inspection verifies committed-prefix agreement and caps applied receipts at twelve. Traffic counts attempted JSON messages plus 28-byte IPv4/UDP headers, excluding startup traffic and reporting alternate probe attempts separately. This is simulated transport, with actual Flower SDK aggregation in process.

| Alarm checkpoint | Advisory hits / 60 | Raft failovers / 60 | Election starts | False episodes | FL rounds / 180 | Exact final runs / 60 |
|---|---:|---:|---:|---:|---:|---:|
| Fixed | 0 | 59 | 267 | 0 | 178 | 59 |
| Raw | 25 | 60 | 236 | 110 | 178 | 59 |
| Sustained | 25 | 60 | 236 | 110 | 178 | 59 |
| Alternate | 23 | 60 | 233 | 78 | 180 | 60 |
| Fusion | 24 | 60 | 233 | 79 | 180 | 60 |
| Bounded | 24 | 60 | 233 | 79 | 180 | 60 |
| Calibrated report | 24 | 60 | 233 | 79 | 180 | 60 |
| Compound | 20 | 59 | 270 | 39 | 178 | 59 |
| Adaptive | 20 | 59 | 270 | 39 | 178 | 59 |
| Refined | 20 | 59 | 270 | 32 | 178 | 59 |

Adaptive produced 39/40 failovers in consecutive leader failures and 20/20 in partition followed by crash. Every crash-bearing run completed all three rounds. One directional burst run (380115) completed only one round; its easy synthetic test accuracy happened to equal the uninterrupted reference, showing why accuracy alone is insufficient. Alternate/fusion recovered all 180 rounds and produced fewer election starts at a higher false alarm count. These results do not justify selecting a new default on this cohort alone.

Encoder validation holds the adaptive policy fixed. All 60 paired outcomes match on advisory detections, failure recovery, election counts, false episode counts, round completion times, final digest success, and accuracy. Mean accuracy is 99.967% for all three. Original, lossless and 16-bit total attempted main-network bytes average 2468671.57, 2468128.37 and 2458746.43. Encoder bytes average 15238.05, 14694.85 and 5312.92. Thus 16-bit saves 65.13% on encoded traffic and 0.402% on total main-network traffic. All formats generated 1168 alternate probe attempts across the cohort. The seed-block interval for the change in total bytes with 16-bit encoding is [-30915.4,-28520.4] per seed across three scenarios (mean -29775.4). Full-log replication dominates total bytes. Native Flower gRPC traffic and physical transport remain untested.

Reproduce with python run_raft_fl_independent.py and python summarize_raft_fl_independent.py. Raw data: results/matched/raft_fl_independent.json. The nine prior alarm checkpoints and instrumented fixed-timeout policy are compared here; other historical detector and learning ablations remain separate trials in this report.

## Incremental Raft replication

The deterministic simulator now defaults to per-peer AppendEntries batches of at most 16 log entries. Each request carries the preceding index and term, a request ID, and the leader commit index. Per-peer next/match indices advance only after a matching successful acknowledgement. A rejected prefix backs off the next index, and delayed replies cannot acknowledge a different batch. Empty heartbeats carry no repeated entries after catch-up. Conflicting committed entries are rejected and earlier acknowledgements cannot commit a replaced suffix. The legacy full-log mode remains accessible only as an explicit experimental control; it is not suitable for deployment. The separate existing physical transport protocol retains its own batching and snapshot support. Homogeneous simulator clusters use the new protocol.

The full factorial study covers 20 fresh seeds 480100–480119, three new compound scenarios (successor crash under jitter, partition then two crashes, alternating directional loss), ten alarm checkpoints, three encoder formats and both legacy/incremental replication modes (3600 trials). The harness injects failures of the currently elected leader, sends Flower SDK client updates through the simulated network, checks committed-prefix agreement and observed term leadership at 25-ms inspection points, and verifies final model digests. The adaptive cohort has 51 leader crashes with a partially accepted FL round. Both consecutive-crash families target different successive leaders on all 20 seeds.

Legacy full-log replication produced a committed-prefix violation at 1800 ms for seed 480114, alternating directional loss, across all ten policies and three formats. These are 30 configurations of one trace. The observed conflicting committed entry at index 5 had term 2 on follower 4 and term 3 on leader 0. The legacy full-log merge can accept shorter delayed snapshots and lacks correlated ACKs; the incremental path rejects incompatible prefixes and validates the exact request. All 1800 incremental trials passed sampled safety checks and completed three rounds with exact final model digests. Failed legacy trials terminate immediately and remain in the raw dataset. The paired traffic and accuracy table excludes only pairs with a safety failure and reports denominators explicitly.

| Policy, original encoder | Advisory hits full / incremental | Failovers full / incremental | Election attempts full / incremental | False episodes full / incremental | Main-network savings |
|---|---:|---:|---:|---:|---:|
| Fixed | 0 / 0 | 75 / 75 | 230 / 229 | 0 / 0 | 82.27% |
| Raw | 40 / 40 | 76 / 76 | 243 / 239 | 66 / 66 | 82.27% |
| Sustained | 40 / 40 | 76 / 76 | 243 / 239 | 66 / 66 | 82.27% |
| Alternate | 38 / 38 | 74 / 74 | 252 / 250 | 50 / 50 | 82.32% |
| Fusion | 38 / 38 | 74 / 74 | 252 / 250 | 51 / 51 | 82.32% |
| Bounded | 38 / 38 | 74 / 74 | 252 / 250 | 51 / 51 | 82.32% |
| Calibrated report | 38 / 38 | 74 / 74 | 252 / 250 | 51 / 51 | 82.32% |
| Compound | 38 / 38 | 74 / 74 | 237 / 236 | 26 / 26 | 82.26% |
| Adaptive | 39 / 39 | 75 / 75 | 226 / 225 | 27 / 27 | 82.29% |
| Refined | 39 / 39 | 75 / 75 | 226 / 225 | 27 / 27 | 82.29% |

Each paired row includes 59 safe pairs, 80 injected crash events and 177 exact FL rounds in either mode. In all 1770 valid factorial pairs, advisory detections, failovers, rounds completed, final digest success and test accuracy are identical. Across each complete 60-run incremental group, the failed legacy scenario is also recovered: 180/180 committed rounds and 60/60 exact final digests. Five of 80 adaptive crashes did not produce an observed new leader before their recovery, and 41 were not directly observed as advisory hits.

For adaptive monitoring, the matched original-encoder traffic decreases from 2797759 to 495467 attempted main-network bytes per run (82.29%, 83.72% for Raft category bytes). The seed-block 95% bootstrap interval for the paired difference in mean bytes per seed is [-2355316,-2253597]. Across all 60 incremental runs, original, lossless and 16-bit mean total bytes are 494091, 493539 and 483861, mean encoder bytes 15705,15153,5475, and mean Flower accuracy 99.850% each. All three modes have 39/80 advisory hits, 75/80 failovers, 180/180 rounds, 60/60 exact digests and mean failover time 260.33 ms. The 16-bit encoder adds 2.07% relative savings after incremental replication; combined savings against legacy original encoding are 82.66% on matched safe pairs. All three modes generate 1050 alternate attempts, accounted separately. Data are simulated serialized-message bytes plus UDP/IP header estimates, not physical traffic or native Flower gRPC measurements.

Reproduce with python run_incremental_validation.py (resumable per-seed files) and python summarize_incremental_validation.py. Full factorial results and paired summaries are results/matched/incremental_full_factorial.json and incremental_summary.csv. Earlier independent and end-to-end results remain unchanged.

## Staggered election retries and inherited FL receipts

The experimental policy combines rotated retry slots after a vote in a leaderless term, coalescing redundant incremental heartbeats, and a current-term no-op when a newly elected leader has an inherited uncommitted suffix. Both comparison arms suppress scheduled sends from crashed leaders. Voting and quorum commit rules are unchanged.

| Adaptive cohort | Failovers before / after | Loss-only election starts | Loss-only leadership changes | Exact FL runs | Mean combined bytes |
|---|---:|---:|---:|---:|---:|
| Original 480100–480119 | 75 / 80 | 42 / 38 | 20 / 20 | 60 / 60 | 441977 / 411888 |
| First fresh 580100–580119 | 76 / 79 | 52 / 50 | 20 / 20 | 60 / 60 | 451468 / 427584 |
| Final held-out 680100–680119 | 75 / 80 | 46 / 47 | 20 / 21 | 58 / 60 | 444931 / 413446 |

The first fresh cohort was inspected before adding the no-op. Without it, two adaptive Flower jobs each stopped after one round. The final cohort crosses ten policies, three encoders and two treatments, with 60 runs per configuration. It uses unseen seeds, varied per-link latency, jitter and loss, and delayed witness traffic alongside partitions and consecutive crashes. Loss-only elections are a proxy for potentially unnecessary elections; the experiment does not establish whether any individual election was avoidable. On final adaptive runs all codecs preserved 99.9167% mean Flower accuracy, 43/80 advisory hits and 180/180 enhanced training rounds. Enhanced traffic including alternate probes was 413446, 412885 and 403100 bytes for original, lossless and 16-bit. The policy remains opt-in because the loss-only proxy increased on the final cohort. These are serialized simulator bytes including estimated IPv4/UDP headers.

Reproduce using run_retry_barrier_validation.py. Full rows are retry_barrier_factorial.json and aggregate policy/codec comparisons are retry_barrier_summary.csv in results/matched.
