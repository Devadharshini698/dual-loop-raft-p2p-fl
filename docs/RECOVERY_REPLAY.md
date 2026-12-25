# Does training progress help recovery?

When the coordinator goes silent, a participant can spend time checking with a
witness while it finishes training. Once training is complete, waiting may delay
the next model. This simulation tests whether that difference matters.

## What changes

The current planner still chooses its response from the failure probabilities.
On its likely-link branch, the new policy waits for up to the estimated remaining
training time plus one estimated witness round trip (mean RTT plus three standard
deviations), capped at 120 ms and at the remaining election window. A fresh
direct contact cancels the advisory action. Newer witness evidence of contact
leaves the ordinary link timeout in force. If the check expires without such
evidence, the follower may shorten its timer, subject to its timing floor.
Raft conducts the election. The fixed comparison uses the same mechanism with
a 120 ms witness budget regardless of training progress.

The client retains its contribution for retry. The simulated leader proposes
the client update to Raft. Its application accepts the update from the committed
log. The training-job ID, round number, base-model hash and client ID together
identify one contribution. The key stays the same across terms. A replacement
coordinator can rebuild the partial round and its receipts by reading its
committed prefix. All expected clients must contribute before the round closes.
The experiment uses the simulator's full log and fixed client membership.

## How to reproduce

Run `python run_recovery_replay.py --start-seed 42 --seeds 30` from the project
root. Each seed supplies four traces spanning a transient link interruption, a
coordinator crash, a client ready at suspicion, and a client still training.
Each trace runs under three policies. One acknowledgement is deliberately lost
after its update commits. Application retries run on a 20 ms cadence.
The simulator checks completion every 5 ms and counts leadership changes
over the same 1,560 ms observation window in all policies.

The comparison controls the classifier input using synthetic probability vectors
with deliberate misclassifications. It isolates the recovery decision.
Application delivery time and training readiness are modeled in virtual time.
Raft voting, log replication, client fitting and FedAvg run in code. All policies
use the same receipt protection and clients can retry in all three.

## Results for seeds 42 through 71

All 360 policy runs finished. Every resulting model matched uninterrupted FedAvg
on the same client inputs. Across all 120 traces per policy, the median time from
interruption to a valid model was 292.5 ms for the current gate, 290 ms for the
fixed wait and 285 ms for the work-aware wait. Overall 95th percentiles were
370.25, 370.25 and 370 ms respectively, effectively tied at this timing resolution.

In the 60 traces where training was ready at suspicion, the median fell from
230 ms with the fixed wait to 197.5 ms with the work-aware wait. Across all
traces, spurious handovers rose from 12 to 16. Each policy sent 204 witness
requests and applied zero duplicate contributions. When training was still in
progress, the fixed and work-aware policies had the same median and 95th
percentile. The experiment demonstrates a latency versus handover trade-off
under these synthetic conditions.

The [per-trial data](../results/recovery/trials.csv) records the fault, seed,
training stage, selected wait, completion and retry outcomes. The
[summary](../results/recovery/summary.csv) separates ready and still-training
cases. Percentiles use completed trials only, with completion counts alongside.
