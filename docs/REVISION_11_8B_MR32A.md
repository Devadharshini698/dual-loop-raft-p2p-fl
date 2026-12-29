# Windows outage schedule publication · MR3A.2A

## Decision and scope

The repository's optional Windows outage adapter had a reproducible read versus replace race. We fixed the cooperating processes in the publication checkout. No formal experiment is authorized by this record. The MR3A.2 frozen runtime, experimental schedules, policy, relay, timeouts, budgets, previous verdicts and historical checksums remain unchanged.

## Evidence

The independent verification session fe8ef379f4004245a0161f57d0420ace showed 68 focused, 538 standard and 538 strict passes. Session f77e31ca00464e4e80c762a39dfde45f stopped at the standard suite with 537 passes and one failure. The assertion at the original tests/unit/test_scenario_file_race.py line 99 printed only PermissionError(13, 'Access is denied'). The thread caught the exception without retaining its traceback. The managed session could not list that run's private pytest directory. Its exact syscall, Windows error and paths cannot be recovered from that log. The independent reproduction below supplies those details for the reproduced failure.

Windows 11, Python 3.12.10. Before editing the source we specified 20 trials per version, each with one writer publishing 100 schedules and two readers requesting 150 snapshots apiece. The same script ran three held-target controls each with an ordinary handle and the V2.1 share-delete snapshot opener. Each fixture was unique and disposable. Both sets of logs, including errors, are in [the evidence directory](../results/revision11/11_8b/mr32a/).

| Operation | Before | After |
|---|---:|---:|
| Completed concurrent trials | 18/20 | 20/20 |
| Successful replacements | 1,804/2,000 planned | 2,000/2,000 |
| Complete validated reads | 6,000/6,000 | 6,000/6,000 |
| Denials with uncoordinated ordinary handle held | 3/3 | 3/3 |
| Denials with uncoordinated share-delete handle held | 3/3 | 3/3 |

The first and fourth original concurrent trials failed on the first and fifth publication respectively. The source write completed in both cases. The reproduction traceback ran from stress.py line 32 through physical_testbed/store.py line 20 (before the correction) into os.replace. Both errors were errno 13 and WinError 5. For example, the failing source was work/race-293127d63a7f479d9c9da28f787d8873/outage.tmp and its destination was outage.json in the same directory. Full traces are in before.jsonl. No read, validation, temporary creation, deletion or cleanup error occurred in these trials. The 196 unpublished schedules include work never attempted after the two writers stopped.

The held controls isolate a Windows replacement conflict with an open destination. Merely allowing delete sharing on the reader did not let this replacement complete on this system. The prior Raft-status fix concerned whether a reader could open a file. Here the writer could not replace a file. Error 5 alone does not identify a sharing issue on other systems. The original PowerShell failure is consistent with the reproduced defect, but its lost thread traceback precludes proving an identical cause.

## Change and residual limits

- physical_testbed/store.py uses a local Windows named mutex keyed by the normalized absolute outage.json path. A cooperating publisher acquires it around the existing atomic replacement. Other file names and Raft state publication retain the existing operation.
- run_loopback_peer.py holds that same mutex through the complete read and close. Parsing and strict validation happen after release. The original retry counts and delays remain unchanged. The mutex waits up to one second per acquisition, bounded within existing attempts. A timeout fails closed. An abandoned mutex grants ownership under Windows rules. Release and handle close are protected by finally blocks.
- tests/unit/test_scenario_file_race.py retains both readers and all assertions and now includes role and traceback on failure. tests/unit/test_schedule_publication.py exercises cross-process exclusion, denial propagation, old and new contents, cleanup after an exception and rejection of partial or invalid schedules.

The contract is a single publisher and cooperating readers in one Windows session using the same normalized path. Unrelated readers, aliases such as junctions, non-cooperating writers and access control can still prevent replacement. Real errors propagate. No extra sleep, copy-over-target fallback, target deletion or warning filter was added. The mutex adds contention to optional schedule reads. Finite stress testing cannot establish a zero future failure rate.

## Validation

The project interpreter ran the new five strict tests, 68 MR tests and 119 related tests successfully. All six original scenario functions also passed once in separate disposable work folders outside pytest. That direct check did not exercise pytest fixture setup. Standard and strict collections both selected 543 identical IDs, including all previous 538. The maximum core size was 249 lines and maximum function size 44 across 65 modules. Test commands, hashes and outputs are in managed-e378ba07.json. See audit.json for the two historical sessions, raw stress data digests, working files and original ledgers.

The literal wc and full post-change suites must still run in ordinary PowerShell. The managed environment previously denied the Git signal pipe and pytest private temporary directories. The earlier 538-pass result cannot qualify changed sources or supersede a later failure.

## Formal boundary and next action

The common publisher and optional schedule reader are real repository code. Their original copies remain in work/mr3 and its sealed archive. The formal MR launcher calls physical_testbed.node with standard policy and injects application path refusals, without the optional outage adapter. Its original source freeze and both amendments revalidated. The original nine reservations and prior seals checked out. MR3-N2 retains its provisional-timeout reassessment and original failed verification. MR4-N2 remains unsuccessful at nine rounds. No formal32 reservation or directory exists at audit time. MR5 through MR8, each N1 then N2, remain unstarted. No formal execution amendment is required.

A future reusable qualification would need a successful post-fix record binding all current source and test bytes, collected IDs, both pytest configurations and warning policies, interpreter, package versions, platform, protocol and pinned ledgers. A later failure invalidates that record. Port, worker, source and ledger checks must always be fresh. The existing wrapper repeats regression. This change adds no cache and uses no earlier passing session to authorize execution.

In ordinary PowerShell at the publication checkout run .\run_mr32.ps1 verify and require 68 focused, 543 standard and 543 strict passes, both retrospective checks, preflight and exit 0. The frozen wrapper still has its historical minimum count, so check the actual counts. After a clean verification use .\run_mr32.ps1 execute for the first formal32 invocation. It repeats qualification. Stop on any failure or changed count. Use resume only following an actual clean between-trial pause, never to clear a failed reservation.
