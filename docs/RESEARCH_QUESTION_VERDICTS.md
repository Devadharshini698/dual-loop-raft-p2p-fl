# Final research-question verdicts

All new comparative numbers below derive from the [600-trial raw simulator record](../results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/trials.jsonl) and its [paired seed-block analysis](../results/final10/analysis.json). The [40-trial native record](NATIVE_MATCHED_EVALUATION_RESULTS.md) is interpreted separately.

| Question | Verdict | Evidence and boundary |
| --- | --- | --- |
| RQ1: witness versus standard unnecessary elections | **Partially supported for delay/asymmetric loss only** | Four fewer completed live-leader handovers across 30 seeds; paired mean −0.133 per seed, 95% seed-block interval [−0.267, −0.033]. All difference arose under delay and asymmetric loss while the leader retained quorum paths. Full leader isolation produced equal handovers but those may be availability-preserving, so they are not called unnecessary. This is simulator-specific. |
| RQ2: uncertainty-aware recovery and FL integrity | **Supported within tested scope** | 600/600 simulated workloads completed with equal committed prefixes, exact reference models and zero duplicate applications. The separate native study verified 35/40 single-host attempts; five failed before fault delivery. No host/disk-loss claim. |
| RQ3: local ML value beyond witness | **Not supported in this matrix** | Local made 0/305 advisory actions and had no additional crash recovery benefit; its unnecessary handovers matched standard under delay/asymmetric loss. It had a stronger held-out classifier score than dual, which did not translate into operational action. |
| RQ4: collaborative sharing beyond local | **Not supported in this matrix** | Five pretraining encoder installs, but 0/305 operational actions; dual held-out macro-F1 0.370 versus local 0.439, with identical simulated crash successor timing. Negative transfer is plausible on this cohort. |
| RQ5: safety, abstention, latency and cost | **Partially supported descriptively** | Consensus/model checks passed in 600 trials, while safe abstention dominated ML decisions. Witness saved four handovers; isolation remained difficult. Dual pretraining added 175,436 simulated ML bytes. CPU and simulated bytes do not establish native deployment cost. |

No verdict treats a non-significant or zero observed difference as proof of equivalence. The simulator and native results are separate evidence types, and neither establishes physical-machine behavior or universal correctness.
