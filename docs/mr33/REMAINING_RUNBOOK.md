# Remaining native experiments · operator runbook

**Status — Ready for ordinary Windows qualification. Formal launch is on hold.** No development or formal slot has been consumed in work/x33/batch. Running the prior MR or 25-slot wrappers is unnecessary.

## Operator commands

Use ordinary Windows PowerShell on the authorized machine, the existing .venv, no other active experiment and a clean shell. The wrapper resolves paths relative to the publication checkout and sets the three temporary-directory variables. Do not edit the pinned input files. Review the remaining matrix and output paths before running.

```powershell
$root=(Resolve-Path (Join-Path (git rev-parse --show-toplevel) '..\..')).Path
Set-Location "$root\work\github-publication"
$py="$root\.venv\Scripts\python.exe"
.\run_remaining.ps1 status
.\run_remaining.ps1 prepare
Write-Host "Qualification exit $LASTEXITCODE"
```

The optional prepare command runs verification then the development queue. It never invokes formal execution. For verification alone use the next command. Use development separately when running in stages. Every launch rechecks regressions and source. Running both verify and prepare repeats the regression gate.

```powershell
.\run_remaining.ps1 verify
.\run_remaining.ps1 development
```

Use a second shell in the same directory for monitoring or a pause request.

```powershell
.\run_remaining.ps1 status
.\run_remaining.ps1 pause
```

A pause takes effect between trials. Do not terminate the shell, workers or process tree to pause. Resume a paused development queue with development. When a queue is idle use summary for a fresh, hash-checked report. Status reads current reservation metadata without unsealing evidence. Summary and launch use the same exclusive lock.

```powershell
.\run_remaining.ps1 summary
Get-Content -Raw .\work\x33\batch\development\qualified.json
Get-FileHash .\work\x33\batch\development\qualified.json -Algorithm SHA256
```

**Review stop.** Check all 14 development records and the family gates, including the negative C4 control, independently observed process deaths, payloads, final model digests, voter observations and absence of unexpected exceptions. A reviewer must approve the exact SHA-256 printed after successful development. The following commands prompt for that already-reviewed hash. The source checksum is not a review token. No qualification hash exists yet. The token binds the review to a file, it does not authenticate the reviewer.

```powershell
$review=(Read-Host 'Paste the independently approved development SHA-256').Trim().ToLowerInvariant()
.\run_remaining.ps1 execute -Review $review
Write-Host "Formal exit $LASTEXITCODE"
```

After a controlled formal pause, supply the same approved hash. If the shell was closed, set the location and read the hash again. A failed, open or unsealed reservation needs independent analysis. Resume will not replace or skip it.

```powershell
.\run_remaining.ps1 resume -Review $review
.\run_remaining.ps1 summary
```

## Batch layout and gates

- Source identity lives in results/revision11/11_8b/mr33/prospective_review.json. Its SHA-256 is 46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175. The application overlay is in work/x33. Its parent archive and 229 derived source members remain pinned. The earlier prospective.json and prospective_initial.zip retain the pre-launch verifier before the C6 two-selection correction. Only the verifier, its preparation manifest selector and the regression test changed. No experimental runtime bytes changed between these two preparation identities.
- The wrapper uses the existing Python 3.12.10, Flower 1.40.0, grpcio 1.84.0, NumPy 2.5.4 and pytest 9.1.1 environment. It checks the registered worker installation, historical preflight, source and test identities, loopback ports and current working environment. TCP ports 23860, 23880–23884, 23931 and 23932 and UDP ports 23960–23964 must be available. The refusal port is selected separately. The historical preflight is invoked only with --preflight.
- Logs are under work/x33/batch/logs. The development and formal directories are separate. For each key, inspect its .reserved.json, started.json, ownership.jsonl, events, launcher.log, verified.json if produced, snapshot.zip when sealed, result.json and terminal.json. The result refers to raw material under work/x33/results/revision11/11_8b and work/x33/work/loopback-*. Never delete a reservation. Each trial uses its own Windows Job and empty-job check.
- The development sequence is smoke, C1, C4, C6, C13, D3, D5, D9, C14, L1, C11, C12, L2 and isolated receipt loss (lost). These are fresh prospective controls and must remain separate from the 28 formal slots. Development checks representative boundary, delivery and leadership mechanisms. A new case still requires its own actual trigger at formal execution. Family qualification is not evidence that each formal case will complete.
- C4 intentionally stops at one completed round. Every other planned completion requires five authorized checkpoints matching the same-seed healthy MR0 prefix. A failed verification or unexpected noncompletion stops the queue for review. Inspect the failure traceback and sealed evidence before drawing any scientific conclusion.
- Review results/revision11/11_8b/mr33/remaining.json for the ordered inventory. Confirm C11 before CF3, D6 and isolated loss before CF5, and L2 before CF6. Historical MR2, MR3 and C10 supply separate control evidence. The observed MR3 provisional timeout must stay visible.
- Allow roughly 30–65 minutes for 14 development controls and 60–125 minutes for 28 formal slots, plus several minutes per regression, preflight and sealing pass. These are planning allowances, not measurements of this batch. Earlier verified five-round runs took roughly 95–251 seconds, depending on the boundary. The previous N2 timeout remains excluded from that successful-run range and remains in the data. Slow workers, a failed qualification or manual review can extend the schedule. Do not shorten deadlines to meet an estimate.

## Regression and environmental evidence

The archived e0a76b443f924517b5216eeae96b6d19 verification logs show 68 focused, 543 standard and 543 strict passes. The 9a15d50dad824f1aac1c40c14df64010 execution logs show 68 focused, 543 standard and 543 strict passes again. Both historical gate checks found exit zero. Those are pre-extension results.

The final managed records are in results/revision11/11_8b/mr33/managed-f519024d.json with exact argument vectors and per-log hashes. Three non-overlapping focused invocations passed 5, 93 and 119 checks, including 25 new MR33 tests and real local TCP controls. Standard and strict collection returned identical sets of 568 node IDs. No native training was launched. The historical strict profile pytest_118b.ini retains four narrow dependency deprecation exceptions. No new warning exceptions were introduced.

A disposable fixture probe of tests/unit/test_checkpoint_backup.py::test_backup_includes_live_wal failed during temporary-directory handling. The session-finish traceback in fixture-377df58e.txt shows Windows error 5 on directory enumeration. No test assertion failure was established. An earlier shell redirection attempt created an empty focus log and failed to start Python due to a managed pipe denial. Subsequent direct Python subprocess logging succeeded. The managed Git wc.exe invocation exited 3221225794 with “couldn't create signal pipe, Win32 error 5”. Independent byte and AST counts verified 65 src modules, largest 249 lines and longest function 44. The PowerShell wrapper keeps wc and both complete suites mandatory. The managed session did not qualify the full suite.

The current native application and peer probes passed import, parse, inventory and port checks. The instrumentation, crash boundaries, restart handling and complete Windows worker lifecycle still need the ordinary qualification run. Any unobserved process exit, missing injection, unresolved member, contradictory prefix, failed source gate or unsealed attempt blocks continuation.
