# C3 client crash after forwarding

The original trial C3-c3ad3979c8 used work/loopback-282dc301. Its initial Flower CLI PID 50036 advanced the journal from 0 to 1. Recovery PID 24284 advanced it from 1 to 2. Both exited zero. The controller correctly rejected the incomplete trajectory. SQLite staging and the five committed prefixes cover only rounds 1 and 2. Both aggregates reconstructed exactly.

## Failure mechanism

Node1 PID 6648 forwarded round 2 through relay PID 26196. The authority logged reception. The crash marker and Flower's stopped-responding error coincide with a missing ordinary client control. Four clients failed to meet the five-client minimum. On resubmission PID 6432 sent the same token through the relay. The new valid control restored the original contribution to membership.

The initial strategy checked round order in aggregate_fit, after training and client persistence. Flower continued into rounds 3–5 using the last accepted model. All 15 corresponding files were pending. Each retained session was healthy, contributor matched the node directory and logical round matched the file. All stored bases were the round 1 aggregate
`2a516474b9363bfab632330906cf39334aaf6216bea016743e6a10b8c31686e9`.

After recovery, local round 1 produced logical round 2. Recovery-local rounds 2–4 therefore used
`99e2d84843641b78e255bf31dd35cfd179ce6fdb2ea2236f98539d05744aa453`.
The incoming value is inferred from the reconstructed checkpoint, configure_fit and Flower retaining parameters on unsuccessful aggregation. The original logs do not print each incoming tensor digest or every failed worker PID. The base comparison in recovery_study.replay raised before training. Each SuperNode recorded three exceptions. The first resulting empty collection produced no_consensus and the next two were out of order.

[Per-record evidence](../results/revision11/11_8b/c3_original_conflicts.json) retains original IDs, payload digests, attempt metadata and the inferred incoming base. The identity incorporates the base. The faults do not establish that any speculative update was authorized.

## Correction and scope

The study strategy now returns an empty instruction list before sampling clients whenever offset plus Flower round differs from completed_round plus one. Flower can still schedule evaluation. The unchanged predecessor rule in aggregate_fit remains a second check. A replacement ServerApp resumes from checkpoint.load with its original one-resubmission budget. Replay additionally checks the learning rate, local epochs and application seed. Prior files lacking this context fail closed. No automatic supersession is performed. Old speculative journals remain preserved in their original run directory. Use a fresh run for the correction.

The pre-fix dispatch reproducer returned five instructions instead of zero. After correction, four targeted tests passed, including a five-round SQLite exercise with mocked authorization, immutable staged membership, duplicate prevention, wrong-base rejection and legacy scheduling. Seven prior client journal tests passed separately. Native verification requires the independent five-peer evidence checked by verify_c3_recovery.py. The healthy reference c656037b shares application and peer seed 42, standard Raft and the same training workload. It uses N0 delivery and only serves as a model reference.

## Corrected native replay, C3-4329118b71

Ordinary PowerShell executed C3 N2 42 in loopback-19cc49cf. All 13 launch source and protocol hashes matched. The controller exited 0. Node1 PID 27560 sent the relay frame before the C3 marker. Flower reported the client stopped responding. The server received the forwarded token without a matching control and deferred local rounds 3, 4 and 5 at durable round 1. The marker, missing response and different replay PID support the crash observation. A separate OS exit code for this worker was unavailable.

The single runner resubmission advanced 1 to 5, compared with 1 to 2 previously. PID 38588 replayed the original node1 contribution through the same relay route and PID 7048 reconciled its receipt. Both transmissions carried the original token. All 25 journal identities matched one receipt each. Across the five peers the committed prefix contained five authorized positions at indices 0–4 in term 1. All five reconstructed aggregate digests and bases matched healthy N0 run c656037b. Final weight and bias errors were zero. The incompatible submission count fell from 15 to zero.

The recovery submission took 84.641 seconds including four rounds. This duration includes training and evaluation. The runner terminated the relay during cleanup (relay exit 1). This single development run supports C3 recovery with explicit resubmission on one host. General reliability and other crash boundaries remain open.

The focused delivery, journal and C3 suites passed together (37 passed in 14.06s). Run verify_c3_recovery.verify_case with the trial directory to recheck the original local logs. The saved audit SHA-256 is 4611bcbe4e0ea7535d32be3b64ef07ee8c7ef7484db361470ee7d93b12c9d116.
