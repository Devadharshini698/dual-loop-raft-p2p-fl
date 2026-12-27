# Revision 11.6: reproduction and verification

Starting frozen source: `86c1ef1ab0fb8349154116e99938eaa29d898e9b` on `revision11/prompt-11-5`; analysis branch: `revision11/prompt-11-6`. This revision adds only analytical scripts, documents and derived JSON. No simulator trial was rerun and no model was trained. Historical ledgers remain under `results/revision11/11_4/` and `11_5/`. The scripts refuse to overwrite existing derived output; use a separate disposable copy to regenerate rather than deleting published evidence.

From the repository root, with the documented project `.venv` Python:

```powershell
$py = 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe'
& $py analyze_revision11_6.py
& $py analyze_revision11_6_controls.py
```

`analyze_revision11_6.py` reads only 11.5 development, validation and targeted `raw_trials.jsonl`; pairs I/J by seed and case and checks schedule IDs. `analyze_revision11_6_controls.py` reads only 11.4 `matched_verified/raw_trials.jsonl`; pairs L/K and C/M with the same schedule IDs, then bootstraps **five seed-block means**, not individual trial rows. RNG seed 116 is local to this descriptive interval calculation. The outputs contain source SHA-256 checksums and full block-level observations. [Checksums](../results/revision11/11_6/checksums.json) records input, script and derived-artifact hashes. Its raw-byte SHA-256 values describe this Windows working tree; use the additional LF-normalized SHA-256 values to compare text after a checkout that converts line endings. Reserved 58000–58049 and 61000–61049 seed populations were not read.

The repository's `AGENTS.md` mandates full `pytest -q` with zero warnings and `src` module/function size checks. The ordinary PowerShell run, using a fresh writable pytest base directory, reported **331 passed in 54.70 s**, **exit code 0**, no warnings or skips. Command:

```powershell
Set-Location 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\work\github-publication'
$py = 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe'
$testDir = Join-Path $env:TEMP ('revision11_6_pytest_' + [guid]::NewGuid().ToString('N'))
& $py -m pytest -q -p no:cacheprovider --basetemp="$testDir" --tb=short
Write-Host "Pytest exit code: $LASTEXITCODE"
```

This complete summary and exit code were supplied from the independent PowerShell session; there is no saved machine log for this particular invocation. The previously documented managed-terminal pytest temp-directory denial was not retried. No source code under `src/` changed in 11.6; the size gate was rechecked separately before commit. Analysis artifacts are simulator evidence, not native measurements. The available native evidence is cited from its original reports and was not re-executed.
