# Prompt 9.8E: frozen independent-seed native protocol

This design was fixed **before opening any 9.8E evaluation outcome**. The machine-readable [protocol](../results/experiments/native_validation/native-matched-9.8e/protocol.json) defines 40 scheduled trials: five independent seed blocks (101–105), two scenarios and four treatments. Seeds 42 and 52 were used for development and calibration and are excluded. Seeds 101–103 were reserved but unopened in 9.8C; 104–105 are added here before execution. One failed attempt stays in the denominator and is never silently replaced. The study is exploratory; five blocks do not establish population-level superiority.

## Fixed treatments and exposure

| Arm | Failure advice | Local training | Shared encoder |
| --- | --- | --- | --- |
| A standard | Ordinary randomized Raft timeout | None | None |
| B witness | Positive-witness rule, no ML | None | None |
| C local | Existing ready/fresh classifier and planner | Existing local online updates | None |
| D dual | Same classifier/planner as C | Same local update budget as C | Existing Raft-committed aggregation |

All arms receive **60 cycles of the same type of real UDP network preconditioning** before Flower starts. Standard and witness execute the network exposure while their learning remains disabled; local and dual can train from observable delayed labels. The existing warm-up performs an extra final follower restart only when an encoder version exists; this protocol explicitly performs that restart **for every arm** to avoid a dual-only freshness/reset difference. The order of outages/restarts within the cycle is seeded, but current-leader targeting means actual packet histories can diverge by policy. Warm-up duration, local updates, CPU and UDP bytes will be reported separately from the measured fault phase. Total system cost includes warm-up. No arm receives hidden fault labels. C and D share the same learning-cycle budget, initialization, application seed, synthetic non-IID client partitions and held-out test split; actual resolved-label counts may differ because protocol behavior changes observations.

The project `.venv` is mandatory for every trial. The global Python installation caused intermittent pre-fault Flower failures in 9.8D and 9.8D.1 and must not be mixed into paired timing. Each trial uses five independent local Raft peer processes, five Flower clients, two logical training rounds, the existing 90/30/30 disjoint train/validation/test samples per client, and application seed `peer seed + 10000`. The current code and dependency hashes will be recorded before execution and in every trial provenance file. No model, threshold, calibration, freshness, Raft voting or retry rule will be tuned on seeds 101–105.

## Faults and order

Directional case: after the first resumed Flower round, the controller selects the current valid leader and the first follower and drops leader→follower Raft UDP traffic for **300 ms**. The leader process remains alive. An observed `emulated_drop` with the scheduled fault ID is required; a marker alone is invalid. This is a complete one-way UDP drop, not delay, jitter, fractional loss or Flower TCP loss. No extra preparatory outage is inserted.

Crash case: after the first resumed Flower round commits, the controller stops the current leader process, waits for a higher-term successor, then restarts the old process and checks retained committed state. This is a process failure, not a network partition or autonomous Flower ServerApp transfer. Its PID, nonzero exit, successor and higher term are required. The runner explicitly resubmits Flower after the fault; the shared local SQLite store remains available.

The protocol JSON fixes the five treatment orders. Each arm occupies each order position in the first four seed blocks; seed 105 repeats the first order. Scenario order alternates across blocks. Trials run sequentially to reduce host contention and port interference. Each is given one 600-second process budget and its own immutable attempt directory. A failed Flower startup, no delivered drop, missing witness, no installed timer, timeout, failed verifier or incomplete block remains visible with the correct status. There is no seed, duration or order search after results are seen.

## Outcomes and validity

Per trial, record the exact command, versions, source hashes, host, UTC start/end, run path and process exit. Record fault ID and delivered drop count or leader PID/exit, observer readiness/freshness/model age, actual witness replies, prediction probabilities and entropy, fallback reasons, proposed/installed timeout, timer epoch, election and leader events, label counts, encoder installs, and final term/prefix. Keep these distinct: observed evidence → eligible decision → proposed advice → installed timer → actual election/recovery. An installed timer does not by itself prove it prevented an election.

Use controller timestamps for fault start and successor observation on this single host. The first sampled status showing a committed round-two manifest is a **sampled upper bound**, not the exact commit timestamp. Report fault-to-successor separately from fault-to-manifest and Flower round completion. For the directional case, an election while the original leader remains alive is a live-leader handover; it is not automatically evidence that a particular policy caused it. Counts, eligibility and failures use **all scheduled trials** as denominators. Do not discard runs with no ML action or no witness.

Verify each completed Flower trial using the existing independent `verify_loopback_recovery` and `verify_native_learning` checks: two logical rounds, five unique clients each, no duplicate applied receipt, valid checkpoint payload and committed Raft manifest, equal committed prefixes, and same-seed healthy/resumed model digest and held-out test accuracy. Treat a healthy pre-fault failure separately from a delivered-fault outcome. Standard must have no ML training/inference; witness must have no ML inference/training; local must install no shared encoder; dual's installed versions must be committed and replayable. Any failed safety or model integrity check invalidates the recovery claim and remains recorded.

Sampled Raft UDP payload counters and peer CPU are reported by message category. They are not exact total network bytes or comparable deployment cost without accounting for differing run lengths; Flower TCP, peak memory and energy are unavailable from the current instrumentation and will be reported as missing. No compression savings or ML accuracy benefit will be inferred from these counters.

## Analysis and decision rule

For each seed and scenario, compare D–A, D–B, D–C and C–B only when both trial outcomes are observed; report missing pairs and both underlying failures. Report per-seed differences, median and range, with a descriptive interval if defensible. The number of independent seed blocks, not individual packets or client updates, is the replication count. Completion and intervention rates always use the full five-seed denominator. A negative or zero effect is valid. Review whether operational advice occurs often enough to test the original collaborative hypothesis. If it does not, recommend a research reframing rather than altering thresholds and rerunning these seeds.

This protocol is limited to single-host sockets, actual local processes and shared local storage. It does not validate physical multi-machine durability or autonomous Flower restart. The original 9.8D.1 [readiness report](NATIVE_INTERVENTION_READINESS_GATE.md) and its failed attempts remain part of the evidence history.
