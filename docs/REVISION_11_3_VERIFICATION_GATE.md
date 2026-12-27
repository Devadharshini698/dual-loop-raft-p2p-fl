# Revision 11.3: final regression verification

The independent ordinary Windows PowerShell run used `C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe` (Python 3.12.10). That environment reports NumPy 2.5.4, pytest 9.1.1, Flower 1.40.0 and grpcio 1.84.0. The native imports of grpc and Flower succeeded. The runner was outside the managed Codex terminal that had denied pytest-created temporary directories.

The user supplied the exact full-suite invocation from the independent session:

```powershell
& $py -m pytest -q -p no:cacheprovider --basetemp="$testDir" --tb=short
```

Here `$py` was the absolute virtual-environment executable above and `$testDir` was a fresh pytest temp directory. The original UTF-16 PowerShell output was copied byte for byte from `$env:TEMP\revision11_3_verification.txt` to `results/revision11/11_3/verification_independent_windows.txt`; both SHA-256 hashes are `F7BF2F0CC0B6BB1B157BD8774924C84A544C5F533AA15E96AB65B61A97C2AF8D`. It ends with **`323 passed in 46.01s`** and has no failure, skip or warning summary. The user separately confirmed that PowerShell printed **`$LASTEXITCODE = 0`** immediately after this run. The numeric exit code is a user-attested value, since the output file did not itself record it. A seven-test focused result of `7 passed in 1.12s` was also reported by the user; the earlier repository-focused relay and benchmark run independently recorded `38 passed in 7.48s`.

At verification, branch `revision11/prompt-11-3` was still based on `0ca2a614171ca787f1f59772cadcd9801371ebd6` with the Prompt 11.3 source changes uncommitted. The independent log's modification time was later than every `src/**/*.py`, `tests/**/*.py` and Prompt 11.3 runner/analysis file. Current source bytes match all 61 saved post-run source checksums. All four checksum-listed files in each of `pilot`, `matched`, `matched_final`, `matched_corrected` and `matched_verified` match. The final ledger has 510 distinct `(seed, case, method)` records, all retained and complete. These checks support that the tested source is the same current Prompt 11.3 source; the external PowerShell session did not record a separate pre-test test-file hash manifest.

`AGENTS.md` gate: all 60 `src` modules are below 250 lines (maximum 249); no function or method reaches 45 lines; the complete pytest suite reported 323 passes, no warnings and exit code 0. The new simulator relay did not alter Raft voting, quorum or log-matching rules. The core retains its Python/NumPy implementation and injected-clock design. **Final regression gate: GREEN within the documented single-host Windows test scope.**

Earlier managed-terminal failures are preserved in `verification_gate_single.txt`, `verification_gate_full.txt`, `verification_gate_status.md` and the other `full_suite_*` records. The 13-byte `full_suite_attempt.txt` is an incomplete shell capture (`Exit code:` with no value); it is preserved byte for byte and is not a test result. These records document an environment-specific temp-directory ACL failure, not a regression failure. The independent pass supersedes them for the completion gate; it does not establish native Flower relay or independent-machine correctness.
