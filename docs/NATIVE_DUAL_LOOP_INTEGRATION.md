# Native dual-loop learning and Raft integration

## Status

Five independent peer processes exchanged learned encoders over loopback
UDP. The native experiment produced 78 local updates, 11 committed encoder
versions and 55 installations. All five personalized heads survived
installation. Three peers reached readiness. One prediction changed a
follower's election timer. A separate replay reproduced every recorded
prediction, local update and aggregation.

Flower started a SuperLink, five SuperNodes and a ServerApp. Windows
Application Control denied a client worker launch with WinError 4551.
The job stopped at initial parameter acquisition. There were zero completed
Flower rounds. The combined learning and Flower recovery claim remains
unverified. The previous application experiments used a different data path.
[Client worker log](../work/loopback-8c90a3d6/supernode0.log) ·
[ServerApp log](../work/loopback-8c90a3d6/healthy.log)

## Prior evidence and scope

The previous native learner counted unrelated protocol messages as heartbeat
observations, logged scores without applying advice and lacked a learned
encoder exchange. The startup validation fixture published initialized
arrays. It remains an independent transport experiment. The new learned
path accepts only its own versioned commands and rejects the fixture as a
learning input. The application model remains under Flower ServerApp control.
[Prior native validation](NATIVE_VALIDATION.md) ·
[Manifest and checkpoint protocol](NATIVE_RAFT_FLOWER_MANIFEST.md)

The corrected simulator produced protocol macro-F1 0.2028, oracle macro-F1
0.5703, 27 disagreements in 57 gaps and zero first-gap hits on five primary
and nine extended crashes. Four isolated leaders were labeled as crashes.
The native trial tests execution and causality. Its protocol labels have no
independent accuracy estimate. The model architecture, learning rates,
readiness rule and decision thresholds retain their prior settings.
[Scientific integrity](SCIENTIFIC_INTEGRITY_REPORT.md) ·
[Leakage correction](DATA_LEAKAGE_REPORT.md) ·
[Simulator correction](SIMULATOR_CORRECTNESS.md) ·
[Classifier diagnostics](CLASSIFIER_DIAGNOSTICS.md)

## Feature availability

The same ten-dimensional model consumes normalized values. Native
observations and predictions carry a ten-element availability mask. Missing
numeric features use zero in the fixed-width input. The trace distinguishes
these from measured zeros. A missing RTT never enters the rolling RTT
mean. An absent witness reply cannot authorize advice. The mask supplies
diagnostic and eligibility information outside the neural network.

| Feature | Corrected simulation | Native source and timing | During a gap |
|---|---|---|---|
| Mean inter-arrival | Successful pulse observations at the sampling deadline | Local socket arrival intervals for ordered heartbeats or matched acknowledgements, last 20 events | Prior measured intervals remain usable. Missing before the second arrival |
| Inter-arrival deviation | Rolling pulse interval deviation | Same local intervals, requires two intervals | Prior history only |
| Mean RTT | Default zero in the pulse study | Leader's send time to matched acknowledgement arrival, keyed by peer, request and term | Prior matched samples only. A follower may have no measurement |
| RTT jitter | Default zero in the pulse study | Rolling deviation of matched RTTs, requires two samples | Missing with insufficient samples |
| Recent loss | Missed sampling deadlines divided by observations | Fraction of missing observations in the rolling window | Records a missed deadline, not a measured wire loss probability |
| Missed run | Consecutive failed pulse observations | Native silence creates one missing event per continuous gap | One until direct contact resumes. Duration is separately observable |
| Term delta | Default zero in pulse study | Change from previous direct peer term on receipt | Missing during silence and before a prior term |
| Log lag | Default zero in pulse study | Nonnegative local last-index minus the advertised peer index on receipt | Missing during silence. The difference measures advertised lag |
| Witness fraction | Current positive reports divided by three at the pulse deadline | Fresh matching positive response divided by selected witness count at the second prediction | Initially missing. No reply and negative replies are visible in the trace |
| Local scheduling lag | Default zero in pulse study | Socket-to-dispatch delay or lateness of the local observation callback | Available from local timing even while isolated |

The simulator evaluates every 100 ms pulse. Native sampling follows actual
traffic. A leader can send extra AppendEntries during replication. Packet
intervals therefore include those transmissions. Missing run length and
witness timing differ across environments. The two feature populations
should be evaluated independently.
[Native telemetry](../physical_testbed/telemetry.py) ·
[Feature extractor](../src/ml/features.py) · [Simulated observations](../src/fault_stream.py)

## Decision and training order

The native scheduler records a silence after a grace period of 1.5 heartbeat
intervals for followers and two for leaders, with a minimum of one interval
plus 50 ms. Startup requires three intervals and an earlier direct contact.
The learner freezes the vector, predicts and logs the prior update count
before sending a witness query. Incoming witness responses must match the
target, selected sender, request, observer incarnation and term. Replies
expire after two intervals. A positive report must describe the same target
boot and a contact newer than the last direct observation, allowing for
request transit time. The runtime uses relative ages because separate peers
have unrelated monotonic clock origins.

The first silence always retains ordinary Raft timing. Positive evidence
allows a second prediction before label resolution. The planner requires
the original 15 updates, at least two links and two crashes, sufficient
history, a current follower relationship, entropy at most 0.75 and link
probability at least 0.60. A conflicting crash prediction, missing
learning state or model older than 30 label horizons forces fallback.
Restored state needs a fresh update or encoder installation before advice.
The 60-second freshness bound is a deployment choice. Scores are raw
softmax probabilities. Status identifies the calibration state as
uncalibrated.

Only the confirmed-link branch can extend the matching follower timer.
The elapsed time since last contact is subtracted from the planned delay.
A later heartbeat or term change supersedes the timer. Encoder installation
invalidates an outstanding advisory timer. Negative replies cannot prove a
crash during a partition. Native learning uses confirmation-required labels.
A direct newer boot can resolve a crash. A same-boot return or positive
witness can resolve a link. An unresolved gap expires after 2,000 ms and
is excluded from learning. The learner updates the frozen initial vector,
never the later evidence vector. Training and drift state remain local.
[Learning loop](../physical_testbed/learning.py) ·
[Planner](../src/fl/planner_gate.py) · [Protocol labeler](../src/ml/self_labeler.py)

## Learned exchange and durability

A peer submits its shared W1, b1, W2 and b2 only after local training has
changed the encoder. Reports include identity, boot, term, base version,
new sample count, lifetime class counts, confidence, drift and a checksum.
The leader checks sender membership, known boot, term, base, parameter
shapes, finite values and consistent metadata. It keeps one report per
peer and rejects stale or conflicting updates. Reports are intercepted
before Raft message dispatch. They cannot cast votes, advance the term or
refresh heartbeat contact.

A majority of distinct eligible sources is required. Five voters therefore
need at least three learned reports. The existing weighted trimmed mean uses
all eligible reports at aggregation. Three or four sources have no trimming.
Five sources trim one value per tail per coordinate. The six-peer regime
clustering option is inactive. A report can contribute before local
inference readiness. Readiness is still required for timer advice.

The leader proposes a typed encoder version with a content digest, parent,
contributor metadata and lossless encoded weights. Nodes decode and verify
the version from their own durable committed prefix. An uncommitted entry
cannot install. The existing Raft path enforces majority commitment and log
matching. Local heads stay private. A version installation resets the
unshared sample count. Updates arriving between a report and installation
can be superseded in the shared layers. The personal head and lifetime
counts retain their updates.

Each node atomically replaces a local learning file alongside its Raft
state. The file holds the committed version, log index, prefix hash, local
weights, head, class counts, confidence accumulator, drift window and
boost state. Restart validates the checkpoint and reconciles later
committed versions. A corrupt checkpoint disables learning. In-flight
suspicions, raw telemetry windows and outstanding probes begin anew.
The store assumes trusted local disk and one writer per node.
[Exchange](../physical_testbed/encoder_exchange.py) ·
[Wire validation](../physical_testbed/native_encoder.py) ·
[Learning state](../physical_testbed/learning_state.py)

## Five-peer observations

The controller used seed 42 and 100 ms heartbeats. It applied 20 directed
260 ms outages at the UDP sender, stopped and relaunched ten processes
within the schedule and restarted one more follower after convergence.
Three scheduled stops targeted the current leader. The controller recorded
three successors. All five nodes ended at committed index 10 with identical
prefixes. The 24 observed leadership events belonged to 24 distinct terms.
These were real loopback sockets and process exits with controlled packet
suppression. No fault schedule or injected class enters the learner.
[Controller ledger](../work/loopback-8c90a3d6/runs/demo/fault-events.jsonl)

| Peer | Link labels | Crash labels | Healthy/slow | Updates | Restarts | Predictions | Ready predictions | Timers applied |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| node1 | 12 | 2 | 0 | 14 | 1 | 23 | 0 | 0 |
| node2 | 14 | 3 | 0 | 17 | 2 | 30 | 2 | 0 |
| node3 | 13 | 3 | 0 | 16 | 2 | 26 | 4 | 1 |
| node4 | 12 | 0 | 0 | 12 | 6 | 25 | 0 | 0 |
| node5 | 16 | 3 | 0 | 19 | 0 | 26 | 5 | 0 |

The trace contains 21,656 observations and 89 initial suspicions. There
were 78 training labels, ten unresolved gaps and one interrupted suspicion
without a recorded resolution. There were 41 additional predictions after
positive witness evidence. Of 130 planner calls, 119 fell back for readiness,
four for entropy, four for ambiguous silence and two for changed leadership.
One call applied advice. The three ready peers had only 11 ready predictions.
The lack of healthy/slow training labels limits the interpretation of
three-class scores. No live drift trigger occurred.

Node3 first predicted at 15 updates in term 20. Its normalized entropy
was 0.752058, so it retained standard timing. Node5 then reported contact
with node2 at age 47 ms. Node3 recomputed the link probability as 0.788006
and entropy as 0.586148. It applied a 375 ms timeout measured from the last
direct contact, then trained on the original frozen vector. Node4 became
the observed leader in term 21. The trace establishes a real advisory
action. It cannot establish an election prevented by that action.
[Node3 event sequence](../work/loopback-8c90a3d6/runs/demo/node3.jsonl#L761)

Each of the 11 versions had three or four distinct contributors. None
exercised five-source trimming in this run. All peers installed all 11.
There were 123 predictions after an installation, including 79 with an
encoder checksum identical to the installed aggregate. Other predictions
used subsequent local updates. The replay rebuilt every update from the
initial model, checked the head and shared checksum at each prediction,
recomputed the probabilities and rebuilt each aggregate from the named
source updates. All five final head digests differed. Every restart
restored the expected local weights and count.
[Peer audit](../work/loopback-8c90a3d6/learning-audit.json) ·
[Independent replay](../results/experiments/native_replay/c5ba776492e14bd2b7e9dd322a8efbd8/verification.json)

## Preserved attempts

| Attempt | Outcome |
|---|---|
| [Three-peer pilot](../results/experiments/native_pilot/7779b8bacbd94b0d9c4ba725df9a5bfc/physical_smoke.json) | Healthy 50 ms traffic crossed the silence threshold. The short-interval grace period was adjusted. |
| [Pilot 2](../results/experiments/native_pilot/3d3ded60824d4224b81d86dcd84e15d1/physical_smoke.json) and [pilot 3](../results/experiments/native_pilot/c18c1449084641ac907804a80989bbc1/physical_smoke.json) | Both passed all checks, including restart and delayed crash label. |
| [Three cycles](../work/loopback-c3047212/learning-audit.json) | Four audit mismatches. Log-write time and observation time differed. Later traces include the original suspicion timestamp. |
| [Four cycles](../work/loopback-4cc56ed0/learning-audit.json) | 17 updates and three committed versions. No ready peers. |
| [First long attempt](../work/loopback-6ed920ef/learning-audit.json) | NumPy drift flag failed JSON serialization. Learning disabled on one peer. |
| [Second long attempt](../work/loopback-4e219130/learning-audit.json) | Windows denied replacement of an outage file held by a reader. |
| [Third long attempt](../work/loopback-3e6acaea/learning-audit.json) | A status-file replacement failed. Atomic replacements now retry transient sharing violations. |
| [Fourth long attempt](../work/loopback-1bbdecbd/learning-audit.json) | The readiness flag failed JSON serialization after the sample threshold. Both flags now use Python Booleans. |
| [First 30-cycle attempt](../work/loopback-0bd260e8/learning-audit.json) | Repeated elections and inherited proposals stalled convergence. Four peers committed through index 10 and one through 12. All shared committed positions agreed. Six timers were applied before the timeout. |
| [Final combined attempt](../work/loopback-8c90a3d6/learning-audit.json) | All 30 cycles completed. The Flower client worker was blocked during initialization. |

After the convergence failure, the runner limited simultaneous directed
outages to two followers so a majority retained direct leader contact.
Native peers use independent seeded election streams by peer and boot.
The committed payload uses the existing lossless codec. An inherited
proposal is resubmitted only when no current-term suffix can commit it.
These changes prevent attributing the subsequent outcome to any single
factor. The earlier failure remains evidence of limited liveness under
more disruptive conditions.

## Reproduction and remaining validation

The full regression suite passed 209 tests with zero warnings in 39.15 s
using `.\.venv\Scripts\python.exe -m pytest -q`. Python line counting
and AST inspection covered 41 core modules. Maximum module and function
lengths were 249 and 44 lines. The native adapter tests include missing
values, stale replies, delayed training, unresolved silence, report
validation, checkpoint integrity and isolation from Raft voting.

The Windows run used the following command.

```powershell
.\.venv\Scripts\python.exe run_loopback_flower_resume.py --learn-cycles 30 --raft-manifests --raft-faults --port 24800
.\.venv\Scripts\python.exe verify_native_learning.py work/loopback-8c90a3d6
```

The first command exited with status 1 after a 260-second wait. The
SuperNode received the initial parameter request before Windows denied
its worker launch. SQLite contained zero staged rounds, zero completed
rounds and zero checkpoints. The runner now checks both SuperLink and
SuperNode logs for this error. The audit helper also checks for shared
prefix conflicts. Those two files changed after the run started. The
remaining recorded source hashes matched the working files. The audit
and replay artifact checksums both verified.
[Run provenance](../work/loopback-8c90a3d6/provenance.json)

Use an authorized Linux host with Python 3.12 and permission to run
Flower workers. Run from the repository root with unused loopback ports.
The controller creates a fresh directory and prints its path. Use the
actual path for both verifiers. This Linux procedure remains untested.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt numpy==2.5.4 flwr==1.40.0
python -m pytest -q
python run_loopback_flower_resume.py --learn-cycles 30 --raft-manifests --raft-faults --port 24800
python verify_native_learning.py work/loopback-<run-id>
python verify_loopback_recovery.py work/loopback-<run-id>
```

For a longer UDP-only experiment use
`python run_loopback_flower_resume.py --learn-cycles 60 --udp-only --port 25000`.
The controller does not inject examples or force readiness. The number of
labels depends on observed evidence. Inspect the recorded counts even when
a peer never becomes ready. For combined validation, confirm two completed
logical Flower rounds, five unique clients per round, a held-out test score,
manifest commitment and identical healthy and resumed checkpoint bytes.
Flower retains explicit resubmission and shared local storage. The trial
does not establish host failure recovery, storage redundancy, classifier
accuracy or a performance improvement over standard Raft.
