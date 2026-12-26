# Simulator correctness and experiment accounting

The simulator now composes overlapping faults, records actual packet
outcomes and isolates random draws. The corrected seed-42 run still missed
all five primary crash examples. The [classifier diagnostics](CLASSIFIER_DIAGNOSTICS.md)
trace those examples and report the full confusion matrices.

This checkpoint covers simulation. The changes leave Raft voting, quorum
commitment, log matching, the classifier architecture, learning rates,
training passes and action thresholds intact. No native dual-loop integration
was attempted. The [data leakage report](DATA_LEAKAGE_REPORT.md) and
[scientific integrity report](SCIENTIFIC_INTEGRITY_REPORT.md) describe earlier
checkpoints. Their measurements retain their original implementation context.

## Fault composition and event order

| Condition | Corrected behavior |
|---|---|
| Interval | Active on `[start, end)`. A zero-width interval has no effect. Reject invalid or past intervals before changing the schedule. |
| Overlapping crashes | Each scheduled crash has a distinct token per affected node. An ending fault releases only its own token. A manual crash also holds the node down until explicitly released. |
| Reboot | Increment the boot ID and invoke the reboot hook once on the transition from down to available. Repeated release of an already available node has no effect. |
| Equal timestamps | Process starts before ends, then ordinary callbacks in stable insertion order. An adjacent outage has no instantaneous reboot. A packet arriving at the start is dropped. A packet arriving exactly at the final recovery can be delivered. |
| Partition or link drop | Any applicable bidirectional block wins. Ending a nested interval leaves the enclosing block active. |
| Directional loss | Apply only to the ordered edge. Use the maximum of the base rate and all active loss rates. A zero-rate overlay cannot cancel a stronger one. |
| Latency | Add active link-delay increments to the sampled nonnegative base latency. Drift overlays replace only named profile fields. The latest active setting for each field wins. Expiration restores the remaining overlay or base. |
| In-flight packet | Link conditions are sampled at transmission. An admitted packet keeps its scheduled arrival. A receiver down at arrival causes a transit drop. A receiver recovered by arrival accepts delivery. Transport delivery does not imply Raft acceptance. |

The earlier crash callback unconditionally rebooted a target at each end.
With intervals 10–100 and 20–200 ms, the node could restart at 100 ms.
The regression now verifies continuous unavailability through 199.99 ms
and a single reboot at 200 ms. An additional adjacent pair checks that
the next boot increment occurs only after both intervals finish.

The earlier drift handler permanently changed the base link. Nested
drift now unwinds independently. The tests also verify a packet sent
before a partition can arrive during it, since the simulator models
link admission at send time. It does not model packet progress along
individual physical hops.

## Packet lifecycle and traffic

`src/core/clock_network.py` appends one `DeliveryRecord` per send attempt.
The previous record wrote the planned arrival as a successful delivery
before the receiving callback ran. A receiver crash during transit could
silently suppress the callback while leaving a successful record.

* **Attempt** is a call to send. A crashed sender produces a rejected
  attempt and no transmitted bytes.
* **Transmitted** means a live sender emitted the message, including a
  message lost to a blocked link, packet loss or an unavailable receiver.
* **Scheduled** means a delivery callback was admitted. Its timestamp is
  `scheduled_at`. A true return from `send` means admission only.
* **Delivered** means the receiver callback ran. Only this outcome has a
  `delivery_at` timestamp. A dropped message has a reason and `dropped_at`.
* **Pending** means the horizon ended before a scheduled outcome. Pending
  messages stay in the ledger.

The checked identities are `attempts = delivered + dropped + pending`
and `scheduled = delivered + transit_drops + pending`. Transmitted is
an overlapping category. Byte meters in the Raft and alternate-path
studies count serialized transmitted payloads plus estimated headers.
The main and alternate channels remain separate. Raft-only bytes subtract
the Raft-only warm-up counter. These are simulator estimates.

## Reproducibility and matching

`src/core/streams.py` uses stable domain keys and NumPy generators. Packet
loss and latency are keyed independently by seed, direction, message
kind, exact virtual send time and within-flow ordinal. Additional traffic
on another edge or of another type leaves the original draws intact.
Changing a loss rate leaves the latency of surviving packets unchanged.
Changing the time, type or ordinal of the packet itself can change its
draw. The implementation does not force two different execution histories
to experience identical packets.

Separate streams cover schedules, link profiles, workload timing, workload
samples, training, election randomization, witness selection and planner
fallback. The matched RQ1 classifier initialization remains seed 42.
The existing per-node RNG injection remains supported. A witness query
cannot consume an election draw.

| Experiment | Schedule semantics |
|---|---|
| RQ1, RQ2, fixed partition and detector studies | Fixed injected intervals. Scenarios and seeds are selected independently of the detector output. |
| RQ3 | Independent training and held-out trace streams. All variants receive the same ordered training rows and evaluation set. |
| RQ5, recovery and recheck replay | The initial elected leader is selected before the treatment. The same target, fault, workload and observation snapshot are paired across arms. |
| Independent Raft–FL, incremental and retry families | Dynamic current-leader targeting. The intervention rule is common, but the actual target or start can change when a policy changes leadership. The raw rows retain the initial leader, injected intervals and election events. |

The dynamic runs are policy comparisons under a shared intervention rule.
Identical seeds alone do not establish identical realized fault trajectories.
Use the stored schedules when interpreting paired differences.

## Evidence and planner state

The heartbeat study previously treated any recent arrival as the current
heartbeat. Witnesses emitted unsolicited reports without matching a
request. The corrected stream identifies each heartbeat by boot and pulse,
rejects reordered older observations and correlates replies to the target
and current pulse. Witness requests go out at pulse +55 ms. The decision
uses replies delivered by +90 ms. Each witness counts once. A report of an
older heartbeat is a reply without current positive evidence.

Simulated Raft requests carry a probe ID. The observer validates the
request, intended witness, target, term, local boot, response age and
reported contact time. A duplicate, stale, unsolicited or future report
cannot refresh that round. Negative evidence must be recent at expiration.
The alternate path also rejects a response from a previous request or
closed gap. These changes do not supply a hidden crash flag to the model.

The planner previously reused its last timeout on generic timer resets.
Those resets now sample a fresh safety-bounded fallback. An explicit
decision still installs a scoped advisory timer. A pending witness
deadline checks the current term, role, leader, last contact, timer epoch,
decision identity, request and available model/evidence versions. A
superseded callback cannot install another timer. Version changes require
the caller to expose the corresponding version identity. This is a
simulation guard, not a native version-distribution mechanism.

## Metric audit

* The scoring ledger uses the affected leader and directed observation
  path at heartbeat send time. Crash takes precedence over a simultaneous
  link outage. An independent schedule walk verifies every pulse in the
  diagnostic runs. Each resolved or pending gap is joined by its exact
  observation timestamp. Later faults and evidence do not relabel onset.
* Resolved, unresolved and pending gaps have separate counts and supports.
  Label noise uses resolved gaps. All-gap prediction scores retain
  unresolved examples. Planner abstentions are reported independently.
* Detector arrays must align. False episode rates use non-crash exposure
  in sampled milliseconds. A rate with zero exposure is unavailable.
  The duration total includes censored samples. Completed duration means
  use only closed episodes. An alarm already active at crash onset is
  counted separately. The sustained detection delay includes the 90 ms
  decision offset. Recovery means are conditional on the number recovered.
* One candidate-term vote request group is one election start. Link-window
  totals use starts inside the injected interval. A replacement leader
  requires a different leader term during that interval. A buffer release
  is a separate event. A late successor cannot be counted as a recovery
  before restart. Dynamic trials record the actual leader transition time
  rather than inferring election from a later inspection.
* A continuous outage of one target counts as one crash episode even when
  multiple intervals overlap. Different targets remain distinct. The
  permanent-crash denominator is hits plus misses. The paired completion
  comparison requires all scheduled observations for both arms.
* Work-ready time anchors RQ5 stall. A completed round must match the
  uninterrupted digest. Incomplete trials are retained. Duplicate
  contributions applied are distinct from retries rejected.

## Seed-42 comparison

The [Prompt 2 results](../results/rq/6a61315ea5794a2f9c92a36b6b785f10/rq_summary.md)
and [corrected run](../results/rq/13aab7fb4c25428ab81c27e0a65a8541/rq_summary.md)
use the same top-level seed and experimental settings. The new independent
streams change realized schedules and packet outcomes. These are two
implementation checkpoints, not a controlled estimate of the effect of
one fix.

| Metric | Prompt 2 | Corrected |
|---|---:|---:|
| RQ1 protocol macro-F1 | 0.115226 | 0.202796 |
| RQ1 oracle reference macro-F1 | 0.573024 | 0.570346 |
| Label errors / resolved gaps | 24/67 | 27/57 |
| RQ1 crash predictions correct | 0/5 | 0/5 |
| RQ2 online mean recovery, samples among recovered cases | 37.111111 | 38.5 |
| RQ2 online recovered cases | 9/12 | 10/12 |
| RQ2 online missed sustained crashes | 1 | 0 |
| RQ2 online false suspicions per non-crash hour | 452.830189 | 452.830189 |
| RQ3 distinct crashes in test set | 11 | 4 |
| RQ3 full dual-loop fresh-head macro-F1 | 0.085048 | 0.130740 |
| RQ4 synthetic final test accuracy | 1.000 | 1.000 |
| RQ5 fixed crash stall, simulated ms | 146.375 | 101.375 |
| RQ5 gated crash stall, simulated ms | 110.375 | 70.875 |
| RQ5 fixed link-window leader changes | 6 | 4 |
| RQ5 gated link-window leader changes | 0 | 6 |

All 16 trials per RQ5 arm completed with matching model digests and zero
duplicate contributions. The gated arm identified six of eight crashes
and two of eight links. It made the same decisions for corresponding
link and crash traces in these blocks. Faster mean stall coincided with
more link-related elections. The four distinct RQ3 crashes supplied 20
correlated peer predictions. All arms caught those predictions, which
provides little evidence of generalization.

## Affected evidence and limitations

Recompute the RQ1–3 classifier, transfer, label-quality and detector
tables, repeated RQ statistics, contribution and calibration studies,
compact encoder studies, independent alarms, partition, alternate-probe,
rare-crash, fusion and recheck comparisons. Recompute RQ5 and all
simulated recovery, FL continuity, election, retry, incremental replication,
encoder traffic and factorial comparisons from fresh raw trials. Studies
combining simulated decisions with actual local socket measurements also
need fresh control-side results. The workload-only RQ4 test has separate
data and timing. Historical physical measurements remain historical.

The earlier full-log failure for seed 480114 no longer reproduced under
the new packet streams. The regression keeps the seed replay and injects
the causal out-of-order snapshots directly. The legacy follower truncates
the newer suffix, while incremental replication preserves it. This does
not certify legacy safety or erase the historical conflict. The
[dynamic smoke](../results/experiments/matched/9fcc984948e64be38c255a96e6abe5fe/simulator_dynamic_smoke.json)
retains all six runs on this seed, including both replication paths under
three fault rules. All six completed three rounds. This is a smoke check,
not a replacement for the full factorial study.

The former full-log comparison, earlier manuscript, prior dashboard
exports and slides must remain dated evidence. The old variant ranking,
traffic savings and failover totals cannot be carried forward to the new
network. No parameter tuning or model adjustment was performed.

## Verification

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | 201 passed in 43.82 s, zero warnings |
| `.\.venv\Scripts\python.exe run_evaluation.py --seed 42` | Five RQs in 11.85 s. All four artifact checksums and source hashes verified |
| `.\.venv\Scripts\python.exe run_matched_study.py --seeds 2` | Completed both seed cohorts and the separate 30-seed partition study. Both monitors missed five of 30 short restarts |
| `.\.venv\Scripts\python.exe run_recovery_replay.py --classifier --start-seed 100 --seeds 2` | Eight completions per policy, four correct actions per policy |

The new simulator test module adds 22 cases. The suite preserved direct
regression coverage of delayed snapshots, receipt safety and vote rules.
The first full run exposed the outdated seed-specific legacy failure
expectation. After replacing that expectation with the explicit causal
trace, the final suite passed. Python line counts and an AST walk checked
41 source modules. The largest has 249 lines, and the longest function
has 44 lines. PowerShell lacks `wc`. No new dependency was installed.
