# Prompt 11.5A research completeness audit

This audit uses the frozen 11.5 raw ledgers and historical 11.3/11.4 records. `results/revision11/11_5/completeness_analysis.json` supplies the six requested paired contrasts, individual seed means, leave-one-seed-out means, scenario means, and relay failure counts. Its positive effect means the candidate completed its checkpoint sooner than the control. No reserved final seeds were used, no benchmark was rerun, and no recovery policy changed.

## Requirement coverage

| Prompt 11.5 requirement | Status | Evidence | Remaining limit |
|---|---|---|---|
| 1. Starting state and branch | Satisfied | Git branch `revision11/prompt-11-5`, starting SHA in population manifests | Local commit follows final gate |
| 2. Research motivation | Satisfied | `REVISION_11_5_HISTORICAL_INTERVENTION_AUDIT.md` | Simulator scope |
| 3. Verified Python | Satisfied | `REVISION_11_5_CORRECTNESS_VALIDATION.md`, independent log | Managed terminal temp ACL fails |
| 4. Historical audit | Satisfied | Historical manifest, case traces, SHA-256 checksums | Cohorts remain separate |
| 5. Harmful classification | Satisfied | Historical classifications and new paired comparisons | Threshold is an engineering assumption |
| 6. Root-cause traces | Partial | Historical case traces and `diagnostics.json` | Some timing interactions remain observational |
| 7. Application relevance | Satisfied | Relay code audit, no-work controls, readiness-to-acceptance diagnostics | No separate one-factor gate ablation |
| 8. Simulator fidelity | Satisfied | `REVISION_11_5_SIMULATOR_FIDELITY.md` | No bandwidth or contention model |
| 9. Simplification candidates | Satisfied / not applicable | `REVISION_11_5_SIMPLIFICATION_DESIGN.md` | Existing Arm I already has proposed gate; no new K/L justified |
| 10. Causality of policy inputs | Satisfied | Existing relay code and matched fault schedules | Hidden-state isolation relies on existing regression coverage |
| 11. Raft and contribution safety | Satisfied empirically | `verification.json`, all 1,736 exact model/prefix checks | Bounded simulation, not proof |
| 12. Complexity accounting | Satisfied | Simplification design | No added core state/messages |
| 13. Separate populations | Satisfied | Pilot/development/validation/targeted manifests | Only five independent seeds each |
| 14. Primary treatment arms | Satisfied | Eight-arm manifests and raw ledgers | Optional K/L correctly absent |
| 15. Scenario coverage | Partial | 17 representative and nine targeted cases | No isolated lost-ACK or forced race case |
| 16. Practical thresholds | Satisfied as predeclared assumptions | `run_revision11_5.py` and population manifests | No deployment SLA supplied |
| 17. Operational metrics | Partial | Summaries, comparisons, `diagnostics.json`, raw events | Retransmission attribution is only a candidate count; failed ACKs not separately parameterized |
| 18. Paired statistics | Satisfied with qualification | `completeness_analysis.json`, statistics section below | Five seed-block CIs are fragile |
| 19. Latency/traffic trade-off | Satisfied | `REVISION_11_5_LATENCY_COMMUNICATION_TRADEOFF.md` | No physical link-cost model |
| 20. H16–H20 verdicts | Satisfied | `REVISION_11_5_RESEARCH_VERDICTS.md` | H18/H19 remain inconclusive |
| 21. Regression | Satisfied | Independent `331 passed` log, focused `38 passed` record | Original managed runner failure preserved |
| 22. Required deliverables | Satisfied | Ten 11.5 reports; ledgers and diagnostics under `results/revision11/11_5/` | No new-policy trace because no new policy |
| 23. Scope restrictions | Satisfied | Git source audit | No core ML, Raft, Flower or dashboard change |
| 24. Architecture recommendation | Satisfied | Simplification and verdict reports | Arm I is provisional, J useful in targeted topology |
| 25. Completion and local commit | Satisfied after independent gate | Correctness record, this audit, local Git commit | No GitHub push authorized |

## Paired statistical completeness

The **five seeds**, each averaged over 17 scenarios, are the independent bootstrap units. Counts below classify **all 85 paired blocks**, including blocks with no policy action; this differs from the action-conditioned counts in `comparisons.json`. “Benefit” is control time minus candidate time. `P95 Δ` is the 95th percentile of paired benefits, **not** a difference of arm P95s. A beneficial block exceeds +40 ms; a harmful one is below −40 ms.

| Validation contrast | Mean benefit ms | Median ms | Seed-block 95% CI ms | Benefit / neutral / harm | P95 Δ ms | Worst candidate delay ms | Extra bytes/trial |
|---|---:|---:|---:|---:|---:|---:|---:|
| I vs H | 131.08 | 7.59 | [118.47, 146.89] | 39 / 46 / 0 | 494.69 | 0 | 2,002 |
| I vs A | 130.10 | 27.97 | [112.94, 146.36] | 40 / 41 / 4 | 514.70 | 206.46 | 1,405 |
| J vs I | 1.71 | 0 | [0.13, 3.46] | 0 / 85 / 0 | 15.05 | 3.40 | 7,346 |
| D vs I | 7.02 | 0 | [1.57, 14.29] | 4 / 81 / 0 | 27.12 | 35.18 | 14,935 |
| C vs E | 1.47 | 0 | [0.13, 2.81] | 0 / 85 / 0 | 13.82 | 3.40 | 2,771 |
| B vs A | −9.30 | 0 | [−10.81, −7.55] | 1 / 75 / 9 | 0 | 196.95 | 8,209 |

Development means for the same ordered contrasts were **131.32, 175.35, −0.84, 4.20, −0.88, and 36.16 ms**. The corresponding development seed-block intervals were [125.08, 142.18], [119.99, 230.55], [−2.21, 0.18], [−0.48, 11.99], [−2.43, 0.24], and [−8.09, 80.41] ms. Development counts, medians, P95 paired benefits, worst delays and byte deltas are all retained in `completeness_analysis.json` rather than selectively omitted. I vs A and D vs I change multiple mechanisms, so their paired effects cannot be assigned to forwarding or timeout extension alone.

### Seed sensitivity

| Validation contrast | Seed 60000 | 60001 | 60002 | 60003 | 60004 | Leave-one-seed-out mean range |
|---|---:|---:|---:|---:|---:|---:|
| I vs H | 119.37 | 119.42 | 117.10 | 141.73 | 157.78 | 124.41 to 134.58 ms |
| J vs I | 4.79 | 0 | 2.92 | −0.20 | 1.05 | 0.94 to 2.19 ms |
| D vs I | 1.64 | 21.41 | 7.34 | −0.14 | 4.84 | 3.42 to 8.81 ms |

Individual seed effects and leave-one-out values for **all six** contrasts and both populations are in the machine-readable analysis. Five blocks make percentile intervals sensitive to any one block and do not estimate scenario-prevalence uncertainty. The small positive J vs I interval does **not** establish practical superiority or equivalence; its mean is far below the predeclared 40 ms meaningful-change margin.

## Harm, relay delivery and communication

In validation B vs A had **nine** harmful acted settings: **four bidirectional** and **five follower-isolation** cases. H vs A had **six** harmful settings: **three leader crashes, two follower isolations and one leader isolation**. I vs H and J vs I had no >40 ms harms in representative validation. I vs A had four harmful blocks and a 206.46 ms worst delay; the contrast also changes consensus policy, so these are not isolated forwarding harms. The historical worst PreVote case was a 993.92 ms delay in persistent partial connectivity; `REVISION_11_5_HARMFUL_INTERVENTION_ROOT_CAUSES.md` has its event sequence. These are case counts, not population prevalence estimates.

`workload.relay.failed` means **an attempted relay did not reach a valid second hop**, not that the application round failed. In development/validation, respectively: C **3/3**, D **0/2**, E **7/10**, I **60/60**, J **1/1** failed relay attempts. In each representative population I made 114 attempts and J 69. All 85 rounds per arm still completed, with exact model recovery. Direct/relay receipt races were observed in validation: **15** I cases and **29** J cases, so duplicate-safe behavior is exercised. The experiment does not force their timing as a standalone condition.

As a defensible *extra-traffic-without-material-benefit* indicator, J vs I had **59 acted-neutral blocks with additional bytes** in each representative population. This does not label individual ACK retries unnecessary; an unacknowledged accepted contribution can legitimately be retried. C vs E had 10 neutral blocks with extra bytes in validation. More detailed transport categories are in `diagnostics.json`, and event-level histories remain in raw ledgers. The `repeated_entry_candidate_bytes` field is only a candidate attribution, not proven retransmission bytes.

## Targeted witness-selection advantage and remaining scenarios

In targeted `witness_failure`, seed **59003**, fault onset was virtual **900 ms**: the observer–leader path lost packets and the generic first alternate was crashed during the relay opportunity. At about **1080 ms**, I chose that alternate and its first hop did not reach a valid second hop. J used fresh correlated witness replies available to the observer at the decision time, selected reachable peer 3, sent the first hop near **1089 ms**, the second hop near **1097 ms**, and checkpointed about **130 ms** earlier. J sent **11,483 more modeled bytes** in that matched block. Across the five targeted seeds this scenario gave J benefits of **62.85–129.99 ms**; it is a constructed stress condition.

Representative leader-crash, leader-isolation and majority-loss blocks also had more failed I relays than J, but **zero checkpoint-time improvement** in those blocks; the successful route was not on the critical path. Thus the same transport symptom occurs in representative cases without the targeted application benefit. This does not establish ordinary prevalence of the 129.99 ms gain.

The simulator has no message-kind-specific loss injection, so a clean “lose only the ACK” trial would require a new transport hook or equivalent code change. Existing asymmetric loss affects all messages on an edge. A forced direct/relay race would likewise require new event scheduling control; natural races above do not isolate this condition. Stale witness behavior is tested only by `witness_after_positive` timing, without a full freshness sweep. These remain **partial coverage**, documented for later focused work. No new runner or core changes were made after the successful independent regression run.

## Engineering thresholds, fidelity and decision

Before evaluation the 11.5 runner manifest fixed **40 ms** as both the minimum meaningful mean latency improvement and the case-level harmful-intervention tolerance, **5,000 bytes/trial** as the assumed acceptable incremental communication cost, **40 ms** as the tail-latency tolerance, and **100 ms** as the maximum assumed case degradation. These are engineering assumptions, not a measured service-level agreement. The 20/80 ms discussion in the statistics report is exploratory sensitivity, not a second prespecified test. J exceeds the 5,000-byte representative cost margin and fails to provide a 40 ms mean benefit. I exceeds the 100 ms targeted witness-failure degradation margin relative to J; topology-specific deployments may choose J. D's validation mean is **7.02 ms faster than I** and arm P95 is **28.81 ms lower** (767.98 vs 796.80), while using **14,935 more bytes/trial**. Its paired 95% seed-block interval [1.57, 14.29] lies below the practical mean margin, and its mechanisms are more complex. These data support **provisional Arm I**, not a universal optimum.

The simulator counts serialized message bytes and models packet loss, configured latency, event scheduling, restoration and acknowledgement timing. It does **not** model payload-dependent delay, bandwidth limits, network congestion, queueing, concurrent traffic contention, serialization CPU cost or processing contention. Lower counted bytes cannot be turned into native latency savings. No physical network or Flower worker measurements are claimed here.

H16 is supported within the modeled cases; H17 is supported for representative application recovery with the targeted tail caveat; H18 remains inconclusive as a separate gate effect; H19 remains untested because no new policy was justified; H20 is supported as bounded empirical integrity, not formal proof. The available evidence does not establish a frequent, observable decision gap that requires AI: generic forwarding already captures the main application benefit, while J's meaningful advantage is limited to a constructed topology and requires dedicated evidence. **Prompt 11.6 should begin as an AI feasibility go/no-go review, not automatic model development.**
