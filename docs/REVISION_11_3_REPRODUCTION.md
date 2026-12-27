# Revision 11.3: reproduction and verification status

Use branch `revision11/prompt-11-3` from base `0ca2a614171ca787f1f59772cadcd9801371ebd6`. From `work/github-publication` on Windows PowerShell, the repository's shared virtual environment is two directories above:

```powershell
..\..\.venv\Scripts\python.exe -m pytest tests/integration/test_revision11_3_relay.py tests/integration/test_baseline_benchmark.py -q -p no:cacheprovider --basetemp .pytest-revision11-3-final-focused
..\..\.venv\Scripts\python.exe run_revision11_3.py --pilot --output results/revision11/11_3/my_pilot
..\..\.venv\Scripts\python.exe run_revision11_3.py --output results/revision11/11_3/my_matched
..\..\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp .pytest-revision11-3-full
```

The runner refuses to overwrite a nonempty output directory. `manifest.json` is written before trials, then `raw_trials.jsonl`, `summary.json`, `paired.json` and checksums. `analyze_revision11_3.py --root results/revision11/11_3/matched_verified` reads the final raw ledger and emits per-category accounting and selected traces. Seeds 56000–56005 are distinct from Revision 11.2 seeds 55000–55019. The output manifest records Python, OS, Git base commit, configuration, seed list, source and measurement method. This is deterministic simulated Raft/FedAvg with two transport hops, **not** native Flower or independent-machine evidence.

Focused repository result: **38 passed in 7.48 s**, zero warnings. Pilot: 35 trials; final matched matrix: 510 trials. The independent ordinary Windows PowerShell run of the complete suite reported **323 passed in 46.01 s**, with no warnings, and the user confirmed `$LASTEXITCODE = 0`. The exact interpreter, dependencies, command and copied raw log are recorded in `docs/REVISION_11_3_VERIFICATION_GATE.md`. Earlier managed-terminal attempts remained blocked by the `tmp_path` ACL failure; their complete output is preserved in `results/revision11/11_3/full_suite_current_attempt.txt` and `verification_gate_full.txt`. Progress indicators from those failed attempts are not counted as passed tests.

The experimental manifest lists the *pre-commit* base SHA, since provenance was fixed before execution. `matched_verified/source_checksums_postrun.json` records the SHA-256 of the runner and all 60 `src` modules after the run; it is explicitly a post-run capture, not a pre-run attestation. Source and result checksums should be verified before publication; this branch has not been pushed. The preliminary `matched`, `matched_final` and `matched_corrected` outputs are preserved as instrumentation/scenario-definition checkpoints; `matched_verified` contains both corrected scenarios and the accounting used in conclusions. Original Prompt 11.1/11.2 results were not overwritten.
