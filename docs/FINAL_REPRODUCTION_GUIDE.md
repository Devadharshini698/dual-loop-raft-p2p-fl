# Final reproduction guide

## Evidence tiers

1. **Virtual-clock simulator:** `results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6/trials.jsonl` contains every scheduled final trial. `results/final10/trials.csv`, `analysis.json`, `classifier-summary.json` and the analysis script are derived artifacts. The frozen design is `docs/FINAL_EVALUATION_PROTOCOL.md`; the source hash manifest is `results/final10/frozen-source-and-design.json`. These results can be inspected offline without executing faults.
2. **Single-host native processes:** `results/experiments/native_validation/native-matched-9.8e/runs/` holds original trial records. `audited-trials.csv`, adjacent `posthoc.json` files and `posthoc_crash_verifier.py` hold the separate measurement correction. Do not replace original outcomes with corrected files or hide the five pre-fault failures. Replication requires permitted local UDP and Flower worker processes, the configured Python environment and writable directories. These are not independent-machine measurements.
3. **Bounded formal:** `results/formal9_10/python-bounded.json` records the executed checker. `formal/DualLoopRaft.tla` and `.cfg` are unexecuted by TLC in the frozen environment.

## Verify without rerunning experiments

From the repository root, use the project virtual environment for tests and
claim checks. Use an **authoring** Python that has ReportLab 4.5.1 for figures
and PDF rendering; keep that optional package outside the lightweight core:

```powershell
& '..\..\.venv\Scripts\python.exe' manuscript/verify_claims.py
& '..\..\.venv\Scripts\python.exe' -m pytest -q
python manuscript/build_figures.py
python manuscript/render_pdf.py
```

`manuscript/build_figures.py` requires ReportLab 4.5.1 in the manuscript-authoring environment. `render_pdf.py` also needs Pillow 12.2.0 and Poppler's `pdftoppm`. On Windows environments where Python subprocess execution of `pdftoppm` is denied, pre-render the 13 vector figures from PowerShell, then run `render_pdf.py`:

```powershell
Get-ChildItem manuscript/figures -Filter '*.pdf' | ForEach-Object {
  $base = [System.IO.Path]::Combine($_.DirectoryName, $_.BaseName)
  & pdftoppm -f 1 -singlefile -r 145 -png $_.FullName $base
}
python manuscript/render_pdf.py
```

The temporary PNGs are ignored by Git. The editable manuscript is `manuscript/main.md`; `manuscript/main.tex` is generated with Pandoc. Tectonic LaTeX compilation was attempted again after network access was granted, but the required package bundle host refused the connection. `manuscript/main.pdf` is therefore an **offline ReportLab preview**, not a LaTeX-compiled manuscript. A permitted LaTeX installation can compile the `.tex` for venue formatting.

## Recreate analyses, if intentionally authorized

The final simulator design used seeds 18000–18029, conditions healthy/delay/asymmetric/crash/isolation and arms standard/witness/local/dual. `run_baseline_benchmark.py` and `results/final10/analyze.py` contain the run and analysis code; see the frozen protocol for exact settings, train/validation seed ranges and development-seed exclusion. Do not mix new runs into the frozen JSONL. Use a distinct output directory and preserve unsuccessful attempts. The 9.8E native design is `results/experiments/native_validation/native-matched-9.8e/plan.json`; it was run with `run_native_matched_evaluation.py --seed 101` through `--seed 105`, then separately audited. Running it again on a different host is a new study and may not reproduce exact timings.

## Archives and checksums

| Artifact | SHA-256 |
|:--|:--|
| `results/final10/source-snapshot-complete.zip` | `96f090b239ef85c3e399d4313b53bfeb4708b7df2e75b0739518b9331d091244` |
| `results/final10/evidence-complete-sanitized.zip` | `d201261681d4415725a211d5bc5aa2f1992e2195afc4d174ae4ec9ffd1962cda` |
| `results/final10/frozen-source-and-design.json` | `c6e93e5d577614c9581f921ec09b80fe10b499fb19558d2132364382b1458da1` |
| Final `trials.jsonl` | `5845f1087a2fcfc4fa3318df2fef029d467655264ee42a3fd7a3b3b489385b5f` |

`results/final10/source-snapshot-complete-manifest.json` and `evidence-complete-manifest.json` list member hashes. The native `source-snapshot-9.8e.zip`, evidence archives and their manifests are under `results/experiments/native_validation/native-matched-9.8e/`. The final source snapshot includes uncommitted reviewed work and is more authoritative than Git HEAD alone. Prior archive audits checked ZIP CRC and declared file hashes; a completely fresh dependency install was not tested.

## Environment and limits

Core runtime: Python 3.12.10, NumPy 2.5.4, pytest 9.1.1 in the recorded Windows environment; `requirements.txt` expresses compatible ranges. Native Flower used 1.40.0. The verified 270-test checkpoint and 55-module budget audit are recorded in `results/final10/regression-and-freeze.json`. Native execution used shared local SQLite and explicit Flower resubmission. WSL was access-denied in the previous probe; TLC was unavailable. Independent-host storage, coordinator disk loss and physical fault tolerance were not validated. No synthetic result should be relabeled as real network traffic.
