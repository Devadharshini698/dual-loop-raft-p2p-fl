# V2 validation and release conditions

## Managed Windows checks

Python 3.12.10, Flower 1.40.0, NumPy 2.5.4, grpcio 1.84.0, pytest 9.1.1. Frozen file hashes and staged app imports passed. Plan 25 unique slots. No formal attempt. Both full-suite policies collected the identical 424 node IDs. A managed tmp_path fixture check exited 1 with WinError 5 at temporary-directory cleanup. Direct v2 preflight failed writing a temporary probe and cleanup also returned WinError 5. Neither full regression nor native development is certified in this environment. The prior 395-pass logs cover v1.

The strict focused command was

    python -m pytest -q --junitxml=results/revision11/11_8b/instrumentation_v2/focused.xml -p no:cacheprovider tests/integration/test_formal118b_batch.py --tb=short -c pytest_118b.ini tests/integration/test_evidence_v2.py tests/integration/test_revision11_8b.py

47 passed in 3.75 s, exit 0. The XML preserves individual outcomes. The 29 new tests include complete durable collection with absent console tokens, zero and four collections, duplicate tokens, identity and payload conflicts, early or inconsistent authorization, wrong phase, wrong process, missing exit, early checkpoint, wrong experiment and attempt, torn lines, console contradictions, concurrent writes, storage errors and recovery isolation. A live collector method test used constructed inputs. An authorization timeout mock produced no authorization event, and unavailable journal output did not prevent a mocked recovery save. Separate Windows child observation captured exit 86. These checks do not establish native Flower recovery.

## Ordinary Windows PowerShell

From the repository root, optionally run verification only

    & .\run_evidence_v2.ps1 -Action verify
    Write-Host "Verification exit $LASTEXITCODE"

To run both complete suites, preflight and only the fresh seed-42 development N0 and C9 pair

    & .\run_evidence_v2.ps1 -Action development
    Write-Host "Development exit $LASTEXITCODE"

The wrapper supplies the project environment and unique temporary paths. Both successful summaries must agree. Qualification compares both development trajectories and their contributions with the v1 healthy control. Review elapsed times, hook location, evidence completeness and any failure before proceeding. Persisted qualification binds the current source manifest and both verified development reports. Preserve failed sessions and do not edit the qualification record.

Only after qualification and a separate decision to launch

    & .\run_evidence_v2.ps1 -Action execute
    Write-Host "Batch exit $LASTEXITCODE"

In a second window at the same location

    & .\run_evidence_v2.ps1 -Action monitor

After the runner has exited

    & .\run_evidence_v2.ps1 -Action summary
    & .\run_evidence_v2.ps1 -Action resume

Resume only after a verified prefix and never to replace an interrupted or failed slot. Inspect the last event, worker status and raw files if execution stops. Review before any new version. Do not recreate a frozen workspace over existing results.

## Resource planning

The four v1 elapsed times were approximately 98, 121, 216 and 173 seconds. Applying their mean to 25 slots suggests about 63 minutes before allowance for changed instrumentation and the unobserved C10 case. Reserve 1–2 hours and keep the machine awake. Submission deadlines sum to 5 h 25 min, excluding setup, audit and teardown. The four raw directories occupied about 6.3–8.1 MB each. Allow at least 1 GB free for 25 runs, development controls, temporary files, snapshots and logs. These are planning estimates. Measured overhead, equivalent failure timing and unchanged native outcomes remain unverified.
