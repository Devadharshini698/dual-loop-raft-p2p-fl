# Classifier diagnostics after simulator correction

The corrected protocol MLP missed **all five primary crashes** and all
nine crashes in the extended evaluation. The labeler eventually identified
every one. At the first gap, the planner abstained on every crash. These
are simulated first-gap decisions. Later evidence and operational recovery
have separate measurements.

## Reproduction and scope

Run `.\.venv\Scripts\python.exe run_evaluation.py --seed 42` from the project
root. Use the newly printed run directory. The [corrected observations](../results/rq/13aab7fb4c25428ab81c27e0a65a8541/rq1_4_observations.json)
contain the individual records under `RQ1.diagnostics.gaps`, the additional
cases under `RQ1.extended_diagnostics` and the training counts under
`RQ1.training_census`. Each row includes injection intervals, pulse,
snapshot, replies, resolution and probabilities. Compare with the
[Prompt 2 observations](../results/rq/6a61315ea5794a2f9c92a36b6b785f10/rq1_4_observations.json)
and [pre-correction replay](../results/experiments/simulator_baseline/f15bc400b0014481a4488fc42f9fa737/crash_trace.json).
The replay reproduced the original 67 predictions, labels and ground truths.

RQ1 trains on seeds 0–23 and evaluates seed 1042. The primary cases are
burst, restart, asymmetric loss, observer partition, sustained crash and
jitter. The extension evaluates the same frozen model on all 12 scenarios,
including the primary six. It is an additional diagnostic on the same test
seed. The MLP keeps seed 42, six passes, learning rate 0.06 and existing
confidence weights. The oracle uses independent truth for training only
as an upper-bound reference. Neither model has access to test truth.

The [gap ledger](../src/gap_diagnostics.py) independently scans original
injection intervals at every heartbeat send instant. It checks every frame
against the simulator scoring state and matches each suspicion to its exact
observation timestamp and frozen vector. A target crash takes precedence
over a direct block or positive directional loss. Remaining observations
are healthy/slow. The interval includes its start and excludes its end.
A loss regime is a condition on the directed path, even when an individual
packet survives. Late arrivals do not change the original scoring instant.
Only the scoring code sees this ledger. The [observation path](../src/fault_stream.py)
uses delivered messages and [protocol evidence](../src/ml/self_labeler.py).

## Data distribution and selection

Triples are ordered link, crash, healthy/slow. Counts are unique gap
records before the six training passes. Healthy/slow combines ordinary
operation and timing delays. The population consists of suspicions,
including qualifying late heartbeats, rather than all heartbeat samples.

| Population | Gaps | Independent truth | Protocol labels | Unresolved | Pending |
|---|---:|---|---|---:|---:|
| Prompt 2 training | 1,581 | 326 / 120 / 1,135 | 971 / 120 / 490 | 0 | 0 |
| Corrected training | 1,442 | 329 / 120 / 993 | 940 / 120 / 382 | 0 | 0 |
| Prompt 2 test | 67 | 14 / 5 / 48 | 38 / 5 / 24 | 0 | 0 |
| Corrected primary test | 57 | 14 / 5 / 38 | 41 / 5 / 11 | 0 | 0 |
| Corrected extended test | 84 | 30 / 9 / 45 | 53 / 13 / 14 | 4 | 0 |

All four unresolved gaps were links during observer isolation. The observer
received no witness replies. The extended label coverage was 80/84, or
95.24%. The resolved subset contained 26 links, nine crashes and 45
healthy/slow cases. Excluding unresolved cases removes four of 30 links.
The classifier predicted link for all four, while the planner abstained.
All-gap scoring retains these predictions. Label disagreement uses resolved
cases only. The separate RQ2 seed-42 stream had 84 gaps with truth counts
29 / 9 / 46, four unresolved links and no pending gaps.

| Test | Argmax counts | Planner abstentions by truth | Actions correct / issued |
|---|---|---|---:|
| Corrected primary | 53 / 0 / 4 | 4 / 5 / 16 | 10/32 |
| Corrected extended | 78 / 0 / 6 | 6 / 9 / 18 | 24/51 |

Planner coverage was 32/57 and 51/84 respectively. Abstention means the
existing planner chose fallback when evaluated as ready. A raw argmax
still exists. These diagnostic calls do not count actual elections.
The extended cohort includes the primary one, so their counts cannot be
added. Neither cohort establishes population-level performance.

## Confusion matrices

Rows are the reference class in link, crash, healthy/slow order. Columns
use that same order followed by unresolved or abstained. The last column
is zero for argmax predictions. The third comparison uses only resolved
protocol labels as its reference.

| Comparison | Primary, 57 gaps | Extended, 84 gaps or 80 resolved |
|---|---|---|
| Protocol vs independent truth | `[[14,0,0,0],[0,5,0,0],[27,0,11,0]]` | `[[22,4,0,4],[0,9,0,0],[31,0,14,0]]` |
| MLP vs independent truth | `[[14,0,0,0],[5,0,0,0],[34,0,4,0]]` | `[[30,0,0,0],[9,0,0,0],[39,0,6,0]]` |
| MLP vs protocol labels | `[[41,0,0,0],[5,0,0,0],[7,0,4,0]]` | `[[53,0,0,0],[13,0,0,0],[8,0,6,0]]` |

The original MLP predicted link for all 67 gaps. The corrected model
recognized four healthy/slow cases. Protocol macro-F1 rose from 0.115226
to 0.202796, while oracle macro-F1 moved from 0.573024 to 0.570346.
The oracle also missed all five crashes. Its corrected three-class matrix
was `[[12,0,2],[5,0,0],[1,0,37]]`. The test set changed with the stream
and delivery corrections, so the score difference cannot establish a
classifier improvement.

Primary label disagreement rose from 24/67 to 27/57. Both sets of errors
were healthy/slow gaps labeled link. The extended set had 35 errors in
80 resolved gaps, including four isolated-leader links labeled crash.

## Five missed crash traces

Times are virtual milliseconds. The leader's attempted heartbeat at each
crash onset was rejected because the sender was down. The observer last
heard the leader 90 ms before onset. Three witnesses answered the current
request with previous-pulse observations. None saw the current heartbeat.
The decision at pulse +90 froze the first miss after 19 healthy events.

| Case | Injected interval | Last contact | Suspicion | Boot observed | Resolution |
|---|---|---:|---:|---|---:|
| Restart 1 | [4000,4650) | 3910 | 4090 | 0 → 1 | 4790 |
| Restart 2 | [7000,7650) | 6910 | 7090 | 1 → 2 | 7790 |
| Restart 3 | [10000,10650) | 9910 | 10090 | 2 → 3 | 10790 |
| Restart 4 | [13000,13650) | 12910 | 13090 | 3 → 4 | 13790 |
| Sustained crash | [4000,16100) | 3910 | 4090 | 0, no return observed | 6090 |

Each restart's next heartbeat was sent 50 ms after recovery, arrived
10 ms later and was processed at the decision deadline. The boot change
resolved the label as crash. The sustained outage remained active beyond
the 16,000 ms observation window. All three reachable witnesses continued
to lack current contact at the 2,000 ms horizon. That evidence resolved
the fifth label as crash.

All five first-gap vectors were `[0.5,0,0,0,0.05,0.05,0,0,0,0]`.
The original probabilities were approximately `[0.532088,0.453131,0.014781]`.
The corrected probabilities were `[0.517949,0.468604,0.013447]`.
Link won the argmax. Neither link nor crash reached 0.60, so the planner
fell back. Later boot evidence was unavailable at prediction time.

## Distinguishability and remaining questions

The direct burst at 4000 ms produced three positive replies and a witness
fraction of one. The corrected model assigned link probability 0.973470.
Observer isolation produced zero replies. The crash produced three replies
with zero positive reports. Both produce a zero witness fraction because
the current vector omits reply count. The raw observation distinguishes
these two cases.

A fully isolated leader produced the same three negative reports as a
crash. The regression compares the first 20 outage frames. The observer
cannot establish which cause occurred from that evidence alone. At the
horizon, this ambiguity explains the four false crash labels in the
extended study. The corrected simulator prevents stale and unmatched
replies from entering the decision. It cannot create evidence across a
blocked path.

The remaining investigation should separate three effects.

* Training labels contain 940 links and 120 crashes. Measure the influence
  of class frequency and confidence weights on held-out seeds before
  proposing a learning change.
* Inspect the 27 timing gaps labeled link. A same-boot return after a
  missed deadline can satisfy the link rule during a latency disturbance.
  The independent scoring taxonomy classifies timing disturbances as
  healthy/slow. Document that distinction before revising any label rule.
* Compare first-gap predictions with later decisions on identical histories.
  RQ2 evaluates consecutive samples with online updates. Its zero sustained
  misses cannot establish that RQ1 detected a crash at onset.

These are diagnostic questions. No model changes, balancing, threshold
adjustments or native integration were made.
