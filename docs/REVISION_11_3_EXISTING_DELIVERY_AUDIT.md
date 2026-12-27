# Revision 11.3: existing delivery path

Starting point: commit `0ca2a614171ca787f1f59772cadcd9801371ebd6` on `revision11/prompt-11-2`; this work is on `revision11/prompt-11-3`. The earlier studies and native code were preserved.

## Simulator path

`Work.prepare` in `src/baselines/benchmark_workload.py` trains a local client once and retains its `fl_update` command. The command contains job/session, logical round, base-model digest, original client, sample count and full parameters. `Work.dispatch` retries the same command every 40 virtual ms over a `MODEL_SYNC` message to the locally known Raft leader. `Trial.deliver` applies actual simulated transport effects before invoking `Work.receive`. The leader's `ReplicatedUpdates.submit` in `src/fl/update_receipts.py` validates shape, finite values, job, round, base and duplicate identity; it proposes a log entry. `ReplicatedUpdates.sync` applies only the committed prefix. FedAvg runs when all distinct clients for the round are committed. `Work.persist` schedules a simulated checkpoint and cancels it if leadership, term or boot changed. The exact reference-model digest is checked after completion.

`WitnessRounds` in `src/core/witnesses.py` correlates request ID, observer boot, term, expected sender, target boot and recent `last_heard`. The witness response is recent evidence of contact, not guaranteed future deliverability. `src/core/clock_network.py` uses deterministic message events and independent packet streams. `benchmark_wire.py` counts transmitted serialized messages, including payload and a fixed 28-byte envelope allowance. Raft's election, log and quorum rules are unchanged.

The new optional path carries the *same* prepared command across two `MODEL_SYNC` hops and returns through the same `ReplicatedUpdates.submit`. An ACK is emitted only after the corresponding command appears in the committed prefix. A lost ACK leaves normal direct retry active. This simulator ACK is part of the matched A–E treatment setup, not a native Flower protocol change.

## Native boundary

The native Flower application is distinct. `flowerapp/dual_loop_flower/server_app.py` gates real Flower aggregation on Raft voter signatures and uses `RoundCheckpoint` (`checkpoint.py`) and receipt/manifest code. `physical_testbed/flower_manifest.py` proposes round manifests through a native Raft leader. Native payload persistence, explicit resubmission and checkpoint restoration have their own documented guarantees. The new `benchmark_relay.py` is **simulator-only**; it is not wired to native UDP processes, Flower SuperNodes, actual sockets or physical-machine storage. Simulator relay results must not be described as native Flower recovery measurements.

## Remaining delivery limits

The simulator uses a single synchronous virtual process and one prepared round. A relay has no cryptographic peer authentication and does not provide durable witness storage. ACK receipt means the client observed a committed identity and digest, not that a real independent host has persisted a Flower model. Follower-local evidence may be stale before the second hop. Native checkpoint durability remains governed by the separate native manifests and SQLite payload assumptions.
