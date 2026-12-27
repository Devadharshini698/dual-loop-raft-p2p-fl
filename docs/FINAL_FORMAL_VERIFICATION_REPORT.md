# Final bounded formal verification report

## Executed checks

The project `.venv` ran `formal/check_raft_safety.py` on the existing model: **PASS**, 103,000 distinct abstract states through depth seven in 11.73 s, with no failed invariant. The depth layers were 1, 16, 132, 772, 3,367, 11,202, 28,158 and 59,352. [Machine-readable results](../results/formal9_10/python-bounded.json) include action counts, invariant names, source hash and timing. The model has three fixed voters, terms 0–2, at most two log entries, one captured append message and one abstract FL receipt. Election vote exchange and majority commitment are atomic abstractions. This is bounded exploration, not a proof of every Python execution.

The existing [TLA+ specification](../formal/DualLoopRaft.tla) and [configuration](../formal/DualLoopRaft.cfg) use three nodes, maximum term 2 and maximum log length 2. Their SHA-256 values and the [capability probe](../results/formal9_10/tlc-capability.json) are recorded. **TLC was NOT EXECUTED**: `formal/tla2tools.jar` is absent and `java -version` timed out after eight seconds. No TLA+ syntax validation, state count or invariant result is claimed. On an authorized host with a trusted official TLC installation, run `java -cp formal/tla2tools.jar tlc2.TLC -config formal/DualLoopRaft.cfg formal/DualLoopRaft.tla` and preserve the entire output. Do not describe a partial or timed-out run as exhaustive.

## Property coverage

| Property | TLA+ status | Python checker status | Boundary |
| --- | --- | --- | --- |
| Election safety | Represented by `ElectionSafety`, configured under `Safety`; not run by TLC | Checked | Elections bundle vote grants; arbitrary RPC timing excluded |
| Term monotonicity | Represented by `oldTerm` and `TermMonotonic`; not run | Transition checked | Durable-state faults excluded |
| Voting restrictions | Election guard represented; no standalone TLA+ invariant | One vote per term checked | Request/grant messages abstracted |
| Majority quorum | `Quorums` used in election and commit; not run | Majority election and matching-prefix commit checked | ACK races excluded |
| Log matching | `LogMatching` represented; not run | Checked | Single captured append message |
| Leader completeness | `LeaderCompleteness` represented; not run | Checked for certified earlier-term prefix | Limited log/term bounds |
| Committed prefixes | `CommittedPrefix` represented; not run | Checked across states and transitions | No compaction in abstraction |
| Crash/restart | Actions represented; no standalone TLA+ durability invariant | Durable fields checked on crash/restart | No disk loss or torn write |
| Advisory ML isolation | `Advice` leaves consensus variables unchanged; not run | `advisory_only` checked | Real timer/liveness behavior outside model |
| Provisional leader | Not modeled | Not modeled | Runtime tests and logs only |
| FL application and encoder | Abstract receipt/version invariant represented; not run | Abstract at-most-once and committed version checked | No real tensors, SQLite, Flower or multiple clients |

The abstract model cannot establish the native process, Flower storage or physical-network guarantees. The current verified native evidence is separately described in [the matched study](NATIVE_MATCHED_EVALUATION_RESULTS.md). The TLA+ text has not been checked by TLC, so its correctness verdict is **PARTIAL**; Python bounded verification is **PASS within stated bounds**. Any future TLC counterexample must be preserved and classified before altering the specification.
