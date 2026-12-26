# Failure discrimination root causes

## Saved recovery decisions

The archived comparison has four policies and 120 trials per policy.
The four policies share the same decisions and completion times on the
same 120 inputs. There are 60 link interruptions and 60 crashes. Each
seed repeats the interruption with a ready workload and one still training.
These are 30 seed blocks, not 120 independent network histories.
[Saved trials](../results/recovery_classifier/trials.csv) ·
[Per-class quantiles and fallback counts](../results/experiments/calibration_diagnostics/ff9deb5125b1480c9708ba3c0f661a62/diagnostics.json)

| Actual condition | Decisions | Link advice | Crash advice | Below threshold | Median link probability | Median crash probability | Median entropy |
|---|---:|---:|---:|---:|---:|---:|---:|
| Link | 60 | 24 | 0 | 36 | 0.464 | 0.532 | 0.641 |
| Crash | 60 | 0 | 0 | 60 | 0.409 | 0.586 | 0.641 |

The confidence quartiles for links were 0.586, 0.586 and 0.856. All
three crash quartiles rounded to 0.586. The runner supplied readiness as
true. The saved rows contain no measured training counts. The original
20 ms deadline yielded zero replies on 28 trials per class, one on eight,
two on 16 and three on eight. Link advice occurred only when two or three
replies arrived. None of the crash scores reached 0.60. Entropy never
exceeded 0.75.

The policies differ in witness waiting after a likely-link decision.
Most cases never entered that branch. When positive contact survived the
check, the policies also retained the same link timeout. The old fallback
resampled a timeout and could activate provisional state. The corrected
evidence-aware call preserves the existing timer and buffer on abstention.
[Recovery path](../src/fl/recovery.py)

The saved comparator predates the corrected simulator and the native
learner. Its values cannot serve as a paired baseline for the new study.
A fresh five-seed run of the original recovery entry point produced five
resolved link training examples and zero confirmed crashes. The learner
failed the 15-update and two-crash readiness requirements. All four
policies abstained on all 20 cases each. Each completed 20 rounds, with
eight link-window replacements and a median of 322.57 ms. The separate
calibration study uses a 45 ms probe window and its own training corpus.
[Fresh original-entry replay](../results/experiments/recovery_classifier/07f1103aa8c644ac91bcba50b849bc2d/trials.csv)

## Observable limits

The native learner previously opened a suspicion after a longer silence
than the 1.0–1.5 interval band used to recognize slow contact. A mildly
late heartbeat usually arrived before a suspicion existed. The previous
30-cycle trace therefore contained 67 links, 11 crashes and no healthy/slow
updates. Its 130 planner calls included 119 unready calls, four high-entropy
calls, four ambiguous silences, two changed leadership contexts and one
applied timer. The revised opt-in observation records a mild same-boot,
same-term delay before training. The new native pilot yielded 183 such
labels. These are timing observations, including closely spaced events on
the same link. They do not establish 183 independent failures.
[Native integration](NATIVE_DUAL_LOOP_INTEGRATION.md)

The held-out pulse study recorded the following mean inputs. Intervals,
jitter, loss, missed run and witness fraction are normalized.

| Truth | Mean interval | Interval deviation | Loss | Missed run | Witness fraction |
|---|---:|---:|---:|---:|---:|
| Link | .605 | .227 | .187 | .050 | .501 |
| Crash | .500 | .000 | .050 | .050 | .000 |
| Healthy/slow | .712 | .663 | .282 | .031 | 1.000 |

RTT, RTT jitter, term change, log lag and local lag were constant zero
in the simulated pulse population. Native measurements can populate some
of these slots. Reply count is available in the evidence record but absent
from the ten inputs. A direct burst can leave three positive witnesses.
Observer isolation can leave zero replies. A fully isolated leader can
produce three negative replies, as can a crashed leader. The trained
model assigned the crash class to all 45 crash gaps and to 60 links with
indistinguishable initial vectors. The witness guard declined to act in
these cases. A boot change eventually confirmed 40 restarts at 500 or
700 ms after suspicion. Five sustained outages remained unresolved.

The raw prediction is an estimate. A positive witness establishes observed
reachability, while a missing response establishes only missing evidence.
A verified change of incarnation can identify a restart retrospectively.
No classifier can reliably infer the cause of an identical observation
from the input alone.
[Feature distributions](../results/experiments/calibration_diagnostics/ff9deb5125b1480c9708ba3c0f661a62/diagnostics.json) ·
[Earlier five-crash traces](CLASSIFIER_DIAGNOSTICS.md)
