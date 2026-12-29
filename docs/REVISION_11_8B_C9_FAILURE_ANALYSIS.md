# C9 independent acceptance audit

**Pass for the instrumented single-host authorization–checkpoint boundary.** Trial C9-71f4eeaa47 used loopback-bd23b5a5, N2, standard Raft and seeds 42. This is one targeted observation. The [machine-readable audit](../results/revision11/11_8b/C9-71f4eeaa47/independent_c9_audit.json) includes each journal match, original round-2 tokens, the authorized manifest, model digests and log hashes.

## Crash and recovery

All 13 recorded input hashes matched. Six installed Flower modules matched the checkout text. In server_app.py lines 152–163, the strategy reconstructs the staged aggregate, awaits authorize, enters C9, then calls checkpoint.save. ManifestCommit.authorize returns only after finding the exact manifest in a persisted committed prefix (manifest_commit.py lines 103–110 and 134–136). This uses Raft's committed index and does not independently count votes. The C9 marker is flushed and synced immediately before os._exit(86) in recovery_study.py. The marker and initial server frames identify PID 23852. Flower marked the task failed for missing heartbeat. The first CLI PID 42520 exited zero with only one journal round.

The runner explicitly submitted the four remaining rounds through CLI PID 27940. A new ServerApp PID 37880 acquired the collector endpoint and loaded the previous model. Flower recorded successful completion. This establishes process replacement operationally. The worker OS exit status was not independently saved. The runner and surviving local SQLite, inbox and peer state are required. Autonomous coordinator failover and host loss are outside this result.

## Membership and ordering

The original round-2 inbox file matched the committed entry and predates the marker by about 163 ms according to file timestamps. The first periodic peer status at index 1 followed the marker by about 52 ms. Those sampled timestamps alone cannot prove pre-exit commitment. The verified ordering of the synchronous authorization return and the marker establishes the boundary at application level. There is no independently timestamped pre-exit quorum snapshot. Raft authorization and SQLite checkpoint completion are separate operations.

All five original collection tokens reconstructed from durable tensors, counts, base and voter metadata matched the first collection and replacement reception. The replacement logged durable receipts without a second fresh round-2 collection. The staged-load branch at server_app.py lines 106–108 takes precedence over fresh inputs. The surviving staged payloads matched the journal exactly, including 90 examples per peer, 450 total, original IDs and digests. Round 2 appears once at index 1, term 1. Rechecking an existing authorization produced no second committed position. Uncommitted proposal attempts are outside this count.

## Independent checks

All five committed prefixes agreed. Five journal rows matched five authorized positions. Each of the 25 client records was committed and matched exactly one receipt. The weighted reconstruction matched the journal hash for every round, and every base and aggregate digest matched healthy N0 reference c656037b. Final maximum absolute weights and bias errors were both zero. The second submission took 76.39 seconds including four rounds of work.

## Other executions and relay

C9-f7516f8c87 (loopback-59a226a2) ended with KeyboardInterrupt during SuperLink readiness. Classify as interrupted setup before injection. C9-5131747d18 (loopback-7efab850) separately recorded controller exit zero and progression 0→1→5. It was excluded from this targeted audit.

The relay log was empty. The trial used direct delivery. run_revision11_8b.py lines 38–40 terminate a still-running relay and wait for its status. Exit 1 is consistent with intentional Windows cleanup. The recorded code cannot distinguish that case from an earlier exit 1 because the poll outcome was not logged. This does not affect the authorization test. For independent lifecycle attribution record the relay poll, termination request and wait status. For stronger crash forensics record the returned index, term, manifest hash and pre-save journal height in the synced marker and retain the worker supervisor exit record.

C10 may proceed separately. No rerun was necessary for the application-level boundary.
