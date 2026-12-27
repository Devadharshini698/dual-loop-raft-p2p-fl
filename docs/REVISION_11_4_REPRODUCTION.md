# Revision 11.4 reproduction

Use the project Python 3.12 environment at `C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe`. From `work/github-publication`, run:

```powershell
$py = '..\..\.venv\Scripts\python.exe'
& $py -m pytest tests/unit/test_revision11_4_consensus.py tests/integration/test_revision11_4_comparisons.py tests/integration/test_revision11_3_relay.py -q -p no:cacheprovider
& $py run_revision11_4.py --pilot --output results/revision11/11_4/another_pilot
& $py run_revision11_4.py --output results/revision11/11_4/another_matched_run
```

The runner refuses to overwrite any nonempty output directory. It writes its manifest first and flushes each trial immediately. Preserve incomplete directories and failed rows. `pilot` uses one seed and four cases; the primary matched run uses five seeds, 24 cases and 13 arms (10 primary, 3 mechanism-isolation controls). Seeds 58000–58049 are reserved and must not be used for tuning. Each incomplete trial receives the predeclared 2200 ms restricted duration for paired summaries; completed-only durations are separately reported. The seed, source commit, Python/platform, treatment matrix, effect margins, and measurement method are in `manifest.json`.

The previous `results/revision11/11_4/matched` directory is an interrupted attempt stopped after source changed during execution. Its 320-row partial ledger is retained and is **not** used in analysis. The full analysis source is `matched_verified` (1560 completed trials). `analyze_revision11_4.py` creates the read-only witness-selection, traffic-category and factorial-interaction diagnostics (`diagnostics.json`); `--tails-only` generates `tail_summary.json` without rewriting the other analysis. `checksums.json` covers the runner-produced files, and `analysis_checksums.json` covers the first collected evidence package including diagnostics and environment. The tail summary was added afterward and is hash-checked separately in the final gate. The 123-file `source_snapshot.json` matched after execution. This is simulator evidence, not a native Flower or physical-device measurement.

For the mandatory complete suite, run from the repository in an ordinary authorized PowerShell session with a fresh writable pytest-only temp directory. The managed Codex terminal previously denied pytest fixture creation; do not count its progress indicators as a completed suite:

```powershell
$py = 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe'
$testDir = Join-Path $env:TEMP ('revision11_4_pytest_' + [guid]::NewGuid().ToString('N'))
& $py -m pytest -q -p no:cacheprovider --basetemp="$testDir" --tb=short
$LASTEXITCODE
```

Run the module/function budget check as described in `REVISION_11_4_CORRECTNESS_VALIDATION.md`. Commit locally only after the complete suite and all AGENTS.md gates pass. Do not push this revision without a separate publication decision.

The original UTF-16 independent verification log is preserved in `results/revision11/11_4/full_suite_independent.txt`, with a text-equal UTF-8 copy in `full_suite_independent_utf8.txt` for review; it reports **331 passed in 45.80 s**. The user identified the project virtual environment as the interpreter and separately confirmed **`$LASTEXITCODE = 0`**. The log itself does not record the executed flags or exit code; the command above is the reproducible procedure, and the distinction is documented in the correctness report. The failed managed-terminal launch is recorded in `full_suite_managed_status.md`; its empty redirected placeholders were removed.
