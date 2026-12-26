# Protocol label quality

The learner uses link failure (0), crash (1) and healthy/slow (2).
Unresolved observations (-1) never reach the optimizer. Direct observations,
witness replies and expiry are processed in time order. The labeler freezes
a copy of the feature vector at suspicion. It assigns the label later.
Only the offline evaluator consults the injected fault ledger.

## Evidence and weight

A newer directly observed boot identifies a restart. Same-boot contact
with an intact log can resolve a link or a mild delay. A delay exceeding
one heartbeat interval and at most 1.5 intervals requires observed jitter
or local scheduling lag. The optional native slow-contact path uses a
same-term, same-boot arrival between 1.1 and 1.5 intervals. Prediction is
recorded before the update even when both occur at the same timestamp.

A witness round is tied to the observer, target, term and request. The
native receiver also checks observer boot and the selected sender. It
uses the witness's reported contact age plus a local round-trip bound
instead of comparing clocks across processes. Positive contact must be
newer than the observer's previous direct contact. The simulator's shared
clock permits comparison of actual receipt times. A reply from another
round, duplicate or expired positive report cannot provide new support.

The earlier weighting divided matching replies by responding peers. The
first positive response could therefore receive weight 1.0. The new
weight applies coverage, evidence age and local scheduling lag to the
agreement and resolution-latency weight. Let C be the fraction of expected
witnesses supporting the same boot, A the oldest matching evidence age
divided by two heartbeat intervals and L the clipped local lag feature.
The adjusted weight is

`0.1 + (old_weight - 0.1) × min(0.85, C) × (1 - 0.5A) × (1 - 0.5L)`.

One of three perfectly fresh positive reports has weight at most 0.40.
The 0.85 cap limits the influence of correlated routes. It is a heuristic
training weight. No independent-path guarantee or calibrated probability
is implied. The optional minimum witness count and confirmation policy
operate separately. The native and new study paths require confirmation.
The legacy expiry rule remains available for historical reproduction.
[Protocol rules](../src/ml/self_labeler.py) ·
[Native timing](../physical_testbed/learning.py)

## Matched held-out label study

Five seeds, 12 scenarios and 438 observed gaps. All four arms use the same
injected schedules. The legacy comparator here uses the corrected message
transport with the old weighting and negative-expiry rule. The guarded
arm uses a 3,000 ms horizon instead of 2,000 ms. Its results combine the
change in confirmation and the extra observation time.

| Label policy | Resolved | Coverage | Disagreements | Disagreement rate | Unresolved |
|---|---:|---:|---:|---:|---:|
| Legacy rules | 418 | 95.43% | 170 | 40.67% | 20 |
| Coverage weighting only | 418 | 95.43% | 170 | 40.67% | 20 |
| Confirmation required | 433 | 98.86% | 150 | 34.64% | 5 |
| Confirmation plus two witnesses | 433 | 98.86% | 150 | 34.64% | 5 |

Rows below are independent truth. Columns are assigned link, crash,
healthy/slow and unresolved. Recall includes unresolved examples.

| Class | Legacy counts | Guarded counts | Guarded precision | Guarded recall |
|---|---|---|---:|---:|
| Link | 107, 20, 0, 20 | 147, 0, 0, 0 | 49.5% | 100% |
| Crash | 0, 45, 0, 0 | 0, 40, 0, 5 | 100% | 88.9% |
| Healthy/slow | 150, 0, 96, 0 | 150, 0, 96, 0 | 100% | 39.0% |

All 20 isolated-leader cases formerly labeled crash resolved as links
after contact returned. The 20 observer-isolation cases also resolved
after contact resumed. All five sustained crash gaps remained unresolved
under confirmation. No gaps were pending at the study horizon. Label
disagreement fell by 6.03 percentage points while five crashes lost a
training label. The guarded median resolution delay was zero at the
pulse sampling resolution, with a 500 ms upper quartile and a 2,400 ms
maximum. The 40 boot-confirmed crashes took 500 or 700 ms.

The remaining 150 disagreements were 130 jitter gaps and 20 latency
gaps. Positive witness evidence establishes that a leader can be heard
elsewhere. It cannot identify whether a slow direct arrival or a broken
path caused the missed deadline. That distinction matters for timing
advice. The two-witness requirement produced identical labels on this
cohort. Weighting alone changed median training weight from 1.000 to
0.712 without changing the labels.
[Raw evidence and matrices](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/label_quality.json)
