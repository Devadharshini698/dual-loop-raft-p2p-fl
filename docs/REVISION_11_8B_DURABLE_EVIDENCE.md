# Durable observations for native Flower recovery

## Scope and layout

The original source, verifier and ledger remain in place. evidence_v2/build.py checks the original frozen archive and materializes a separate working copy at work/ev2. The v2 overlay contains copies of client_app.py, native_delivery.py, recovery_study.py, server_app.py, study118b.py, formal118b_verify.py and run_revision11_8b_batch.py with instrumentation or verification changes. New modules are journal.py, observer.py, durable.py, build.py and qualify.py. The build extends the isolated freeze to include the schema, protocol, calibration JSON and app license. No src module changes.

The evidence index is results/revision11/11_8b/instrumentation_v2. The live v2 formal ledger is under work/ev2/results/revision11/11_8b/formal_evaluation. Raw native directories are work/ev2/work/loopback-*. Keep these together, including SQLite WAL files. The development sibling directories use development-UUID and separate progress logs. No v1 slots enter v2 summaries.

## Event boundaries

Each enabled process writes one PID and random boot UUID file. The launcher supplies EVIDENCE_V2_PATH, EVIDENCE_V2_KEY and EVIDENCE_V2_ATTEMPT only to the trial process tree. A process lock serializes sequence assignment, exclusive first creation or binary append, flush and fsync. Every event contains schema, experiment, attempt, session, logical and local round, role, identity, sequence, monotonic nanoseconds, UTC and outcome. The machine schema lists optional fields. Tensors remain in the original client and checkpoint stores.

| Event | Evidence point |
|---|---|
| CLIENT_SUBMITTED | Client computed the outbound fingerprint before the send. Does not establish delivery. |
| CONTRIBUTION_RECEIVED | Collector checked context, route and fingerprint, before array validation. |
| CONTRIBUTION_VALIDATED | Payload validated and arrival admitted to pending state. |
| CONTRIBUTION_COLLECTED | Matching control and payload produced a fit result with the original contribution identity. |
| MEMBERSHIP_SELECTED | Existing eligibility and deduplication selected records. |
| MANIFEST_STAGED or MANIFEST_RESTORED | Staging returned after database commit and reload, or the existing staged payload was loaded. |
| AGGREGATE_COMPUTED | Weighted aggregate returned, with array digest. |
| RAFT_AUTHORIZATION_CONFIRMED | Authorization returned the position and term, before the C9 hook. |
| CRASH_INJECTION_ARMED | Exclusive marker flushed and synced, before process exit. |
| CHECKPOINT_PERSISTED | SQLite save returned and the completed-round digest was read back, before C10. |
| RECEIPT_RECONCILED | Client verified the durable response against retained identity and digest and saved committed state. |
| SERVER_STARTED or RECOVERY_STARTED | Strategy initialized after checkpoint verification and restoration with its offset. |
| RECOVERY_COMPLETED | First resumed logical checkpoint finished, distinct from finishing the five-round trial. |

## Independent observations and limits

An out-of-process Windows observer opens process handles from journal filenames and polls GetExitCodeProcess. Only observed code 86 for the exact armed PID and boot file qualifies. An inaccessible or very short-lived worker can be missed. That blocks acceptance. The observer cannot reconstruct a contribution. Process-local sequence establishes order. Tokens, client IDs, base and payload digests, manifest digests, authorized positions, durable offsets and worker identities link processes. Timestamps alone establish no cross-process causal order.

The verifier requires a complete LF-terminated sequence, matching identities and expected event order. It compares the journal to existing trusted client data, logs, staged rows, five committed prefixes, independent weighted reconstruction and SQLite receipts. C9 requires original selection and authorization, no original checkpoint, and replacement restoration of the same manifest. The replacement does not recollect the staged round. Available contradictory console tokens fail. Other checks still require independent Flower task and process logs. N0 uses ordinary Flower transport, so collector and N2 client confirmation events do not apply.

No application recovery decision reads a journal. Write errors report failure and attempt a failure marker. Missing mandatory records, a sequence gap or a failure marker prevent acceptance. The experiment assumes trusted local storage and participants. Fsync per event, digest work, observer polling and readback introduce overhead and can affect timing. No host-loss guarantee or latency benefit follows.
