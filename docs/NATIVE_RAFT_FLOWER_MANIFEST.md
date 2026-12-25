# Native Raft–Flower manifest recovery

## Reused boundary and ownership

The simulator's src/fl/update_receipts.py distinguishes a proposed update from an applied committed update. Its application state is reconstructed from the committed prefix. Native UDP peers already provide DurableRaftNode.propose and atomically persist log/commit state. The new opt-in ingress calls the existing propose method on the peer's clock and observes persisted commits. It does not change vote rules, replication, encoders, alarm policy, or timers. The native Flower ServerApp still owns training execution and FedAvg. A Raft election authorizes log writes; it does not launch Flower or move aggregation to the elected peer.

## Authority and transaction boundaries

1. Existing native fit validation checks session, logical round, model base, finite parameters and stable contributor ID. The term-view gate selects the accepted set before staging. Clients are ordered by logical identity. Duplicate identical updates are collapsed, and incompatible or conflicting updates are rejected.
2. The existing SQLite checkpoint database atomically stages full payloads and an immutable manifest for each session/round. The manifest contains session, logical round, base-model digest, aggregation rule, ordered client and contribution IDs, sample counts and update digests. The payloads remain on the local disk independently of all Raft and Flower processes. Only metadata enters Raft. This is a trusted single-host design. Loss of the laptop or its storage is outside the guarantee.
3. Flower publishes an immutable request through the run-local filesystem. Only a Raft leader proposes it. Peers poll the same run directory without adding a network protocol. A proposal is not a commitment. The ServerApp waits for the exact manifest within a persisted committed prefix. The leader can append the same inherited manifest in its current term to let it commit; the log can then contain repeat entries for a single logical operation. A conflicting manifest does not replace an inherited or committed one. Only the next round per session is eligible.
4. Flower verifies and deterministically computes FedAvg from the staged set; the computed model is tentative until the manifest commits. After commitment the existing SQLite transaction writes both the completed receipt journal and final checkpoint. With no quorum the checkpoint cannot advance. Restart reuses the staged set even if Flower supplies different retry results and a new leader exists. Missing or incompatible staged data prevents progress. The new startup verifier checks that the last checkpoint model and receipt set agree with both the staged payload and Raft authority.
5. Current deployment boundaries are one trusted writer per experiment, shared local disk, loopback-only nodes, and snapshots disabled on the manifest path. Cluster/run directories must be isolated. A crashed ServerApp is relaunched explicitly by the runner. This does not claim storage replication across hosts, Byzantine resilience, or automatic Flower supervision.

## Reproduction

Use the existing Flower-enabled virtual environment from the repository. Run python run_loopback_flower_resume.py --raft-manifests --kill-during-checkpoint for the native checkpoint crash. Run python run_loopback_flower_resume.py --raft-manifests --raft-faults --verify-missing-payload --port 19100 for leader and temporary quorum failures. Ports are bound to loopback; use unused ports. Fault markers and per-run databases are retained under work. Run python -m pytest -q for contribution deduplication, incompatible bases, one current-term manifest copy, withholding checkpoint completion before commit, missing payload rejection, and startup journal verification.

## Completed initial evidence

The native checkpoint-crash run work/loopback-b1702e0a completed both rounds with five contributions each and exact matched receipt payloads and model digests. It killed the native ServerApp during the last SQLite transaction after Raft commitment; only the previous checkpoint survived rollback. The native leader-fault run work/loopback-f86d533d also completed two rounds and matched the uninterrupted model exactly. It withheld the round-2 request until quorum was unavailable, observed no commitment, restored quorum, observed the manifest committed at index 3 in term 14, then killed the successor before the model checkpoint. The next successor was observed 1.047 s after the commit marker (including controller overhead); the commit marker came 3.218 s after fault injection, including the deliberate two-second outage. A new Flower ServerApp recovered and verified the full five-contribution set. Both control and recovery finished at 99.7778% distributed evaluation accuracy. These are actual local UDP/Flower processes, and the quorum loss was induced by stopping peers rather than packet filtering.

## Frozen native reference and measured results

The native reference uses --raft-manifests with the existing incremental UDP runtime. The simulator retains its separate adaptive reference. All three encoder implementations remain available. The native tests exercise Flower application recovery with one workload, not an encoder comparison.

Four matched runs used five local Raft processes, five Flower SuperNodes and one SuperLink. Each completed two rounds with five distinct contributors per round. All five persistent committed prefixes agreed within each run. Recomputing FedAvg from staged tensors reproduced the checkpoint and the next round's base. The healthy and recovered checkpoint bytes matched in each case, with SHA-256 135f53fdc586faf0df884309b9959ed2f2efd28c6c1ea49fd0091aeadb0c7da6 and distributed evaluation accuracy 99.7778%. The manifest hashes canonical arrays for the base and includes sample counts in update digests. The checkpoint hashes the serialized archive separately.

| Run | Recovery exercise | Final committed index |
| --- | --- | --- |
| b1702e0a | ServerApp terminated inside the SQLite checkpoint transaction. The incomplete transaction rolled back. | 3 |
| 483a833b | Crash before aggregation. Injected a duplicate at the fit-result boundary and rejected stale, incompatible and conflicting copies. | 3 |
| 48ff33a7 | Lost quorum, stopped the proposing leader, restored quorum, then stopped the successor before checkpoint completion. A separate copy missing committed payloads failed closed. | 4 |
| a64c8498 | Directed UDP outage followed by quorum loss and consecutive leader crashes. | 4 |

In a64c8498 the 1.2 s outage blocked 12 sends from node2 to node1. The receiver logged witness reports that node2 was still heard elsewhere. Across the entire run there were 54 witness replies. The subsequent crash sequence went from node1 to node5 to node3. The controller observed commitment 1.203 s after starting the quorum fault sequence and a second successor 4.609 s after stopping the first successor. Explicit Flower resubmission through completion took 30.984 s. These are separate intervals. The outage affected Raft UDP only. The Observatory shows last reports, which can outlive a stopped process.

Use python verify_loopback_recovery.py work/loopback-a64c8498 for the read-only audit. Reproduce with python run_loopback_flower_resume.py --raft-manifests --raft-faults --scenario docs/loopback_scenario.json --port 19900. The runner checks the recovered model before publishing a successful result. See LOOPBACK_SCENARIO_PROMPT.md for optional AI translation. The offline run used a manually specified JSON file.

## Healthy overhead sample

| Measurement | Local checkpoint | Manifest |
| --- | ---: | ---: |
| Wall seconds | 62.28 | 70.89 |
| Process CPU seconds | 152.17 | 209.67 |
| Peak summed RSS MiB | 2357 | 2371 |
| TCP payload bytes | 1340634 | 1342783 |
| UDP payload bytes | 1363034 | 1541457 |
| SQLite file bytes | 24576 | 40960 |
| Raft state bytes | 385 | 11785 |

One paired observation from results/matched/native_profile.json. Python socket counters approximate payload traffic and can miss native writes and the last sampling interval. RSS includes shared pages. File sizes exclude transient WAL and cumulative write amplification. CPU is summed over processes. The two modes use different aggregation paths, so this pair describes observed costs rather than isolating the cost of consensus. The matched recovery comparisons above use the same manifest mode on both sides.

Verification passed 167 tests with zero warnings and the frontend production build. The largest src module had 249 lines and the longest function spanned 42 lines.
