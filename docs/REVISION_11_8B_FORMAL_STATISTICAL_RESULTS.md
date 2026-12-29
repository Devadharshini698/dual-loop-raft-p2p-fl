# 11.8B formal statistical results

All 25 planned slots were attempted. A verified execution requires five durable rounds and the applicable verification checks. The timeout counts against completion. All durations below use seconds. Timing summaries condition on verification unless explicitly stated.

## Completion

| Group | Verified | Percent | 95% Wilson interval |
|---|---:|---:|---:|
| All | 24/25 | 96.0 | 80.5–99.3% |
| Recovery | 15/15 | 100.0 | 79.6–100.0% |
| N0 | 5/5 | 100.0 | 56.6–100.0% |
| N2 | 4/5 | 80.0 | 37.6–96.4% |
| C3 | 5/5 | 100.0 | 56.6–100.0% |
| C9 | 5/5 | 100.0 | 56.6–100.0% |
| C10 | 5/5 | 100.0 | 56.6–100.0% |
| V2.1 | 6/7 | 85.7 | 48.7–97.4% |
| B.1 | 18/18 | 100.0 | 82.4–100.0% |
| 42 | 5/5 | 100.0 | 56.6–100.0% |
| 43 | 4/5 | 80.0 | 37.6–96.4% |
| 44 | 5/5 | 100.0 | 56.6–100.0% |
| 45 | 5/5 | 100.0 | 56.6–100.0% |
| 46 | 5/5 | 100.0 | 56.6–100.0% |

The Wilson score intervals use the two-sided 0.975 standard normal quantile. They are descriptive binomial benchmarks assuming independent Bernoulli outcomes with common success probability within group. A single laptop, serial execution, shared seeds, unequal fault conditions, time order and a tooling amendment limit that assumption. Rows overlap. Five seeds per arm give wide intervals. These are not fleet reliability guarantees. No superiority or equivalence test was prespecified.

![Verification proportions](../results/revision11/11_8b/closure_v21c/verification.svg)

## Whole execution

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| All | 24 | 150.05 | 145.67 | 44.97 | 94.54 | 251.27 |
| Recovery | 15 | 177.24 | 162.57 | 32.73 | 141.19 | 251.27 |
| N0 | 5 | 108.54 | 96.56 | 20.34 | 94.94 | 142.75 |
| N2 | 4 | 99.98 | 97.92 | 6.60 | 94.54 | 109.52 |
| C3 | 5 | 213.16 | 204.79 | 22.33 | 195.00 | 251.27 |
| C9 | 5 | 167.40 | 159.18 | 19.44 | 156.17 | 201.91 |
| C10 | 5 | 151.14 | 145.41 | 16.98 | 141.19 | 181.30 |
| V2.1 | 6 | 166.44 | 162.02 | 55.58 | 109.52 | 251.27 |
| B.1 | 18 | 144.58 | 145.67 | 41.25 | 94.54 | 213.50 |
| 42 | 5 | 171.18 | 181.30 | 60.77 | 109.52 | 251.27 |
| 43 | 4 | 166.19 | 154.25 | 32.72 | 142.75 | 213.50 |
| 44 | 5 | 139.71 | 141.19 | 44.93 | 96.56 | 204.79 |
| 45 | 5 | 138.46 | 145.41 | 45.08 | 94.54 | 201.27 |
| 46 | 5 | 137.92 | 141.91 | 42.18 | 96.52 | 195.00 |

Total elapsed time covers the trial runner from slot start to verification timing, including setup, submissions and shutdown. The continuation waits for the job to drain and records time before ZIP creation. This is not pure training time. The 635.43 s timeout is elapsed time until failure, never a completed duration. Seed 43 has a different completed arm mix.

![Trial durations](../results/revision11/11_8b/closure_v21c/duration.svg)

## Submission timing

First submission among trials ultimately verified, including interrupted first submissions. The timeout does not have a completed first-submission time.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| All | 24 | 97.74 | 87.83 | 19.29 | 81.88 | 141.52 |
| Recovery | 15 | 99.49 | 87.53 | 22.11 | 81.88 | 141.52 |
| N0 | 5 | 98.16 | 88.36 | 18.16 | 86.19 | 128.78 |
| N2 | 4 | 90.65 | 88.20 | 7.06 | 85.50 | 100.72 |
| C3 | 5 | 128.76 | 124.06 | 9.24 | 119.63 | 141.52 |
| C9 | 5 | 84.20 | 84.14 | 2.44 | 81.88 | 88.13 |
| C10 | 5 | 85.51 | 85.27 | 3.46 | 82.22 | 90.25 |

Second submission among recoveries, including all remaining training.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| Recovery | 15 | 66.78 | 64.36 | 15.98 | 48.53 | 101.11 |
| C3 | 5 | 73.89 | 66.59 | 15.41 | 64.36 | 101.11 |
| C9 | 5 | 71.41 | 64.22 | 15.53 | 62.81 | 99.08 |
| C10 | 5 | 55.03 | 49.86 | 12.35 | 48.53 | 77.08 |

## Event-based recovery

The elapsed interval from the observer recording exit 86 to the first RECOVERY_COMPLETED event includes any wait for the original submission, runner resubmission and the first new durable checkpoint. C3 and C9 next complete round 2. C10 next completes round 3. This is a proxy for time to renewed durable progress. Failure onset, exit detection delay and pure restore time are not separately identified. Monotonic clocks share one Windows host. Recovery timing is a descriptive post hoc calculation.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| Recovery | 15 | 76.89 | 63.61 | 22.28 | 58.45 | 124.42 |
| C3 | 5 | 106.28 | 100.88 | 10.40 | 100.11 | 124.42 |
| C9 | 5 | 61.30 | 61.47 | 1.85 | 58.45 | 63.61 |
| C10 | 5 | 63.09 | 62.70 | 2.21 | 61.02 | 66.28 |

Replacement RECOVERY_STARTED to RECOVERY_COMPLETED, a shorter interval that excludes the pre-restart wait.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| Recovery | 15 | 8.64 | 7.44 | 2.09 | 7.03 | 13.50 |
| C3 | 5 | 9.66 | 9.81 | 2.55 | 7.33 | 13.50 |
| C9 | 5 | 8.05 | 7.33 | 1.75 | 7.09 | 11.17 |
| C10 | 5 | 8.20 | 7.44 | 1.92 | 7.03 | 11.63 |

![Durable progression](../results/revision11/11_8b/closure_v21c/progression.svg)

## Matched total-time differences

Subtract the second arm from the first using only complete same-seed pairs. Negative means the first was faster. Seeds 42, 44, 45 and 46 supply four pairs for each contrast. Seed 43 supplies none. Its three recoveries remain valid against N0 for model correctness. There are 12 available crash-to-control differences sharing four controls. They are not 12 independent baselines.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| N2-N0 | 4 | -0.01 | 0.03 | 1.95 | -2.40 | 2.29 |
| C3-N2 | 4 | 113.10 | 106.33 | 19.50 | 98.01 | 141.75 |
| C9-N2 | 4 | 68.64 | 61.91 | 15.93 | 58.34 | 92.39 |
| C10-N2 | 4 | 52.47 | 47.89 | 13.35 | 42.34 | 71.77 |

Original V2.1 only, seed 42. The sample SD is undefined.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| N2-N0 | 1 | -2.40 | -2.40 | NA | -2.40 | -2.40 |
| C3-N2 | 1 | 141.75 | 141.75 | NA | 141.75 | 141.75 |
| C9-N2 | 1 | 92.39 | 92.39 | NA | 92.39 | 92.39 |
| C10-N2 | 1 | 71.77 | 71.77 | NA | 71.77 | 71.77 |

Continuation B.1 only, seeds 44–46.

| Group | n | Mean | Median | Sample SD | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| N2-N0 | 3 | 0.79 | 0.47 | 1.37 | -0.40 | 2.29 |
| C3-N2 | 3 | 103.56 | 105.94 | 4.82 | 98.01 | 106.73 |
| C9-N2 | 3 | 60.72 | 61.63 | 2.08 | 58.34 | 62.19 |
| C10-N2 | 3 | 46.04 | 44.91 | 4.37 | 42.34 | 50.87 |

The near-zero pooled N2 minus N0 difference masks a sign change across orchestration periods. A timeout is excluded from these conditional times. Neither equal cost nor speedup follows. V2.1B.1 introduced process ownership and evidence finalization checks. Seed, case mix, execution order and instrumentation cannot be disentangled.

![Paired elapsed differences](../results/revision11/11_8b/closure_v21c/paired.svg)

Full precision appears in statistics.csv and statistics.json. See pairs.csv for all four missing comparisons, and trials.csv and recoveries.csv for the actual denominator, execution identities and process transitions.
