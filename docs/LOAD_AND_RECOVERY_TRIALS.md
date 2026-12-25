# Local load and controlled recovery trials

Run from the repository in normal PowerShell:

```powershell
python -m physical_testbed.load_trial --duration 60 --rate 10 --payload-bytes 256
python -m physical_testbed.load_trial --duration 1800 --rate 25 --payload-bytes 1024
```

Each invocation starts a NEW three-peer cluster on local loopback UDP ports and
writes state and evidence under a unique results/load-trials/load-* directory.
It does not touch the existing Observatory or the laptops' live Raft cluster.
Do not set DUAL_LOOP_RAFT_KEY_FILE for this default loopback trial: all three
nodes share a process and need distinct identities, whereas that environment
variable identifies a single node's key file. Encrypted multi-node load testing
needs separately launched peers and is not covered by this tool.

The harness submits proposals on the node's scheduler thread, checks leader
commit acknowledgements, gracefully stops the current leader halfway through,
waits for another leader, then restarts the stopped node after the load interval.
It verifies every successfully acknowledged entry on all peers after rejoin.
It records latencies.csv and summary.json, including p50/p95/p99, errors and
observed election recovery. A detected failure exits nonzero.

## Interpretation

- Real UDP and disk I/O, but one host, one Python process, and shared CPU/storage.
- A controlled runtime stop is not an abrupt process kill or power failure.
- Rate is a target ceiling with one outstanding request, not an open-loop offered
  load. This may hide queueing under saturation (coordinated omission).
- Commit latency includes scheduler dispatch, any leader lookup delay, and up to
  about 5 ms polling granularity. It is not a pure network RTT measurement.
- The reported recovery includes stopping the old runtime; it is not just election
  time. Proposal generation pauses during recovery; timeouts and failed attempts
  are reported separately from successful-request percentiles.
- Long logs still grow without compaction and are serialized during persistence.
  Large/long runs can consume disk and degrade latency. Stop with Ctrl+C as needed.
- No throughput capacity, memory leak, encrypted performance, FL-round continuity,
  multi-machine durability or production SLO claim follows from these tests.

The 30-minute command is provided for a supervised soak run. It has not been
executed as part of the initial short validation. Preserve the entire output
directory and record machine specifications before comparing runs.
