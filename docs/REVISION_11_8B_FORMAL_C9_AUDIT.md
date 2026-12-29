# Formal C9 audit | Seed 42, N2

Attempt c9440337d5e540b58bd5175a6ac773bd remains failed_verification. Scientific disposition is inconclusive for the complete crash evidence requirement. The durable trajectory passed independent reconstruction.

## Predicate and source

work/loopback-00a837f7/study0.log has exactly one [ROUND 2] marker, on line 41. The frozen split takes the newline after that marker and lines 42–53 through EOF. The adjacent .txt reproduces those bytes with CRLF and ANSI. The JSON initial_section is the exact decoded verifier input. Five results and zero failures are the last line. The COLLECTED list is empty (zero unique, required five). configure_evaluate is absent as required. No other local round or resubmission is mixed in. The initial Flower task_logs suffix matches character for character. Neither ANSI stripping nor deduplication could recover missing lines. No visible interleaving explains the absence.

These are the five distinct RECEIVED tokens in order, each with an acknowledgement from 27068. They are provisional transport evidence only.

    056d852e0e5998feae74654ba3743ca548f41a6ac464a8ff01bd3346333f31f3
    6cee0a7def16a269cea980940bdc40f5021b2dc23bd08d8a05cd3fa48d9b653d
    c81aa898e5af13191e3835a2560f604d3ba38159a369eaa78416a3edf892a664
    9641063b2615ac7d333c1858527c63d7b7f51465d70ff641983bd7840d50f11d
    3ff3aacbc7737ef7c895a67cc896b1b7e2873ec91c50e1deb605baccf1229830

native_delivery.py:157 flushes each COLLECTED line after control checks. server_app.py:97–122 normally collects before staging, but reloads existing staged data on recovery. An abrupt exit before asynchronous Flower logging drains is plausible. The exact loss point is unknown. No evidence identifies a regex defect, premature evaluation or wrong hook. The database and CLI reflect the same logging path.

## Independent reconciliation

The controller recorded node3 as initial leader. Initial Flower run 15289374622050451680 failed with missing task heartbeat. The C9 marker matches ServerApp 27068, healthy session, logical round two. recovery_study.py:16–28 synchronizes the exclusive marker before os._exit(86). server_app.py:158–163 calls that hook after weighted aggregation and successful authorize, before checkpoint.save. The launcher's submission PIDs 37272 and 3488 are distinct from the workers. The workers' OS exit statuses were not independently captured. The marker, task loss, PID change and progression support the intended boundary under trusted frozen code. There is no contemporaneous external snapshot of the quorum or SQLite at the instant of exit.

The initial durable count advanced 0 to 1. Replacement ServerApp 6432 completed run 16232182269550151772 from 1 to 5. Its local round one corresponds to logical round two. All five client logs replay original identities and digests. All five transport tokens recur. Recovery emits durable receipts for two without fresh collection, consistent with staged reuse. All five final committed prefixes agree. Round two occupies position 1 in term 3. Staged payloads match the completed journal and authorized membership. Five distinct positions, five checkpoints in the logical journal, 25 unique contributions, 90 samples each, 25 confirmed client records and no conflicting or duplicate durable application. This cannot exclude redundant volatile computation.

Development C9-71f4eeaa47 (23852 to 37880) retained all five COLLECTED lines. Both C9 trajectories matched formal 42-smoke-N0 and verified N2 transitively, including all payload identities and bases. Independent reconstructed aggregate digests follow in round order.

    1 2a516474b9363bfab632330906cf39334aaf6216bea016743e6a10b8c31686e9
    2 99e2d84843641b78e255bf31dd35cfd179ce6fdb2ea2236f98539d05744aa453
    3 6302f51344f235cac8585e2c4cb7a4065128fc6c6d4f25fabebd95d82a756c6e
    4 b5f8b87bc4c1befe87c49303086ea1d42a1118d9e62c03777c4780ab0288339b
    5 02c6f6710599739b620b4b13dd55520967bb83b6f90b8cf54eb48869965733e1

Final checkpoint SHA-256 5d7f688034219a8f709f0febc634a5748c70ff5a3f18edd254c68fc31f339e5e. Maximum absolute errors for weights and bias were both zero. Runner-managed resubmission on surviving single-host storage, trusted participants, one seed.

## Disposition and prospective amendment (proposed only)

Frozen verifier replay accepted both healthy controls and C3 and reproduced C9 failure. Three verified, one inconclusive, 21 unstarted. Do not resume or replace this slot. Keep the original ledger. A later approved instrumented cohort should synchronously persist the five actual collection events in a per-attempt append-only file before exit, recording session, logical round, boot, PID, token, contributor and payload digest. Bind the ordered evidence to the authorized manifest hash at the C9 hook and flush to disk before termination. Require the complete set, correct boundary and absence of premature evaluation. Reject missing, duplicated, mismatched or wrong-round evidence. Freeze new checksums and use distinct attempts and matched controls, reporting the original failure separately. This proposal has not changed the protocol.

No verifier or execution changes. Original SHA-256 values are in the adjacent audit JSON. No amended verifier digest exists. Focused strict tests passed 18 in 1.71 s. Saved pre-execution sessions include 395 passing tests. No new native runs. Read-only status from repository root with ..\..\.venv\Scripts\python.exe -B run_revision11_8b_batch.py --monitor.
