# Instrumented C9 development audit | Seed 42, N2

**Disposition.** The intentional C9 interruption recovered correctly through logical Round 3. A separate admission failure stopped Round 4. Safety checks on retained state passed. Five-round liveness and development qualification failed. This attempt is excluded from formal findings.

## Locations and provenance

Paths below are relative to work/ev2 unless otherwise specified.

- Controller and record in results/revision11/11_8b/C9-8b062dbd8a
- Attempt 52b044bd594e4abd96d170ffd752ffec under results/revision11/11_8b/development-b72e2d39fd45499dbb6d734d7fe893e4/dev-42-C9-N2
- Worker data in work/loopback-636b54c3. Its matched N0 control is work/loopback-c312d926.
- Original wrapper log 86897894c7dd49179a7e9e51fc699815.txt under the repository's results/revision11/11_8b/instrumentation_v2. The earlier development reference is C9-71f4eeaa47 in the original tree, work/loopback-bd23b5a5.
- The retrospective command from the repository root is python -m evidence_v21.audit. It reads the originals and audits temporary SQLite copies including WAL. The saved JSON in results/revision11/11_8b/instrumentation_v21/failed_c9_audit.json includes 308 file hashes checked before and after analysis.

## Execution

| Observation | Initial submission | Resubmission |
|---|---|---|
| Flower run | 8895421729912188542 | 1102406608665612970 |
| Submission PID | 16788 | 29364 |
| ServerApp PID | 39740 | 51988 |
| Task | Failed, heartbeat lost | Completed at Flower level |
| Durable progress | 0 to 1 | 1 to 3 |
| Submission elapsed | 89.516 s | 86.859 s |

Both submission CLIs returned zero. The controller exited 1 after 190.23 s total because study118b.py:40 requires five completed rounds. The launcher error at that line reports the consequence.

### C9 interruption

Original boot f451dfe6bd7b4be89dc2b8b1c03007f4. Five distinct Round 2 collections survived at sequence numbers 32–36, followed by selection 37, staging 38, aggregate 39, authorization 40 (index 1, term 1) and arming 41. The marker matches that process. The independent observer recorded exit 86 against its PID and boot journal. No original Round 2 persistence event or second injection was found. See flowerapp/dual_loop_flower/server_app.py:174–178 and recovery_study.py:16–28.

Replacement boot 64928e56a87440aba0ce0ffbc1c7d80c restored offset 1. It loaded the staged manifest, recomputed the same aggregate and confirmed the same authorization before persisting Round 2. The shared manifest SHA-256 is 5f5400c4fdcdd85f2caf0754839575ad57bf68fd79df75432147a7f9aa42956c. Two authorization observations refer to one committed position. study1.log:25 and 52 record durable receipts for logical 2 and 3. Recovery was runner-managed with surviving single-host storage.

### First failed round

study1.log:61–78 shows replacement-local 3, logical 4. Five fits succeeded and the collector collected all five direct contributions. Lines 96–101 show only four matching updates and insufficient_consistent_clients. Local 4 was correctly deferred at line 83 (logical 5, last durable 3). No speculative Round 5 client journal exists. Flower's final evaluation of the last available model cannot be counted as five-round completion.

The status reader in client_app.py:115–119 returns an empty mapping on OSError or JSONDecodeError. Lines 79–83 convert unavailable fields into term and boot -1 with empty voter and leader. The audit serialized the known live view and the documented empty view with each retained payload using the original deterministic transport format. For 24 of 25 sends the status snapshots bracketing submission reproduced the exact fingerprint. Only node5's Round 4 message matched the unavailable view. Its 967-byte frame and control at supernode4.log:100–101 agree with token f1b1b8c4b3a97d884fd68749a191186f4ac6fa88155d4ae095200e9262fae5b4. The four others sent 975 bytes each with term 1, leader node1. This comparison uses the complete packet digest, not just the length.

Node5 published the same healthy view at 12:19:55.108315 and 12:19:55.627819 UTC, surrounding the 12:19:55.118859 client event. No contradictory election appears. The empty metadata predates the client send journal at native_delivery.py:33. The actual read exception was discarded. A malformed or unavailable snapshot cannot be separated retrospectively from a transient sharing conflict. A disposable Windows reproduction confirmed that the earlier reader fails when a compatible replacement handle holds DELETE access. It does not prove that exact conflict occurred in this run.

### Other causes and safety checks

- No direct send failure, fit exception, incompatible retained submission, journal error, damaged record or second crash was identified. SuperLink and SuperNodes used the expected insecure local test configuration. No socket deadline was reached in the observed fits.
- Observed client frame send to server acknowledgement send ranged from 0 to 16 ms across the 25 transmissions. Pre-write submission timestamp to frame send ranged from 0 to 31 ms. These are coarse same-host intervals, not RTT or isolated fsync measurements. Time spent waiting for a lock or inside fsync was not individually recorded. Synchronous instrumentation could affect scheduling. There is no direct evidence of it changing eligibility or causing a transport loss.
- Five matching committed prefixes, three authorized positions, three staged manifests and three completed rows. All 15 completed identities and client confirmations matched. The five pending Round 4 payloads independently passed digest and identity checks against the matched control. No fourth authorization, checkpoint or reconciliation exists. No duplicate durable application or conflicting manifest appeared.
- The Round 3 checkpoint SHA-256 is c3d65cffed7ab90f279de34f7050b2ecb08e1381354163236c9eb5ddda044119. Reconstruction error was zero for weights and bias. All three completed aggregates matched V2 N0 and the corresponding V1 C9 prefix. V1 C9 reached 5/5. Only V2 captured the exit code and durable event sequence.
- server_app.py:87–99 requires five matching eligible contributors. Rejecting four was correct. The batch heuristic at run_revision11_8b_batch.py:87–90 uses a log phrase plus partial counts. Independent checks support safe rejection here. That label is a failed liveness outcome and does not by itself certify safety or identify the cause.

## Correction and requalification

See REVISION_11_8B_V21_AMENDMENT.md. The new client opens exactly once with read access and Windows delete-sharing, compatible with physical_testbed/runtime.py:266–269 publishing via atomic replacement. A genuine failed read remains unavailable and now logs its category. No retry, timeout, vote rule, participation requirement, marker, recovery budget or sync operation changed. Neither V2 nor V1 was overwritten.

From the repository root use the ordinary virtual environment and run the following PowerShell command.

    & .\run_evidence_v21.ps1 -Action development
    Write-Host "V2.1 development exit $LASTEXITCODE"

The wrapper only supports verify and development. It runs both full regression policies and preflight before the fresh matched pair. The new native outcomes remain pending. The managed temporary-directory check failed with WinError 5. Both policies collected the same 430 tests. The focused strict suite passed 53 in 3.13 s. See instrumentation_v21/validation.json and focused.xml for evidence.
