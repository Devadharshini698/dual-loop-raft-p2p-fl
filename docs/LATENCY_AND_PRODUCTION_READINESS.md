# Latency and production readiness

This remains a research prototype. It has not passed large-cluster load, soak,
power-loss durability, or security qualification.

## Changes measured locally

`python benchmark_latency.py` writes `results/local_latency.csv` with p50/p95/p99
microseconds. The benchmark compares repeated identical state writes against the
previous unconditional-write behaviour on an empty log. It also measures changed
state writes and classifier inference. It is not a distributed throughput test.
On the development laptop, one run measured median unchanged writes at 2322.55 us
before deduplication and 13.5 us afterwards. Changed writes remained 2234.6 us;
classifier inference was 11.3 us. OS caching and machine load affect these numbers.

State deduplication occurs only after successful fsync and atomic replacement.
Failed writes are retried, and changes to term, vote, boot ID, log or commit index
still write durably. The state file must have one writer; external edits are not
supported. This preserves existing durability behaviour; it does not establish
power-loss durability of directory entries or fix concurrent runtime ownership.
Transport history now retains at most 4096 records per endpoint; it is diagnostic
history, not a durable audit log. The simulator retains its existing behaviour.

## Scaling implications

Consensus latency depends on network RTT to a sufficient quorum, durable storage,
serialization, and queueing. More peers increase leader fan-out; slower links and
disk contention increase tail latency. FL round latency also includes selected
client training, model transfers, aggregation and straggler waiting.

Current full-log replication costs roughly O(N * L) bytes per broadcast for N
voters and log size L. UDP encoding rejects messages above 60000 bytes. The current
implementation therefore cannot support indefinitely growing workloads. Unchanged
state deduplication still serializes the full log and caches an encoded copy.

Use a design with 3 or 5 coordination voters and a separately scalable FL client
population rather than hundreds of Raft voters. This separation is a target
architecture, not a claim that the current one-peer/one-client deployment already
supports independent membership. Keep voters on low-latency reliable links, use
local SSDs, and isolate training CPU work from consensus processing. Measure p99
RTT and storage delay before changing election timeout bounds.

## Remaining production gates

- Incremental log replication, retry/backpressure, snapshots and log compaction.
- Authenticated encrypted transport; source-address checks are not authentication.
- Bounded inbound scheduler queues, evidence rotation, and paginated replay.
- Single-threaded ownership of consensus state and consistent status snapshots.
- Durable-storage recovery and power-loss testing, plus disk-full handling.
- Real Flower coordinator recovery; current SuperLink remains a single service.
- Load sweeps with independent client/voter counts, model sizes and fault schedules.
  Record throughput, p50/p95/p99 commit latency, FL round latency, CPU, RSS, bytes,
  queue depth and error rate. Include sustained runs and overload recovery.

Do not infer production latency from the simulator's virtual time or the local
microbenchmark, and do not relax quorum or durability rules to improve timings.

Reference: https://etcd.io/docs/v3.5/faq/ and
https://etcd.io/docs/v3.1/op-guide/performance/ describe quorum and storage effects.
