# Revision 11.4: protocol capability audit

Starting point: local commit `6643be4f20800a5be9ac5ec84b2917b3c12b7ea3`. The 11.3 source and evidence were preserved. This revision adds optional simulator variants; neither is enabled by default or installed in the native UDP runtime.

| Capability before 11.4 | Status | Evidence |
|---|---|---|
| Randomized follower election and retries | Present | `src/core/election_timing.py`, `RaftNode._reset_election_timer` |
| Majority vote, per-term vote, log freshness | Present | `RaftNode._on_vote_request`, `_on_vote_response` (now moved unchanged to `consensus_variants.RaftElection`) |
| Term advancement before election | Present | Former `_on_election_timeout` incremented term immediately |
| Pre-election / PreVote | Absent | No previous message type or pre-election state |
| Heartbeat activity tracking | Partial | `peer_heard_map`, witness probes, replication acknowledgements |
| CheckQuorum majority-contact step-down | Absent | Acknowledgements served replication only |
| Leader leases / lease reads | Absent | No read lease is implemented or claimed |
| Higher-term step-down | Present | `RaftNode.receive` |
| Witness timeout extension | Present, advisory | `src/baselines/benchmark_detector.py`; separate from consensus quorum |
| Two-hop alternative contribution delivery | Present | `benchmark_relay.py`; application delivery and receipt path, not Raft election |

The conventional variants target consensus behavior: PreVote prevents a disconnected peer from inflating terms, and CheckQuorum makes an isolated leader relinquish leadership after an observation window. Witness extension adjusts a follower's election timer; witness relay moves an outstanding application contribution via one peer. A faster election cannot itself deliver or commit a previously lost contribution.

## Protocol reference boundary

The baseline follows the concepts in Ongaro and Ousterhout, *In Search of an Understandable Consensus Algorithm* (2014), and the well-known optional PreVote and CheckQuorum extensions in etcd/raft (`https://github.com/etcd-io/raft`). External browser access was unavailable during this revision, so exact behavioral equivalence to a specific etcd release was **not** independently verified. The implemented simulator details and departures are documented in `REVISION_11_4_PREVOTE_CHECKQUORUM.md`.
