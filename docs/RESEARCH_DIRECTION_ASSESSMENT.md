# Research direction assessment

| Research claim | Verdict | Evidence |
|---|---|---|
| Collaborative ML improves failure classification | Contradicted under the tested conditions | Sharing lowered pooled macro-F1 with and without replay. Earlier cohorts showed mixed transfer. |
| Collaborative ML improves recovery | Unsupported | Every classifier abstained. Local and shared policies returned the same outcomes under the same decision and buffering rules. |
| Witness-based recovery is the active source of benefit | Supported within the pilot | Witness advice changed timing and reduced observed election starts and unnecessary handovers. The effect varied across independent seed blocks and cost profiles. |
| Workload-aware timing adds independent value | Unsupported | Its isolated effect did not consistently beat the corresponding evidence guard. |
| ML adds cost without measured operational return | Supported within the pilot | Learned sharing consumed additional messages and CPU in its own training phase. The recovery run supplied no successful ML intervention. The pilot cannot establish a general deployment cost. |
| Encoder compression reduces ML traffic | Supported within the exchange experiment | The byte meter counted the same protocol phases with original, lossless and int16 payloads. Recovery accuracy and traffic require their own accounting. |
| Native Raft plus Flower recovers the latest learning workload | Promising but insufficiently validated | Previous native Raft learning was verified. The integrated Flower worker was blocked on Windows. This benchmark runs in simulation. |

Reposition the paper around uncertainty-aware Raft recovery for interrupted
federated workloads. Retain witness corroboration, safe abstention, and
committed application receipts as the systems contribution. Present learned
failure discrimination and encoder sharing as experimental treatments, with
the observed abstention and negative transfer as results. A follow-up
study should preregister a recovery-cost objective and target observations
that could distinguish link degradation from crash. Avoid treating a
classification score as a proxy for election behavior. The current
pilot does not justify the original superiority hypothesis.

[Baseline evidence](BASELINE_COMPARISON.md) · [Attribution](CONTRIBUTION_ATTRIBUTION.md) ·
[Native validation boundary](NATIVE_DUAL_LOOP_INTEGRATION.md)
