# Bounded recovery analysis

In the matched witness arm, a follower opens at most one probe round per gap after 80 ms of direct leader silence. It considers the response at the scheduled 40 ms callback. The observer verifies the term, the leader and its last direct contact, probe identity, expected sender, and observer and known target boot identities. Both request age and reported simulated contact age must be within two heartbeat intervals (80 ms). A positive contact must postdate the follower's prior direct contact. The native adapter uses request elapsed time plus remote contact age as a conservative bound because remote monotonic clocks have different origins.

The witness policy requires at least one fresh same-incarnation observation. It may delay the follower deadline to **last direct contact + 375 ms**. Repeating the same calculation cannot move that absolute deadline, and less than 1 ms remaining makes the advice expire. Against a standard timer anchored at the same contact and drawn from 150–300 ms, the extra wait is at most **225 ms for that gap**. A newly accepted leader heartbeat starts a new interval. Reachability by itself says nothing about leadership or commitment quorum. Silence, stale evidence and ambiguous evidence do not authorize an extension. The native ML adapter is separate and uses the deadline returned by its configured planner, rather than inheriting the benchmark's 375 ms constant.

| Property | Verification | Status |
| --- | --- | --- |
| Request, sender, term, boot and freshness | Simulator correlation/cache tests and native wrong-round and future-term tests | PASS for tested envelopes |
| Duplicate replies do not inflate evidence | Replies consume the expected sender slot | PASS for tested duplicates |
| Delayed evidence cannot push the same deadline out | Duplicate-attempt and expiry regression for the benchmark monitor | PASS for one observed gap |
| Stale or ambiguous evidence falls back | Simulator crash/partition ambiguity test, native unresolved-silence regression | PASS in tested cases |
| Witness collection is bounded | Single callback and finite expiry, no blocking on replies | PASS for the reference |
| Crash, isolation, asymmetric loss, overlap and checkpoint interruption | Matched pilot below and simulator fault scheduling regressions | PARTIAL for arbitrary patterns and durations |
| Multiple observers and eventual recovery | Five-voter pilot; Raft chaos and concurrent replacement tests | PARTIAL, no general termination result |

## Matched pilot

Two seeds (10940–10941), five voters, five scenarios, two policies. Each case used the same fault schedule and model reference across policies.

| Measure across ten trials per arm | Standard | Witness |
| --- | ---: | ---: |
| Completed trials with matching prefixes and exact reference model | 10 | 10 |
| Election starts | 17 | 11 |
| Leader changes without crash, as classified by the benchmark | 2 | 2 |
| Duplicate model applications | 0 | 0 |
| Estimated transmitted bytes | 2,400,499 | 2,524,594 |

Witness advice changed the timer only in the two asymmetric cases. Their recovery values were 243.00 → 243.00 ms and 475.23 → 247.37 ms. The remaining eight paired recovery values were unchanged. Total traffic rose by about 5.2%, so the pilot does not support a traffic-savings claim. Recovery is the benchmark's scenario-to-workload recovery measure, not a standalone election-latency bound. [Raw trials](../results/experiments/baseline_benchmark/c6c09eee33e24968beac96dd3e76ef24/trials.jsonl)

Eventual failover requires a surviving, communicating majority, workers that continue scheduling, and a period where transport and election timing allow a candidate to gather votes. A total partition, sustained packet loss, repeated split elections or loss of majority rules out a universal recovery deadline. Neither 375 ms nor a completed pilot establishes liveness in an asynchronous network.
