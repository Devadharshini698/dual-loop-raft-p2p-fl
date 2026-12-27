# Revision 11.4 correctness and verification gate

Focused tests cover pre-election term preservation, quorum isolation, stale/duplicate response matching, candidate log freshness, recent healthy leader protection, actual crash recovery, CheckQuorum majority loss and same-term step-down, matched initial state, duplicate-safe contributions, forwarding budget and transport accounting. The existing 11.3 relay suite remains included. No test requires the proposed arm to outperform another arm.

The initial focused command was:

```powershell
& '..\..\.venv\Scripts\python.exe' -m pytest tests/unit/test_revision11_4_consensus.py tests/integration/test_revision11_4_comparisons.py tests/integration/test_revision11_3_relay.py -q -p no:cacheprovider --tb=short
```

It returned exit code 0: **38 passed in 20.51 s**, zero reported warnings. The pilot runner completed **52 simulated trials**. The authoritative full matched run returned exit code 0 with **1560/1560 complete** trials. Every trial preserved committed-prefix consistency, exact reference-model digest and zero duplicate model application. All 120 seed–scenario schedule IDs matched across the 13 arms. The 123-file SHA-256 source/test snapshot had **zero mismatches** after the run, and the run-generated evidence checksums matched. The earlier interrupted 320-row attempt is retained but excluded.

The final LOC/AST check found **62 `src` Python modules**, a maximum of **249 lines**, none at or above 250 lines and no function at or above 45 lines. The required full suite is `pytest -q` with zero warnings, using the project interpreter and a fresh writable pytest-only `--basetemp` in an ordinary authorized PowerShell session if the managed terminal repeats its known temp-fixture ACL denial. A progress indicator without a final summary and exit code does not satisfy this gate.

The managed terminal's full-suite attempt did not launch Python: its local `dotnet` pipe returned **Access denied**. Its two zero-byte redirected placeholders were removed during commit-content review; they were not a pytest log or process exit code. `results/revision11/11_4/full_suite_managed_status.md` retains the terminal-tool error.

The independent ordinary Windows PowerShell log was copied byte-for-byte to `results/revision11/11_4/full_suite_independent.txt` (original UTF-16 SHA-256 `51f0fc55a487c8dfe00c74b1123b8ceed1f72208a1c069bbc3de1a367040f6eb`). A decoded UTF-8 copy, `full_suite_independent_utf8.txt` (SHA-256 `6bcb94b3fd621970879d80d3a99cd16d44497d68047adfe0ba3af1faf83f8ca2`), was checked for text equality. It contains the complete progress and final summary **331 passed in 45.80 s**, with no reported failures, errors, skips or warnings. The user confirmed that the run used the project `.venv` Python and that PowerShell reported **`$LASTEXITCODE = 0`**. The log itself does not embed the exact command or exit code; the exit code is a separately supplied user confirmation. The 123 source/test/runner files matched their pre-experiment SHA-256 snapshot and none was modified after the independent log's UTC timestamp. The 1,560-row ledger has 1,560 unique keys, 120 matched blocks of 13 arms, and zero schedule/model mismatch, prefix conflict, model-digest mismatch or duplicate application. All 7 runner, 10 collected-analysis and 2 post-analysis checksum entries matched. **All AGENTS.md acceptance gates are green.**

Measured prefix consistency and duplicate-model checks in trials are bounded empirical invariants, not a proof of full Raft correctness. PreVote/CheckQuorum variants are simulator-only and do not validate native process recovery.
