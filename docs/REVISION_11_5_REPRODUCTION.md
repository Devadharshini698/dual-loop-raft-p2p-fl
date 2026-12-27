# Revision 11.5: reproduction procedure

Use the project Python from the repository working directory `work/github-publication`. New result directories must be empty; runners refuse to overwrite existing artifacts. The exact treatment definitions, seeds, scenario list, source commit, margins, platform, measurement method and reserved seeds are recorded in each population's manifest. Development and validation are independent seed populations. `targeted` is a stress analysis, not a prevalence-weighted extension of the representative result.

```powershell
$py = '..\..\.venv\Scripts\python.exe'
& $py run_revision11_5.py pilot --output results/revision11/11_5/reproduction_pilot
& $py run_revision11_5.py development --output results/revision11/11_5/reproduction_development
& $py run_revision11_5.py validation --output results/revision11/11_5/reproduction_validation
& $py run_revision11_5.py targeted --output results/revision11/11_5/reproduction_targeted
```

The optional analyzers, `analyze_revision11_5_history.py` and `analyze_revision11_5.py`, and `verify_revision11_5.py` refuse to overwrite their recorded outputs; use a disposable copy without those generated files if recomputing diagnostics or verification. The new reproduction directories above have their own raw ledgers and checksums; the existing `verification.json` refers to the original four populations. Do not rerun the 1,736-trial benchmark merely to clear the pytest environment gate. The historical analyzer reads preserved 11.3/11.4 ledgers. Failed or incomplete rows are retained; the runner will not silently replace them. Source and evidence SHA-256 files are in `results/revision11/11_5/`.

For the mandatory full suite, use an ordinary authorized PowerShell session (the managed Codex terminal has a repeatable pytest fixture ACL failure):

```powershell
Set-Location 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\work\github-publication'
$py = 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe'
$testDir = Join-Path $env:TEMP ('revision11_5_pytest_' + [guid]::NewGuid().ToString('N'))
& $py -m pytest -q -p no:cacheprovider --basetemp="$testDir" --tb=short
Write-Host "Pytest exit code: $LASTEXITCODE"
```

Report the complete summary and exit code. Do not count a progress indicator without both. If a run is blocked, preserve its error output. A new reproduction directory has different manifest timestamp and may have a different commit after a local documentation commit; compare treatment and data outcomes, not raw manifest hash. These experiments use deterministic simulator virtual time, not actual socket traffic, native Flower relay or independent-machine measurement.
