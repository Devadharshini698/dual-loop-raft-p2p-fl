# Prompt 9.8E: research direction decision

The frozen [five-seed native study](NATIVE_MATCHED_EVALUATION_RESULTS.md) supports a **reframe toward uncertainty-aware, consensus-preserving Raft recovery for federated workloads**. Collaborative learning remains an implemented experimental treatment whose operational benefit is unproven in this benchmark. This is option **B** from the predeclared decision rule; no threshold or policy tuning was performed on evaluation seeds.

| Question | Verdict | Evidence |
| --- | --- | --- |
| Native recovery correctness | Supported within single-host scope | 35/40 attempts verified after a separately documented verifier correction; five failed before fault delivery. Verified runs restored exact same-seed model digests and committed prefixes. |
| Treatment isolation | Supported in verified runs | Standard/witness performed no ML training; local installed no shared encoder; dual installed 1,115 committed shared encoders across its verified runs. |
| Model freshness | Limiting | Local and dual were often classifier-ready, but 0 pre-fault peer statuses were fresh in verified runs. |
| Operational ML intervention | Not demonstrated | 0 eligible, proposed or installed ML timer adjustments in measured fault windows. |
| Local ML recovery benefit | Not established | No installed ML advice; paired crash successor time was effectively similar to witness and standard within this small study. |
| Collaborative learning benefit | Not established | Encoders were exchanged and installed, but dual versus local showed no measured decision intervention; five-seed paired median crash successor difference was +0.000647 s. |
| Original superiority hypothesis | Unsupported by current native evidence | The observed safe abstention and native recovery are meaningful, but they do not verify a recovery advantage over simpler methods. |

The architecture's demonstrated contribution is a safety-preserving integration: advisory evidence can abstain without changing Raft voting or quorum rules, while real local Flower processes recover exact committed models after eligible leader replacement. The current evidence also exposes the cost and availability challenge of the ML path. A future study should first establish fresh, eligible fault decisions through an independently designed workload and validation protocol, then test whether the intervention changes recovery outcomes. That is a future research question, not a reason to reinterpret these results as positive.

The study does not establish physical multi-machine fault tolerance, independent checkpoint durability, autonomous Flower ownership transfer, total network savings, or statistical superiority. It keeps all five pre-fault Flower failures visible. No publication claim should imply otherwise.
