# Revision 11.7: reproduction, provenance and verification

Starting parent: `ed53773b023d85972e4a56c59ccf4e6a74f8887c` on `revision11/prompt-11-6`. The analysis branch is `revision11/prompt-11-7`. Use the existing project `.venv` Python 3.12.10 with NumPy 2.5.4, pytest 9.1.1, Flower 1.40.0 and grpcio 1.84.0. The simulator's core needs only standard library and NumPy; no native Flower worker is launched by these experiments.

Each `run_revision11_7.py` phase writes its manifest **before** outcomes and refuses an existing output directory. Representative seeds were 63000–63005; stability 65000–65001; targeted 66000–66001. The final reserved seed ranges 58000–58049 and 61000–61049 were untouched. From the repository root in a fresh, disposable checkout:

```powershell
$py = 'C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe'
& $py run_revision11_7.py pilot
& $py run_revision11_7.py representative
& $py run_revision11_7.py stability
& $py run_revision11_7.py targeted
& $py analyze_revision11_7.py representative
& $py analyze_revision11_7.py stability
& $py analyze_revision11_7.py targeted
& $py analyze_revision11_7_cases.py representative
& $py analyze_revision11_7_cases.py stability
& $py analyze_revision11_7_cases.py targeted
& $py analyze_revision11_7_fault_windows.py representative
& $py analyze_revision11_7_fault_windows.py stability
& $py analyze_revision11_7_fault_windows.py targeted
& $py verify_revision11_7_evidence.py
```

The published representative raw ledger was generated before a **recorder-only** correction. Its pre-run manifest contains source SHA-256 hashes, and exact matching copies of the two later-changed recorder modules are retained in [source_at_run](../results/revision11/11_7/representative/source_at_run). To reproduce that raw file byte-for-byte, put those two saved modules into the corresponding `src/baselines/` paths **in a disposable checkout** before running representative. They must not replace the corrected current source in the working repository. The original [analysis.json](../results/revision11/11_7/representative/analysis.json) and raw ledger are preserved. The [analysis_corrected.json](../results/revision11/11_7/representative/analysis_corrected.json) is a transparent post-run interpretation of identical repeated committed entries. The corrected current recorder writes five unique `accepted` identities plus a separate repeated-log-entry count. All protocol decisions, schedules and model values in the original run are unchanged.

The first `pilot` predates source-hash recording and is retained only as an exploratory smoke artifact. `pilot_instrumented` records source hashes and matches the saved representative recorder sources. The stability and targeted manifests match the corrected current recorder. The final representative, stability and targeted analysis files check model integrity and matched initial blocks; older analysis files remain for correction provenance.

Each phase stores its exact manifest, session-level JSONL, round-level JSONL, contribution identities, fault events, analysis, per-case/round effects, fault-window proxies and phase checksums. [The evidence verification](../results/revision11/11_7/evidence_verification.json) checked expected session counts, phase/source hashes, contribution identity and conflicting payloads: all five phases passed, with 20 identical repeated log records in the representative phase. The original [pre-verification manifest](../results/revision11/11_7/evidence_manifest.json) is preserved; the [verified checkpoint manifest](../results/revision11/11_7/evidence_manifest_verified.json) covers the final documentation and ordinary PowerShell result. The files are deterministic simulator evidence, not native socket or disk measurements. New artifact generation refuses overwrite; keep the original failed/uncorrected outputs for inspection.

Focused regression command:

```powershell
& $py -m pytest -q -p no:cacheprovider tests/integration/test_revision11_7_multiround.py --tb=short
```

The final focused result was **16 passed in 6.51 s**, exit code 0. A managed-terminal full-suite attempt with a new `--basetemp` inside `results/revision11/11_7/` produced pytest temporary-directory setup errors and crashed during pytest session cleanup with `PermissionError: [WinError 5]`; it exited 1 **without a valid final test summary**. The progress indicators are not counted as a pass. The independent ordinary PowerShell run used the same project interpreter, `-q -p no:cacheprovider`, `--tb=short` and a fresh writable `--basetemp` under `$env:TEMP`. Its user-supplied output reports **347 passed in 58.51 s**, exit code **0**, with no skipped tests or warnings reported. This is preserved in [verification_ordinary.json](../results/revision11/11_7/verification_ordinary.json); no separate machine-generated log was supplied. The 331-test 11.6 baseline also passed with exit code 0. No regression assertion was weakened. The mandatory AGENTS.md full-suite gate is green for the tested source; subsequent changes are documentation and manifest generation only.
