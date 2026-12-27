---
title: "Uncertainty-Aware and Consensus-Preserving Recovery in Raft-Coordinated Federated Learning: An Evaluation of Dual-Loop Failure Discrimination"
author: "Devadharshini S"
date: "Research manuscript draft — evidence frozen after Prompt 10"
abstract: |
  A missing Raft heartbeat may indicate a crashed peer, delayed communication, or a partition; premature election can interrupt federated learning (FL). We evaluate an advisory recovery architecture combining protocol witnesses, local online failure classification, collaborative encoder sharing, and Raft-committed, duplicate-safe Flower checkpoint recovery. A predeclared virtual-clock study completed 600 of 600 trials across 30 seed blocks, five conditions, and four treatments. Witness corroboration avoided four live-leader handovers under delay and asymmetric loss (paired mean difference -0.133 per seed; seed-block bootstrap 95% interval [-0.267, -0.033]); it did not improve full leader isolation. All four treatments had approximately 196.7 virtual milliseconds median crash-to-successor time. Local and dual-loop models issued no operational ML advice in the final recovery matrix. On a separate 439-gap held-out cohort, local macro-F1 was 0.439 and dual-loop macro-F1 was 0.370. A distinct single-host, real-process native study verified 35 of 40 attempts, with five failures before fault delivery; explicit Flower resubmission and shared local storage were required. Bounded abstract checking explored 103,000 states through depth seven without a detected invariant violation, but TLC was not run. The evidence supports recovery integrity and a modest, scenario-specific witness benefit, not collaborative-ML recovery superiority or physical-machine fault tolerance.
keywords: [Raft, federated learning, failure detection, witness corroboration, selective prediction, recovery integrity]
---

> **Submission status.** This is an evidence-aligned manuscript draft. The listed scholarly metadata was checked against DOI records or official proceedings and preprint pages; a venue-specific literature review and scientific review remain necessary. Figures marked *conceptual* describe design, while figures marked *measured* derive from frozen artifacts. No physical multi-machine trial is claimed.

# Introduction

Federated learning lets peers train an application model without pooling their raw training examples. A Raft group can coordinate training rounds and durable decisions, but the leader may become unreachable while participants are preparing updates. A follower observing silence cannot generally tell whether the leader crashed, a link degraded, or a partition hides a still-running leader. This ambiguity matters because an election can interrupt aggregation even when the leader remains viable. Conversely, waiting too long after a genuine crash delays work.

This project studies a narrow recovery question: can protocol-visible corroboration and a lightweight learned classifier improve recovery decisions without changing consensus safety? The implementation retains ordinary Raft voting, majority commitment, term monotonicity, and log matching. A model may only recommend a bounded timeout or a provisional-leader gate. In uncertain or stale-model states it abstains, leaving the standard timeout path. The FL application records contribution identities and payload digests, and reconciles a committed manifest with an atomic local checkpoint so retries do not apply a model update twice.

We make three empirical contributions. First, we compare standard, witness-only, local-ML, and shared-encoder dual-loop treatments under matched simulator schedules. Second, we report negative as well as positive outcomes: witnesses help in two specified non-crash network conditions, whereas the operational ML gate does not intervene in this final matrix and the shared encoder scores worse than the local classifier on one held-out cohort. Third, we keep virtual-clock, actual single-host process, and bounded formal evidence distinct. This separation prevents an integrity check from being misread as a performance advantage or a physical deployment claim.

![Figure 1. Conceptual system architecture: local telemetry and witness evidence feed advisory decisions; Flower checkpoint recovery follows a separate path.](figures/01-architecture.pdf){ width=95% }

# Background and related work

Raft's majority election and replicated log define the consensus safety boundary [1]. Chandra and Toueg formalized the limits and uses of unreliable failure detectors [2]. The phi-accrual detector expresses suspicion continuously [3]; SWIM uses indirect probing for membership failure detection [4], and Lifeguard incorporates local health awareness [5]. These sources motivate treating missing heartbeats as uncertain observations rather than proof of a crash.

Federated averaging (FedAvg) aggregates client updates without centralizing raw data [6]. Shared representations with local heads are an established personalized-FL design [7]. Adaptive windowing addresses changing data distributions [8], while SelectiveNet studies the reject option for uncertain predictions [9]. Flower is an established FL framework [10]. Our split classifier, drift signal and abstention gate draw on these directions; the system does not invent them.

**Closest prior work matters.** Dautov and Husom explicitly combined Raft and Flower for stateful FL recovery [11]. Thus Raft-coordinated Flower training and leader replacement alone are **not** novelty claims here. Their reported focus is replicated global FL state, re-election and replication traffic; our narrower evaluated question concerns protocol witnesses versus advisory local/shared failure classification, plus exact receipt/checkpoint recovery under a clearly stated shared-disk fault model. This is a comparison of stated aims and evaluated mechanisms, not proof that no other study covers the same combination. Dynatune already adapts Raft election parameters from network measurements without changing the Raft core [12], so adaptive timing alone is also not novel. Our final evidence establishes only a small witness effect and no installed ML recovery benefit.

The system combines a protocol witness rule with advisory classification, collaborative encoder sharing, and durable FL recovery. Its research question is whether that combination changes *installed recovery decisions* and completed FL work while preserving consensus and duplicate safety. The observed witness effect is limited, and the complete combination has not been established as a novel algorithm. The bibliography and source-verification record are in `manuscript/references.bib` and `manuscript/literature-verification.json`; the detailed comparison is in `docs/RELATED_WORK_AND_NOVELTY_ASSESSMENT.md`.

| Established research direction | Implemented treatment here | Empirically isolated in final study? |
|:---|:---|:---|
| Raft–Flower recovery [11] | Prior stateful FL recovery using Raft and Flower | Closest prior art; this work adds a matched witness/ML intervention study, with no ML benefit established |
| Raft timeout and majority commitment [1,12] | Standard comparator and safety boundary | Same core across four arms; timing adaptation itself is established |
| Indirect witness evidence | Witness-only rule | Yes, versus standard |
| Local online failure classifier | Local arm | Yes, beyond witness arm; no installed ML actions |
| Shared representation / personalized head | Dual arm | Yes, beyond local arm; five pretraining installations |
| Durable FL aggregation and receipts | All arms | Integrity checked, not an unsafe ablation |

# System architecture

Each simulated or native peer maintains Raft state, a boot identity, and protocol telemetry. The ten-feature extractor summarizes heartbeat timing, RTT and jitter, loss, missed-heartbeat run, term and log deltas, witness alive fraction, and local scheduling lag. A horizon-based self-labeler freezes the observation at suspicion time, resolves it from later protocol evidence, and excludes unresolved cases. Delayed labels train a small NumPy encoder and personalized classifier head; a drift signal can modify local training. The collaborative loop exchanges learned encoder reports, aggregates eligible peer updates, commits a version via Raft, and installs the committed encoder without replacing the local head. These mechanisms are implemented, but their presence does not establish useful operational interventions.

The witness path evaluates fresh corroboration before recommending a handover. For silence that could equally reflect a crash or partition, the model abstains. Model readiness, entropy, threshold, and freshness gates further limit action. A suggested timeout cannot grant a vote, commit an entry, or override a quorum. The simulator and native runtime are distinct implementations and cannot be assumed behaviorally equivalent merely because both use these names.

The Flower ServerApp owns aggregation and execution; Raft leadership does not automatically move a ServerApp to another process. Client contributions are staged with session, logical round, base-model digest, contribution identity, and payload digest. A quorum-committed manifest authorizes the round; the accepted payloads remain on the local shared store. The journal and checkpoint are written atomically, and reconciliation checks digests and contribution uniqueness after restart. In the measured recovery trials a runner explicitly resubmitted Flower work. Losing the coordinator's shared disk is outside the verified fault model.

![Figure 2. Conceptual fast feedback and slow encoder-sharing loop. Only a committed encoder is installed, and the personalized head remains local.](figures/02-learning.pdf){ width=95% }

![Figure 3. Conceptual witness branches: fresh alive evidence, crash evidence or ambiguity lead to different bounded decisions.](figures/03-witness.pdf){ width=95% }

![Figure 4. Conceptual advisory boundary. The classifier may affect a timer, but Raft voting, quorum and log rules remain unchanged.](figures/04-safety.pdf){ width=95% }

![Figure 5. Conceptual Flower manifest, idempotent receipt and atomic checkpoint path; process recovery requires explicit resubmission and the shared disk.](figures/05-checkpoint.pdf){ width=95% }

# Methodology

## Frozen simulator comparison

The final protocol fixed 30 seed blocks (18000–18029), four treatments (standard, witness, local ML, dual loop), and five conditions (healthy, 175-ms delay, 0.90 asymmetric loss, leader crash, and full leader isolation) before the final seed was opened. This yields 600 scheduled trials. All arms use the same five-voter Raft implementation, incremental replication, synthetic non-IID workload, 40-ms heartbeat, 150–300-ms randomized election bounds, and 2,200-ms observation horizon. Fault rules, workload releases, and component random streams are matched. Dynamic current-leader targeting matches the fault *rule* rather than guaranteeing identical packet histories after treatments diverge. A development seed was excluded from inference.

The primary contrast is the per-seed sum of witness minus standard completed live-leader handovers in four no-crash conditions. An audit after execution showed why isolation handovers must not automatically be called unnecessary: a fully isolated leader lacks quorum. Isolation is retained in the predefined numerical contrast, but substantive unnecessary-handover interpretation is restricted to delay and asymmetric loss where alternative quorum paths remain. The 95% percentile interval resamples the 30 seed blocks 5,000 times with analysis seed 42. Conditions inside a seed are not treated as independent replicates. We did not preregister a null-hypothesis test.

Training seeds 8100–8124 and validation seeds 8300–8304 are disjoint from final evaluation seeds. A 439-gap classification cohort derived from evaluation seed 18000 is scored against independent injected truth, which is not available to the deployable classifier. Three classes are link failure, crash, and healthy/slow. Metrics include class precision/recall/F1, macro-F1, balanced accuracy, Brier score, expected calibration error, and confidence risk/coverage. The 0.60 decision threshold was not tuned on this cohort. Raw classifier predictions are distinguished from operationally eligible Raft advice.

## Separate native and formal evidence

The native study predeclared five seeds (101–105), two faults, and four arms: 40 attempted trials with five local Raft peer processes, real UDP sockets, actual Flower 1.40.0 workers, and two logical Flower rounds. Original outcomes (17 verified, 23 failed) are preserved. A post-run verifier corrected 18 false negatives caused by restarted process names; its separate records yield 35 verified attempts and five genuine pre-fault Flower failures. The five failures remain in the denominator. Recovery comparisons are exploratory because the independent block count is five and some matched pairs are missing. Native processes shared a Windows host and SQLite storage; these results are not pooled with simulator times.

The Python bounded checker uses three voters, terms 0–2, at most two log entries, one captured append message, and one abstract FL receipt. Vote exchange and majority commitment are atomic abstractions. TLC did not execute because the JAR was absent and the Java capability probe timed out. No complete mathematical or implementation refinement proof is claimed.

![Figure 6. Frozen virtual-clock design: 30 seed blocks, five fault conditions and four treatments. The native study is separate.](figures/06-design.pdf){ width=95% }

# Results

All **600/600** final virtual-clock trials completed their synthetic workload, retained consistent committed prefixes, matched the uninterrupted reference model digest, and recorded zero duplicate applications. This is recovery integrity *within that simulator and fault matrix*. The distinct native analysis verified **35/40** attempts; five failed before the scheduled fault. No physical multi-machine trial was executed.

**Table 1. Completed live-leader handovers across 30 virtual-clock trials per condition and treatment.**

| Condition | Standard (count) | Witness (count) | Interpretation |
|:---|---:|---:|:---|
| Healthy | 0 | 0 | No injected fault |
| Delay | 2 | 0 | Two standard handovers avoided |
| Asymmetric loss | 2 | 0 | Two standard handovers avoided |
| Full leader isolation | 27 | 27 | Successor may preserve availability |

The four-event delay-plus-loss difference corresponds to a **-0.133** witness-minus-standard paired mean per seed in the predeclared four-condition sum, with seed-block bootstrap 95% interval **[-0.267, -0.033]**. Isolation contributes zero to this paired difference. This is a small, scenario-specific simulator effect. No isolation benefit is observed. Median crash-to-successor time was approximately **196.7 virtual milliseconds** in every arm (30 crash runs each), and median fault-to-workload completion was **521.4 virtual milliseconds**. The latter is not an independently timestamped fault-to-committed-checkpoint interval.

![Figure 7. Measured completed live-leader handovers under delay and asymmetric loss, summed across 30 seeds per condition; only these four standard events support the unnecessary-handover contrast.](figures/07-handovers.pdf){ width=95% }

![Figure 8. Measured median crash-to-successor interval (virtual milliseconds), 30 crash trials per treatment. This is not physical-network latency.](figures/08-crash.pdf){ width=95% }

Local and dual-loop arms each recorded **zero operational ML advisory actions over 305 fault decisions**. Witness installed 67 rule-based actions over 308 decisions. In the **simulator**, all 305 local and all 305 dual decisions reported readiness. The local fallback ledger recorded 240 `ambiguous_silence`, 48 `below_action_threshold` and 17 `high_entropy`; the dual ledger recorded 240 `ambiguous_silence` and 65 `high_entropy`. **Stale model was not a recorded simulator fallback reason in this matrix.** In the separate native study, zero peers were model-fresh at measured faults and native fallback records included stale-model and high-entropy reasons. The trial label totals did not increase in the simulated measured windows, so this matrix does not demonstrate fresh online adaptation during recovery. Five shared encoder installations occurred in simulated dual-loop pretraining. The associated **175,436 simulated ML bytes** are a pretraining estimate, not measured network compression or native socket traffic.

On the separate 439-gap cohort (150 link, 45 crash, 244 healthy/slow), local macro-F1 was **0.439** and dual-loop macro-F1 was **0.370**. Both classified all 45 crash gaps as crash, but each also called 60 link gaps crashes; crash precision was 0.429 for each. Local and dual healthy/slow recalls were 0.311 and 0.090. These raw scores neither imply safe election timing nor represent 30 independent classifier replications. At confidence cutoff 0.60, local coverage was 0.654 with selective risk 0.711; dual coverage was 0.658 with risk 0.740. This cutoff is a scoring diagnostic, not the complete operational gate.

![Figure 9. Measured held-out macro-F1 on one 439-gap five-peer cohort; the observations are correlated and do not represent 30 classifier replications.](figures/09-classifier.pdf){ width=95% }

![Figure 10. Measured local and dual confusion matrices, with true classes as rows and predicted classes as columns: link, crash, healthy/slow. Both models have zero raw abstentions.](figures/10-confusion.pdf){ width=95% }

![Figure 11. Measured held-out expected calibration error and selective error risk at a diagnostic 0.60 confidence cutoff. Coverage was 0.654 local and 0.658 dual.](figures/10b-calibration.pdf){ width=95% }

In verified native runs, both Flower rounds had five unique client contributions each, with the resumed checkpoint digest and held-out accuracy matching the same-seed uninterrupted reference. Accuracy reached 1.0 on this small synthetic task, which supports exact recovery but provides weak evidence about difficult applications. All measured native fault windows had zero installed ML timing changes. The original verifier statuses and corrected posthoc statuses are both preserved; the five pre-fault failures are reported rather than replaced.

![Figure 12. Measured audited native single-host outcomes: 35 verified attempts and five failures before fault injection, from 40 scheduled attempts.](figures/11-native.pdf){ width=95% }

The bounded Python checker explored **103,000** distinct abstract states through depth seven with no detected invariant violation in its modeled election, log, receipt, encoder-version, and advisory-only checks. The regression suite passed **270 tests with zero warnings** in the frozen checkpoint. These checks increase confidence within their boundaries and are not a proof of arbitrary physical executions.

![Figure 13. Bounded Python model-checker state counts by exploration depth; 103,000 states in total through depth seven. TLC was not run.](figures/12-formal.pdf){ width=95% }

# Research-question verdicts

**Table 2. Final verdicts for the frozen matrix.** These are within-scope findings, not universal performance claims.

| Question | Verdict | Evidence boundary |
|:---|:---|:---|
| RQ1: Do witnesses reduce avoidable handovers? | Partially supported | Four fewer under delay and asymmetric loss; no observed isolation benefit. |
| RQ2: Is recovery integrity preserved? | Supported within tested scope | 600/600 simulated workloads matched the reference; separate native audit verified 35/40 attempted runs. |
| RQ3: Does local ML improve recovery beyond witnesses? | Not supported here | Zero installed local ML actions in 305 simulator fault decisions; no added crash recovery benefit. |
| RQ4: Does shared-encoder learning improve beyond local ML? | Not supported here | Five pretraining installs, zero installed dual ML actions in 305 decisions, and lower held-out macro-F1 (0.370 versus 0.439). |
| RQ5: Are safety, abstention and cost acceptable? | Partially supported descriptively | Tested integrity held; abstention dominated ML decisions; dual pretraining used 175,436 simulated ML bytes. Native cost and physical durability remain unestablished. |

# Discussion

Witness corroboration had a measurable but narrow role: it prevented four live-leader handovers under transient delay and directional loss. Full isolation did not benefit, consistent with the observational ambiguity between an unreachable crashed leader and an unreachable live leader. The observed ML outcome is more restrictive than its raw classification recall suggests. A model that predicts 45/45 crash examples can still cause harm if it also predicts 60 links as crashes; in this study the operational gate abstained entirely. Safe abstention is evidence of restraint, **not evidence of useful classifier intervention**.

The dual loop changed encoder state, but its macro-F1 was lower than local-only on the held-out cohort and it incurred additional simulated pretraining communication. Negative transfer from heterogeneous peer observations is a plausible explanation, not a causal result established by this study. Other possible explanations include weak healthy/slow discrimination, class imbalance, and insufficient fresh resolved labels in the simulated recovery window. Native model staleness is a **separate observed constraint** in the real-process study. None is resolved by claiming that high raw crash recall equals an operational gain. The native study confirms learned-state installation and real process recovery, but its zero eligible timing interventions cannot support a native ML superiority statement.

# Threats to validity

**Internal:** Fault rules are matched, but dynamic leader targeting can create different packet histories after a policy changes leadership. The native audit corrected a process-name measurement defect after execution; original and corrected records remain separate. No unsuccessful native run was replaced. **Construct:** The simulator's `handovers` field counts any live-leader replacement. Under full isolation this is not necessarily unnecessary. Simulator bytes and CPU time are not equivalent to complete physical network or host resource overhead. Fault-to-workload completion is not exact commit latency. **Statistical:** Thirty seed blocks support uncertainty for the specified simulator; the 439 classifier gaps are correlated within one five-peer population. Native evidence has only five independent seeds and incomplete matched blocks. **External:** Synthetic non-IID data, one simple application model, five voters, one delay and one loss strength limit transfer. All native processes and SQLite state shared a single host. **Formal:** Bounded abstract exploration omits arbitrary RPC races, disks, and unbounded terms; TLC was not run. The verified bibliography does not prove uniqueness of the full architecture.

# Limitations and future work

Independent physical-machine fault tolerance was intentionally deferred. The current records do not establish independent-host checkpoint availability, coordinator-host or disk-loss recovery, autonomous Flower coordinator transfer, or fencing after network partition. Recovery assumes shared local storage and explicit Flower resubmission. More demanding datasets, fresh model opportunities during actual faults, independent-host durability, and a full formal refinement argument are research extensions. They are not counted as completed capabilities. A stronger collaborative-learning claim would require repeated held-out training populations and observed installed interventions, including failures and overhead.

# Conclusion

Within the frozen virtual-clock comparison, witness corroboration modestly reduced live-leader handovers under delay and directional loss while preserving tested recovery integrity. Neither local nor collaborative ML added operational recovery advice in the final matrix, and the collaborative classifier scored below local-only on one held-out cohort. Actual single-host Raft–Flower processes demonstrated exact, duplicate-safe recovery in 35 of 40 attempts, with five pre-fault failures and explicit restart dependency. Bounded checks found no violation within their model, but physical multi-machine durability and broad superiority remain unverified. The defensible contribution is a carefully delimited evaluation of consensus-preserving, uncertainty-aware recovery, including its negative findings.

# Reproducibility and data availability

The protocol, raw JSONL, CSV, paired analysis, native original and posthoc records, source snapshots, per-file checksums, and regression report are identified in `docs/FINAL_REPRODUCTION_GUIDE.md`. Figures are regenerated from frozen artifacts with `python manuscript/build_figures.py`. Historical RQ tables and exploratory ablation pilots are excluded from confirmatory claims. No new experiment was run to prepare this manuscript.

# References

[1] D. Ongaro and J. Ousterhout, “In Search of an Understandable Consensus Algorithm,” USENIX ATC, 2014. Official source: https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro.

[2] T. D. Chandra and S. Toueg, “Unreliable Failure Detectors for Reliable Distributed Systems,” Journal of the ACM, 1996. DOI: 10.1145/226643.226647.

[3] N. Hayashibara, X. Défago, R. Yared and T. Katayama, “The Phi Accrual Failure Detector,” SRDS, 2004. DOI: 10.1109/reldis.2004.1353004.

[4] A. Das, I. Gupta and A. Motivala, “SWIM: Scalable Weakly-Consistent Infection-Style Process Group Membership Protocol,” DSN, 2002. DOI: 10.1109/dsn.2002.1028914. Crossref omitted the year; the OpenAlex DOI record identifies 2002.

[5] A. Dadgar, J. Phillips and J. Currey, “Lifeguard: Local Health Awareness for More Accurate Failure Detection,” DSN Workshops, 2018. DOI: 10.1109/dsn-w.2018.00017.

[6] B. McMahan, E. Moore, D. Ramage, S. Hampson and B. Agüera y Arcas, “Communication-Efficient Learning of Deep Networks from Decentralized Data,” AISTATS, 2017. Official source: https://proceedings.mlr.press/v54/mcmahan17a.html.

[7] L. Collins, H. Hassani, A. Mokhtari and S. Shakkottai, “Exploiting Shared Representations for Personalized Federated Learning,” ICML, 2021. Official source: https://proceedings.mlr.press/v139/collins21a.html.

[8] A. Bifet and R. Gavaldà, “Learning from Time-Changing Data with Adaptive Windowing,” SIAM International Conference on Data Mining, 2007. DOI: 10.1137/1.9781611972771.42.

[9] Y. Geifman and R. El-Yaniv, “SelectiveNet: A Deep Neural Network with an Integrated Reject Option,” ICML, 2019. Official source: https://proceedings.mlr.press/v97/geifman19a.html.

[10] D. J. Beutel and colleagues, “Flower: A Friendly Federated Learning Research Framework,” arXiv preprint 2007.14390, 2020. Official source: https://arxiv.org/abs/2007.14390.

[11] R. Dautov and E. J. Husom, “Raft Protocol for Fault Tolerance and Self-Recovery in Federated Learning,” SEAMS, 2024, pp. 110–121. DOI: 10.1145/3643915.3644093.

[12] K. Shiozaki and J. Nakamura, “Dynatune: Dynamic Tuning of Raft Election Parameters Using Network Measurement,” IPDPS Workshops, 2025. DOI: 10.1109/ipdpsw66978.2025.00091.

The machine-readable bibliography is `manuscript/references.bib`; DOI and official-source metadata snapshots are in `manuscript/literature-verification.json`. These references support the related-work comparison, not a claim that every relevant publication has been found.
