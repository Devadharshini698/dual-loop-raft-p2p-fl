# Contribution attribution

The benchmark holds incremental replication constant. It therefore cannot
estimate the benefit of incremental replication itself. The exchange
experiment holds the Raft algorithm, local sequence and learner constant
while switching the encoder wire format. Its measurements cover five
encoder exchanges in a fault-free training cluster, including the
replication of the accepted encoder. Recovery trials start from the
resulting models. They do not incur an encoder exchange inside the
interruption window.

| Encoder format | Payload bytes per committed version | ML traffic across five exchanges | Total training network bytes |
|---|---:|---:|---:|
| Original float64 | 2,496 | 183,544 | 273,793 |
| Lossless | 2,372–2,396 | 175,436 | 265,685 |
| Int16 | 781–785 | 64,732 | 154,981 |

Lossless reduced ML bytes by 4.4% and total training network bytes by
3.0% relative to original. Int16 reduced ML bytes by 64.7% and total
training network bytes by 43.4%. Int16 also changes the weights used
in subsequent training. The three arms returned the same pooled class
predictions and all abstained during recovery. This is evidence for
transport savings under the specified exchange procedure. It gives
limited information about quantization under a different model or
a workload where the classifier changes decisions.

The learning comparisons keep local observations and initialization fixed.
Sharing versus local compares equal optimizer budgets within each replay
setting. The replay contrast adds 89 optimizer updates to the five-peer
training corpus. Balancing and extra computation are both part of that
treatment.

| Training method | Held-out macro-F1 |
|---|---:|
| Local | 0.4461 |
| Shared, fixed local rate | 0.3276 |
| Dual | 0.3536 |
| Local with replay | 0.4563 |
| Dual with replay | 0.3928 |
| Oracle training reference | 0.5104 |

Sharing reduced pooled macro-F1 by 0.0925 without replay and 0.0634
with replay. The earlier calibration cohort found mixed transfer directions.
The two cohorts together support heterogeneity of transfer effects.
Each installation was evaluated on the same peer validation observations
immediately before and after changing its encoder. The trace preserves
per-peer results, checks exact head preservation and records each source
and committed encoder checksum.

Operational contrasts use the same pipeline. Witness versus guard changes
evidence requirements. Guard versus workload changes the link extension.
Workload versus workload plus buffer adds provisional send deferral.
Local versus dual changes representation sharing. Full versus
workload plus buffer adds the learned decision gate and replay. Because
the full system never applied ML advice, its operational behavior here
came from standard Raft timing and the buffer. The buffer uses retained
client updates already available to all arms. The benchmark estimates
send deferral effects within that persistence model.

## Paired decision costs

Each seed contributes one mean across its 11 paired cases. The range
shows the smallest and largest seed-level mean latency difference.
Values are second arm minus first. Negative favors the second arm.

| Contrast | Mean latency change ms | Seed-block range ms | Continuity cost change ms | Bandwidth cost change ms |
|---|---:|---:|---:|---:|
| Standard → witness | −12.85 | −88.7 to +31.8 | −21.94 | −6.70 |
| Witness → evidence guard | −6.10 | −51.4 to +43.1 | −6.10 | −6.67 |
| Witness → full | +17.12 | −25.8 to +97.2 | +30.76 | +17.54 |
| Evidence guard → workload only | +28.70 | +3.3 to +72.0 | +42.33 | +34.83 |
| Workload only → workload with buffer | +7.61 | 0 to +26.5 | +12.16 | +5.01 |
| Workload with buffer → full | −13.09 | −72.0 to +11.5 | −17.63 | −15.63 |

The continuity profile adds 250 ms per unnecessary handover, 100 ms per
lost contribution or repeated fit, and 250 ms per incorrect classifier
action. The bandwidth profile uses 100 ms per handover and adds 1 ms
per KiB of measured trial traffic. Both profiles charge incompletion
twice the horizon. These are sensitivity settings. They exclude one-time
encoder training traffic and have no claim to represent production costs.
The full arm's favorable cost difference against workload with buffer
comes from the gate declining to intervene. Buffer-only matched its
timing and handover totals. None of the three profiles favored full over
the witness heuristic on average. The five independent blocks are too
few for reliable tail or population-level inference.

[Per-peer installation traces](../results/experiments/baseline_benchmark/66ef7795a63b4464a335c6c087a1704e/learning.json) ·
[Cost settings and every seed block](../results/experiments/baseline_benchmark/66ef7795a63b4464a335c6c087a1704e/summary.json)
