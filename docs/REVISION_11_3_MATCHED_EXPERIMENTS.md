# Revision 11.3: matched simulator experiment

The manifest at `results/revision11/11_3/matched_verified/manifest.json` was written before outcomes. Six independent development seeds (56000–56005), 17 predeclared cases and five treatments yielded **510 trials**, 102 per treatment. Each seed/case block uses the same five peers, incremental Raft, initial model, workload releases, baseline links and fault schedule. Transport and election random streams are independently seeded. A–D form the relay × timeout-extension factorial; E has the same forwarding opportunity but selects the first alternate peer rather than the freshest witness. These are simulated virtual-time measurements, not native Flower or physical-network data.

The earlier `matched`, `matched_final` and `matched_corrected` raw runs are preserved. The first two mislabeled directional loss as heartbeat delay. The third fixed that case but revealed that a witness scheduled to fail “after positive evidence” actually failed before the probe reply. `matched_verified` corrects both scenario definitions. All comparisons below use that final schedule. These were scenario-fidelity corrections, not changes to relay or timeout policy.

| Treatment | Complete | Mean / median / P95 checkpoint ms after marker | Mean total bytes/trial | Mean elections | Mean unnecessary handovers |
|---|---:|---:|---:|---:|---:|
| A direct | 102/102 | 530.17 / 602.40 / 848.21 | 238,559 | 0.784 | 0.078 |
| B timeout extension | 102/102 | 515.91 / 602.27 / 848.46 | 243,366 | 0.627 | 0 |
| C witness relay | 102/102 | 421.88 / 419.04 / 649.22 | 245,575 | 0.765 | 0.088 |
| D relay + extension | 102/102 | 390.77 / 305.17 / 641.32 | 249,386 | 0.627 | 0 |
| E generic relay | 102/102 | 427.12 / 420.44 / 649.22 | 245,097 | 0.765 | 0.088 |

All 102 trials in each group completed. The cohort therefore establishes **latency**, not completion-probability, differences. Every completed model matched the uninterrupted reference digest. No run was excluded or censored. The runner retains incomplete/error rows; pairwise restricted time would right-censor them at 2,200 ms. The machine-readable `summary.json` is authoritative.

IQR / maximum checkpoint duration (ms): A **240.01 / 1130.93**, B **292.19 / 889.71**, C **267.35 / 767.81**, D **253.49 / 767.81**, E **305.81 / 767.81**. These are observed sample tails, not guarantees beyond the tested horizon and six seeds.

Mean contribution-readiness-to-quorum-commit duration (ms): A **134.90**, B **134.62**, C **110.86**, D **107.21**, E **114.29**. `stage_at_fault.outstanding_prepared`, per-contribution `readiness_to_commit_ms`, election timestamps, handover counts and exact digest checks remain in each raw trial.

Paired difference is `control − candidate`, so positive means the candidate is faster. A seed-block bootstrap resamples six seed means, preserving within-seed case correlation (2,000 draws, RNG seed 113). This development cohort supports limited generalization.

| Comparison | Better / tied / worse cases | Mean difference ms | Median difference ms | Seed-block 95% CI ms | Worst slowdown ms |
|---|---:|---:|---:|---:|---:|
| B vs A | 8 / 89 / 5 | +14.25 | 0 | +5.52 to +22.45 | 249.51 |
| C vs A | 44 / 58 / 0 | +108.29 | 0 | +94.67 to +126.38 | 0 |
| D vs B | 51 / 51 / 0 | +125.14 | +6.55 | +121.29 to +128.47 | 0 |
| D vs C | 11 / 91 / 0 | +31.11 | 0 | +12.63 to +49.43 | 0 |
| C vs E | 12 / 71 / 19 | +5.24 | 0 | +3.18 to +6.90 | 14.39 |

The factorial interaction estimate, `(D−C benefit) − (B−A benefit)`, is **+16.86 ms** with seed-block interval **−1.00 to +31.20 ms**. Its sign is uncertain. Witness selection has a small mean advantage over generic relay, concentrated in the predeclared witness-failure case. In the corrected post-positive witness-failure case, both relays can fail. C is slower than E in more individual cases than it is faster.

**H6:** supported for latency in this cohort; no completion-rate benefit was measurable because A also completed all trials. **H7:** inconclusive as a general witness-selection claim; the +5.24 ms mean depends on the scenario mixture and C is slower in 19 pairs. **H8:** inconclusive; the interaction interval crosses zero. **H9:** supported as a bounded measured invariant (510/510 prefix consistency, exact model, no duplicate application), not a formal proof. **H10:** supported for this cohort's moderate byte increase and lower P95, but external overhead budgets and longer-tail behavior remain untested. A generic relay remains a credible simpler alternative. Do not add witness relay to native Flower solely on this development cohort.
