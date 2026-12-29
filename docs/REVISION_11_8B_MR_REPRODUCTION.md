# Windows MR execution and review

Use ordinary authorized Windows PowerShell with the original checkout, local NTFS storage supporting hard links, Git for Windows and the existing project venv. Python 3.12.10, Flower 1.40.0, grpcio 1.84.0, NumPy 2.5.4 and pytest 9.1.1 are pinned by the parent preflight. No additional dependencies or changes to system security are required. The wrapper resolves .venv and flower_native_temp two directories above the checkout. Keep loopback ports 23860, 23880–23884, 23931–23932 TCP and 23960–23964 UDP free. Do not run another cohort concurrently.

## Verification

```powershell
$root = (Resolve-Path (Join-Path (git rev-parse --show-toplevel) '..\..')).Path
Set-Location "$root\work\github-publication"
$py = "$root\.venv\Scripts\python.exe"
& $py -B -c "from mr3a.plan import check; print(check())"
if ($LASTEXITCODE -ne 0) { throw 'Check the frozen inputs' }
.\run_mr3a.ps1 verify
Write-Host "Verify exit $LASTEXITCODE"
```

Require 33 focused and both complete suites (503 selected at freeze), clean summaries, matching counts, exit 0, size checks and parent preflight. The wrapper records session-specific logs in results/revision11/11_8b/mr3a. The existing warning policy applies. Stop on any exception or nonzero result.

## Development qualification only

```powershell
.\run_mr3a.ps1 development
Write-Host "Development exit $LASTEXITCODE"
```

This repeats verification first. Only MR0-N0, MR2-N2 and MR2-N1 run in work/mr3/mr/development. Check ten healthy checkpoints, one real relay rescue with exact ten-round equivalence and one refusal retaining two checkpoints with five pending submissions. Require drained workers, sealed snapshots, audited routes, valid traffic totals and matched receipt counts. Review verified.json, result.json, snapshot.zip and summary outputs for all three. A qualified.json file appears only after successful mechanical checks. Manually review evidence before accepting its printed SHA-256. An exit after a pause does not imply qualification.

## Later formal run, only after review

```powershell
$review = Read-Host 'Paste the reviewed development qualification SHA-256'
.\run_mr3a.ps1 execute -Review $review
```

Formal slots are under work/mr3/mr/formal. The formal MR0 must run independently. Each namespace has its own progress.jsonl, exclusive reservations, started records, hash-linked terminal records and verified reports. The 17 planned slots come from results/revision11/11_8b/mr3a/matrix.json. A review digest is an explicit operator confirmation, not a signature.

Use a second PowerShell in the same checkout for observation and safe pause.

```powershell
.\run_mr3a.ps1 status
.\run_mr3a.ps1 pause
```

Wait for the active trial to finish and the wrapper to return. Resume only after a clean between-trial pause. For development repeat the development command. For formal execution retain the same reviewed digest.

```powershell
.\run_mr3a.ps1 resume -Review $review
.\run_mr3a.ps1 summary
```

A failed, torn, unsealed or interrupted reservation requires investigation. Never remove the reservation, edit the ledger, clear journals or relaunch a consumed slot. A verification failure before reservation consumes no trial. The wrapper uses a Windows job and waits for writers before publishing a snapshot. Do not use forced termination as pause. Status is observational. Summary runs under the exclusive lock and rechecks completed seals.

## Artifacts and planning

Each completed trial generates a fresh summary-* directory. The summary action regenerates separate directories for existing namespaces. Trials, rounds, contributions, communication, timing and paired CSV files accompany observed_schedule, safety, trajectory and summary JSON. SVGs show completed counts, frame traffic, committed memberships and time to renewed progress. NA and empty fields are not zero. Failed slots retain their unfiltered raw evidence even when no validated metric can be reported. Raw paths are relative to work/mr3. Retain work/mr3/work/loopback-*, per-case directories, wrapper logs and the complete historical workspace. Local archives may contain machine paths. Review before sharing.

The source ZIP is the runtime subset only. Keep freeze.json, overlay.diff, prior.json, matrix.json, all tracked input files, the original ev21 sources, archives, historical manifests, reports and continuation records. On a recovered copy with a missing runtime directory only, extract the verified source.zip into a new empty work/mr3 directory and run check before testing. Never rebuild over evidence. The wrapper requires the historical source and audit tree as well as the new runtime.

Allow roughly 6–15 minutes for development and 40–85 minutes for the formal run plus checks. These are planning estimates extrapolated from earlier five-round execution, not MR measurements. The 17 initial and two possible recovery budgets alone sum to 180 minutes before overhead. Reserve at least 2 GB free for logs, local Flower caches and snapshots and monitor usage. Review [measurement definitions](REVISION_11_8B_MR_PROTOCOL.md) before interpretation.
