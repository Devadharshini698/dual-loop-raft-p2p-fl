# Revision 11.2: matched operational recovery

The predeclared recovery population uses 20 independent seeds (55000–55019), seven scenarios per seed and six treatments: **840 actual simulator trials**. The optional logistic treatment was not made operational because the existing trial-copy and shared-encoder interfaces assume a split neural model; adapting them was outside the smallest justified comparison. Every matched seed/scenario block has the same workload releases, fault schedule, five-voter incremental Raft, witness correlation, 40 ms heartbeat and 0.60 ML threshold. The trial ledger contains all attempts and per-event timestamps. These are deterministic virtual-network results, not native Flower processes or physical computers.

| Treatment | Complete / 140 | Fault-only median / P95 ms | Worst ms | Elections | Original-leader-quorum attempts* | Unnecessary handovers | Installed extensions | Total trial bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Standard Raft | 140 | 458.62 / 657.48 | 783.38 | 182 | 50 | 6 | 0 | 33,323,371 |
| Witness-2 agreement | 140 | 413.16 / 685.48 | 770.30 | 110 | 10 | 0 | 66 | 34,558,696 |
| Legacy local ML | 140 | 442.74 / 658.38 | 783.38 | 138 | 27 | 1 | 32 | 34,544,010 |
| Legacy dual ML | 140 | 442.74 / 658.38 | 783.38 | 138 | 27 | 1 | 32 | 34,544,010 |
| V2 local ML | 140 | 458.62 / 657.48 | 783.38 | 182 | 50 | 6 | 0 | 34,496,316 |
| V2 dual ML | 140 | 448.11 / 685.51 | 783.38 | 177 | 48 | 6 | 7 | 34,486,970 |

Fault-only time excludes the healthy case (120 attempted trials per treatment) and measures from the common schedule marker at fault onset to exact checkpoint completion. The full all-scenario distribution and per-scenario breakdown are in `operational_summary.json`. Every trial reported committed-prefix consistency, exact reference-model digest, zero duplicate applications and mean held-out **application** accuracy .99933 on this easy synthetic workload. This common accuracy does not establish better ML classifier quality or a realistic application advantage.

*The attempt column is an **offline proxy**, not proof that an election could have been avoided: it counts election starts before the fault interval ends when the original leader has a potentially reachable majority under the injected crash/drop schedule. It does not model whether high asymmetric loss lets the quorum communicate promptly. The exact vote timestamps and classification are retained in `election_context.jsonl`.

## Recovery decision funnel

| ML treatment | All model predictions | Evidence-eligible predictions | Link score ≥.60 and entropy ≤.75 | Installed timers | New online labels |
|---|---:|---:|---:|---:|---:|
| Legacy local | 305 | 65 | 32 | 32 | 65 |
| Legacy dual | 305 | 65 | 32 | 32 | 65 |
| V2 local | 304 | 64 | 0 | 0 | 0 |
| V2 dual | 304 | 64 | 7 | 7 | 0 |

The matched witness-only method had 66 eligible decisions and installed 66 timers. Legacy local/dual were blocked by 240 ambiguous-silence cases, 33 below-threshold eligible decisions and 27 expired decisions each. V2 local had 240 ambiguous, 62 below-threshold, two high-entropy and 26 expired; V2 dual had 240 ambiguous, 54 below-threshold, three high-entropy and 26 expired. Among generated predictions all pretrained models were ready; no readiness failure was observed. Some crash thresholds passed on evidence-ineligible observations, but the advisory gate disallowed those as link extensions. Counts in the funnel are non-nested; prediction is not intervention.

Among **eligible** predictions, link probabilities ranged .498–.760 for legacy local (median .522; 32/65 passed both gates), .517–.746 for legacy dual (median .576; 32/65 passed), .092–.593 for V2 local (median .453; 0/64 passed) and .141–.615 for V2 dual (median .470; 7/64 passed). These values are in `operational_summary.json`; the earlier full-prediction probability summary is archived as a superseded analysis artifact.

## Paired uncertainty and adverse outcomes

Mean fault-marker-to-checkpoint difference, second minus witness-only, averaged within each of 20 matched seed blocks across seven scenarios: legacy local and dual **+8.63 ms** each (approximate normal 95% interval +0.64 to +16.62); V2 local **+24.46 ms** (+9.66 to +39.25); V2 dual **+22.95 ms** (+7.87 to +38.03). This is a development cohort and does not warrant a population-wide superiority claim. Witness-only has a better median and fewer unnecessary handovers, although its P95 is higher than standard or legacy ML. The slower ML variants are not rescued by their identical high application accuracy.

V2 local makes no actual advisory action in this cohort. V2 dual's seven extensions are fewer than witness-only's 66, and its six unnecessary handovers equal standard Raft. All 60 crash/isolation/overlap case workloads per treatment completed, but these cases show no installed timer under any ML treatment; do not claim that ML caused their successful recovery. Legacy dual incurred 342,093 ML pretraining bytes and V2 dual 340,911, excluded from the trial-byte table. Trial-byte differences also reflect Raft retransmission, election and application timing; they cannot be attributed to encoder compression alone. No run was discarded for poor performance.
