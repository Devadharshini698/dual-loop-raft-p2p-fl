# Formal property to implementation traceability

| Property | Model | Implementation | Relevant verification | Scope |
| --- | --- | --- | --- | --- |
| Term and vote discipline | `Elect`, `Deliver`, `TermMonotonic` | `src/core/raft_node.py` `_start_election`, `_on_vote_request`, `_become_follower`; native durable wrapper in `physical_testbed/runtime.py` | `formal/check_raft_safety.py`; `tests/property/`; native term/leader event logs | Bounded model plus tested implementation paths |
| Election quorum and candidate freshness | `Quorums`, `Elect`, `ElectionSafety` | `RaftNode._on_vote_request`, `_on_vote_response` | Property tests; 9.8E native leader replacement evidence | No proof of arbitrary schedules |
| Log matching and majority commit | `LogMatching`, `CommittedPrefix`, `Commit` | `src/core/raft_node.py` append/ACK/commit handlers; `src/core/incremental_replication.py` | Property/integration tests; 9.8E committed-prefix audits | Compaction and storage failure beyond model |
| Crash persistence | `Crash`, `Restart`; Python durable transition check | `physical_testbed/runtime.py`, persistent Raft state | Native restart and checkpoint tests; 9.8E leader-process trials | Disk loss excluded |
| Advisory safety separation | `Advice` changes only `advised`; Python `advisory_only` | `src/fl/planner_gate.py` computes timeout/gate; runtime applies timer advice; `src/core/raft_node.py` retains vote/quorum rules | Planner tests, native decision traces, Python checker | Timing/liveness is empirical, not proven |
| Committed encoder versions | `version`, `Application` abstraction | `src/ml/slow_loop.py`, `physical_testbed/learning.py`, committed Raft entries | Native encoder replay/install audits; 9.8E dual-arm installations | Model does not encode actual NumPy payloads |
| FL contribution integrity | Abstract `receipt` | `flowerapp/dual_loop_flower/` checkpoint, manifest and receipt modules; SQLite transaction | Manifest/receipt tests and 9.8E exact healthy/resumed model audits | Not modeled in full TLA+ or Python state graph |
| Provisional leader | Outside current formal model | `src/fl/planner_gate.py` provisional gate and state | Unit/integration tests | No formal invariant claimed |

ML may affect election timing and provisional buffering. It does not have an implementation interface for changing vote grants, majority size, current-term monotonicity, log matching or commit eligibility. This is supported by source separation and bounded tests, not a complete refinement proof. In the 9.8E measured fault windows, no ML timeout advice was installed; those runs therefore test fallback and recovery more directly than active ML intervention.
