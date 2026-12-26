# Matched failure-recovery benchmark

Run `python run_baseline_benchmark.py` from the repository root.
Use `--methods`, `--cases`, `--start-seed`, `--seeds` and `--threshold`
to run a declared subset or a fresh cohort. Each invocation writes a new
directory, appends every trial outcome and records source hashes, configuration
and artifact checksums. The pilot used five seed blocks, 11 fault scenarios
and 19 methods. The development smoke used seed 9010. Pilot seeds were
9200–9204. Training used 8100–8124 and validation used 8300–8304.
The five separate classification seeds were 146000–146004. Thresholds
were fixed at 0.60 and no method received pilot-driven tuning.

Every recovery arm uses the same five-voter incremental Raft, 16-entry
AppendEntries limit, inherited-suffix commitment barrier, 40 ms heartbeats,
and 150–300 ms randomized standard timing. Methods share the initial
leader, fixed fault schedule, link random streams, application workload
and 2,200 ms observation window. Packet trajectories can diverge after
different actions. Each follower makes decisions from local evidence.
The oracle gets injected training labels on the same resolved examples and
has the same operational guard as other ML methods.

| Method | Implementation and scope |
|---|---|
| Standard | Existing Raft timing and incremental replication. Fixed membership and simulated transport. [Raft paper](https://files.usenix.org/s3fs-public/cdn/atc14-paper-ongaro.pdf) |
| Adaptive RTT | Matched ping and pong yield a 20-sample RTT window. Timeout is heartbeat interval plus twice mean RTT plus four standard deviations, clamped to 150–375 ms. |
| Phi accrual | Reuses the normal-tail detector with Φ threshold 3, converted to a bounded Raft timeout on a 5 ms grid. [Phi accrual paper](https://files-cdn.cnblogs.com/files/yuhan-TB/ThePhiAccrualFailureDetector.pdf) |
| Lifeguard-inspired | Reuses the local-lag multiplier and witness refutation in follower timing. This adapter omits SWIM membership gossip, suspicion dissemination and the published health counter. [Lifeguard](https://arxiv.org/abs/1707.00788) |
| Witness and evidence guard | The witness arm requires one fresh same-boot contact. The guarded arm requires two and agreement among received replies. |
| Local and shared learning | Same NumPy architecture and ordered protocol observations. Fixed-rate sharing disables drift acceleration. Replay variants count extra optimizer steps separately. |
| Workload and buffer ablations | Local remaining work can shorten a link extension. The buffer can defer a send while a coordinator is unavailable. Client-generated contributions remain durable in the simulator across all policies. |
| Shared encoder controls | Original, lossless and int16 exchange identical report types through a separate incremental Raft training phase. The trained models then run under the same advice rule. |

The fault catalog covers a crash, temporary isolation, partial link loss,
asymmetry, delay, follower receive slowdown, overlap, heterogeneous peer
conditions, changing link conditions, aggregation interruption and an
interrupted checkpoint. Every trial records the actual application stage
at injection. Checkpoint duration is a virtual 80 ms. The application
runs one actual NumPy or SDK-backed FedAvg round on synthetic non-IID data.
A separate held-out shard supplies accuracy. Checkpoint timing is simulated.
The prior Windows worker block still limits native Flower claims.

Recovery latency runs from first fault onset to the first verified model
checkpoint. FL round time runs from first client release to completion.
Elections count distinct candidate-term vote attempts. Unnecessary handovers
count observed replacements of the original leader during the declared
non-crash fault interval. This is an attribution rule for the benchmark.
It does not prove the original leader could complete the round during a
partition. Committed-prefix agreement compares every shared position.
A completed round must match the uninterrupted FedAvg digest.

Communication counts transmitted JSON payload bytes plus 28 bytes per
datagram. Client submissions and encoder traffic have separate counters.
Entries carrying encoder versions are attributed to ML within Raft packets.
The remaining replicated FL data is in protocol bytes. Training-network
bytes are reported separately from recovery-network bytes. CPU is measured
per process. Traced memory peaks represent Python allocations for the
first seed, with profiling overhead included in its CPU time. P95 is
reported with at least 20 completions. P99 requires 100. Incomplete and
failed trials remain in denominators.

## Pilot results

Each arm completed all 55 trials. All 1,045 completions matched their
uninterrupted model digests and passed committed-prefix checks. No model
application was duplicated. Every arm averaged 99.87% held-out application
accuracy. This is the result for an easy synthetic workload. The classifier
is evaluated separately on observable failure events.

| Method | Elections | Unnecessary handovers | Median recovery ms | P95 recovery ms | Median round ms | Advice at a gap |
|---|---:|---:|---:|---:|---:|---:|
| Standard Raft | 64 | 7 | 330.41 | 611.01 | 368.55 | — |
| Adaptive RTT | 187 | 12 | 488.98 | 708.03 | 512.98 | — |
| Phi accrual | 187 | 12 | 488.98 | 708.03 | 512.98 | — |
| Lifeguard-inspired | 141 | 2 | 471.82 | 609.49 | 510.03 | 18 |
| Witness | 44 | 5 | 316.30 | 689.25 | 349.09 | 23 |
| Evidence guard | 45 | 5 | 316.30 | 611.01 | 349.09 | 18 |
| Buffer only | 63 | 8 | 330.41 | 611.01 | 369.08 | — |
| Workload only | 71 | 8 | 330.61 | 637.05 | 383.58 | 16 |
| Workload with buffer | 70 | 9 | 337.70 | 637.05 | 388.61 | 16 |
| Local, local replay, fixed-rate sharing, dual, dual replay, oracle, original or int16 | 64 each | 7 each | 330.41 | 611.01 | 368.55 | 0 each |
| Dual with workload, full | 63 each | 8 each | 330.41 | 611.01 | 369.08 | 0 each |

RTT and phi had identical observed election and completion outcomes in
this matrix. Their overhead differed. RTT generated 19.44 MB versus
13.13 MB for phi. The timer-at-heartbeat arms have no separate gap-advice
denominator. All ML arms had zero intervention among the recorded
gap decisions. The aggregate table contains per-class classification
and abstention counts. The separate fixed-population classification
file avoids conditioning on policy-dependent decisions.

Standard Raft used 12.01 MB protocol and 1.26 MB application traffic.
The full system used 12.50 MB protocol and 1.04 MB application traffic.
These totals exclude its separate encoder training phase. Standard and
full recovery CPU totals were 6.42 and 6.61 seconds on this host.
The focused traced-memory run covered crash and slowdown for one seed.
Peak Python allocations were 776,532 bytes for standard, 809,927 for
witness and 894,838 for full. These peaks include workload, event ledger
and simulator allocations. They are not process RSS or production overhead.

Each arm performed 275 client fits. There were no repeated fits or
uncommitted trained contributions at the horizon. Clients retain their
fit results even when the coordinator stops, so this design cannot
estimate loss of client process memory. Standard Raft attempted 1,642
retransmissions and had seven cancelled checkpoint writes. Full attempted
1,344 retransmissions and had five cancelled writes. All five standard
checkpoint cases had five committed contributions and an in-progress
write when the leader crashed. The five aggregation cases had zero to
two committed contributions. Retry and checkpoint events are in the
trial ledger.

## Verification and artifacts

```powershell
.\.venv\Scripts\python.exe run_baseline_benchmark.py --start-seed 9010 --seeds 1 --cases crash partial checkpoint delay --methods standard adaptive_rtt phi lifeguard witness evidence_guard local full oracle_training_reference dual_int16 --memory
.\.venv\Scripts\python.exe run_baseline_benchmark.py
.\.venv\Scripts\python.exe run_baseline_benchmark.py --memory --seeds 1 --cases crash slowdown --methods standard adaptive_rtt phi lifeguard witness full
.\.venv\Scripts\python.exe -m pytest -q
```

The 40-trial development check and 12-trial focused memory run completed.
The suite passed 224 tests with zero warnings in 35.29 seconds. Python
line counting and AST inspection covered 54 core modules. The largest
module has 249 lines and the longest function has 44 lines. An earlier
matrix exposed a measurement seam where local health read the configured
slowdown before a delayed callback arrived. The corrected detector learns
the delay from dispatch observations. The earlier artifacts remain
available and the results above use the corrected rerun.

[Raw trial ledger](../results/experiments/baseline_benchmark/66ef7795a63b4464a335c6c087a1704e/trials.jsonl) ·
[Configuration](../results/experiments/baseline_benchmark/66ef7795a63b4464a335c6c087a1704e/configuration.json) ·
[Summary and paired seed blocks](../results/experiments/baseline_benchmark/66ef7795a63b4464a335c6c087a1704e/summary.json) ·
[Classification metrics](../results/experiments/baseline_benchmark/66ef7795a63b4464a335c6c087a1704e/classification.json) ·
[Memory profiling](../results/experiments/baseline_benchmark/a7fba2ed92014ca591792eeb56bff1e1/summary.json) ·
[Earlier matrix](../results/experiments/baseline_benchmark/a8a08dbe21524d608a4b2e528df9a855/summary.json)
