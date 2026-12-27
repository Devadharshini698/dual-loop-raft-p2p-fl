# Revision 11.1 matched recovery baselines

All six methods use the same five-node incremental Raft implementation, 40 ms heartbeat, synthetic one-round FedAvg workload, per-seed fault schedule, observation APIs and 2,200 ms post-onset horizon. Seeds 51000–51009 are development-only and disjoint from the frozen final cohort. The two ML treatments use the same 304 protocol-derived training observations and fixed 0.60 action threshold. No oracle truth enters the deployed gate.

| Treatment | Evidence eligibility | Subsequent decision |
|---|---|---|
| Standard Raft | None | No advisory timer. |
| Witness-1 | At least one fresh positive | Extend follower timeout. |
| Witness-2 | At least two fresh positives | Extend follower timeout. |
| Witness-2 with agreement | At least two fresh positives; all correlated replies positive | Extend follower timeout. |
| Witness-2 with agreement + local ML | Exactly the previous gate | Readiness, entropy and predicted-class threshold must also allow a link action. |
| Witness-2 with agreement + dual ML | Exactly the previous gate | Same ML safety tests, using the shared pretraining encoder. |

All witness paths use the same request/response correlation, boot, term, identity and two-heartbeat freshness checks. The 40 ms probe wait and 375 ms maximum extension are common. A timer is counted as installed only when the Raft election epoch actually changes. The historical `witness` name retains its one-positive behavior; the six new names avoid reinterpreting the old artifact.

## Development result (actual virtual simulator events)

| Treatment | Complete / attempted | Median fault-onset-to-checkpoint ms | Election attempts | Unnecessary handovers | Installed extensions | Total transmitted bytes |
|---|---:|---:|---:|---:|---:|---:|
| Standard | 70 / 70 | 525.85 | 128 | 4 | 0 | 16,982,376 |
| Witness-1 | 70 / 70 | 427.93 | 81 | 1 | 32 | 17,533,977 |
| Witness-2 | 70 / 70 | 427.93 | 81 | 1 | 32 | 17,533,977 |
| Witness-2 with agreement | 70 / 70 | 427.93 | 81 | 1 | 32 | 17,533,977 |
| Matched local ML | 70 / 70 | 525.85 | 128 | 4 | 0 | 17,486,387 |
| Matched dual ML | 70 / 70 | 525.85 | 128 | 4 | 0 | 17,486,387 |

All 420 rows report prefix consistency, zero duplicate model applications, exact reference model agreement and completed workload. Mean held-out application accuracy was 0.99867 in each method on this easy synthetic task. This is not a classifier accuracy result or evidence that real applications would be equally easy. The latency column is checkpoint completion relative to fault onset; it is not the time to elect a new leader. The paired mean across ten seed-level seven-scenario averages is **−39.54 ms** for standard-to-witness and **+39.54 ms** for witness-with-agreement-to-either-ML. Individual seed-level witness effects range from −125.74 to +42.80 ms; see `summary.json` for every paired row. These are development diagnostics, not a superiority claim.

No ML bytes were sent during these 420 trial windows. Dual pretraining separately transmitted 175,436 ML bytes and 90,249 protocol bytes to commit five encoder versions. The traffic table includes only trials; end-to-end costs must include pretraining. Witness interventions change election and client transmission patterns, so the total-byte difference is not simply probe overhead.

The three witness gates were observationally equivalent on this cohort. Tests verify that one positive, two positives and mixed replies produce different eligibility where intended. A later independent cohort with naturally varied witness reports is required before claiming a benefit from the stricter threshold.

| Scenario (10 seeds each) | Standard unnecessary handovers | Witness-2 agreement unnecessary handovers | Witness-2 agreement installed timers | Matched dual installed timers |
|---|---:|---:|---:|---:|
| Healthy | 0 | 0 | 0 | 0 |
| Network delay | 1 | 0 | 10 | 0 |
| Asymmetric loss | 1 | 0 | 12 | 0 |
| Partial observer link loss | 1 | 0 | 10 | 0 |
| Leader crash | 0 | 0 | 0 | 0 |
| Full leader isolation | 0 | 0 | 0 | 0 |
| Overlapping crash and link loss | 1 | 1 | 0 | 0 |

The isolation replacement is no longer counted as unnecessary because the original leader lacked a reachable majority. `summary.json` contains full per-scenario completion, latency, traffic, workload, decision and funnel summaries for every method; `trials.jsonl` retains each raw trace.
