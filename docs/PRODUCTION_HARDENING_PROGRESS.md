# Production hardening: implementation status

The intended testbed is three Windows laptops. This work is incomplete and must
not be described as production certification.

## Implemented in this slice

- Shutdown now quiesces the scheduler before closing transport. Queued callbacks
  are cancelled and inbound counters reflect active work. If an executing callback
  exceeds the shutdown deadline, close raises instead of claiming success or
  closing resources underneath it. Retry close after the callback finishes.
  Scheduler callbacks cannot synchronously close their own scheduler. Two
  regression tests and the real-UDP restart/rejoin smoke check cover this change.

- Physical replication uses protocol version 2: at most 16 entries per batch,
  checked against the existing 60000-byte encoded-message limit. Per-follower
  progress and request-correlated acknowledgements prevent stale failures from
  regressing known matches. Proposals above 32000 serialized bytes are rejected
  before changing the log. Committed prefixes cannot be overwritten.
- Upgrade every physical peer together: mixed old/full-log and new/incremental
  peers are unsupported. The deterministic simulator's original RaftNode is
  unchanged. Existing durable log files retain their format.
- Six replication tests cover large logs, committed conflicts, empty batches,
  oversized proposals, delayed acknowledgements, and leader failure with loss.
  A real UDP single-host smoke run also passed commit, restart, boot-ID, rejoin,
  self-label and evidence checks. This is not a three-machine test.

- Physical incoming-message admission is bounded to 1024 outstanding callbacks.
  New inbound messages are rejected at capacity; UDP peers rely on subsequent
  retries/heartbeats. Consensus timer scheduling is separate from admission.
  This bounds inbound work, not all timer memory or maximum callback latency.
- Status snapshots expose inbound_pending and inbound_rejected counters.
- SuperLink process supervisor supports a persistent database path, exponential
  restart delay capped at 30 seconds, and a finite restart budget. It stops on
  clean exit and Ctrl+C. It does not restart indefinitely on invalid configuration.

From a PowerShell terminal on the coordinator laptop, with Flower installed in
the selected Python environment and the state directory already created:

```powershell
python -m physical_testbed.supervise_flower --database state/flower.db --max-restarts 5 -- --insecure --host 0.0.0.0 --port 8000 --disable-runtime-dependency-installation
```

Use --insecure only on the trusted private test LAN. The supervisor forwards
Flower's flags; it does not add encryption. Stop an existing SuperLink first to
avoid a port conflict. Do not supervise multiple writers to the same database.
Persistent service metadata does not imply application checkpoint recovery.

## Not yet implemented or verified

- Snapshot installation and safe log compaction. Batching alone does not bound
  disk space, whole-state serialization cost, or model payload size.
- Encrypted authenticated physical Raft transport and certificate lifecycle.
- Flower training checkpoint recovery and host-level coordinator failover.
- Independently configured FL client and Raft voter populations.
- Three-Windows-machine load, crash, and long-duration trials.

The existing unit/property tests are not a substitute for these distributed tests.
Snapshot work still needs consistent absolute indices across compaction, atomic
snapshot installation, retained state-machine data, recovery of matching suffixes,
and tests of interrupted installation. The new batching protocol is not a claim
that those snapshot semantics already exist.
