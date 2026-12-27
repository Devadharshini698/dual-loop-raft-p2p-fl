# Revision 11.2: reproduction, failure record and decision

## Provenance and populations

Work started on local commit `3892ee493440f39ac63f0dd137fad17592d5e701` and branch `revision11/prompt-11-2`. The run configuration was written before outcomes were examined. Python 3.12.10, NumPy 2.5.4, pytest 9.1.1 and installed Flower 1.40.0 were available in the project virtual environment. Flower was **not** run for these simulator-only experiments. No native or physical measurements were generated. The exact runtime platform, Git starting commit, threshold, seed blocks and scenario names are in `results/revision11/11_2/development-52000-55019-v2/configuration.json`.

| Population | Complete seed blocks | Role |
|---|---|---|
| 52000–52049 | 50 | Train all M0–M7 models; each entire seed belongs to one of five peers |
| 53000–53014 | 15 | Validation-only temperature fitting and immediate encoder-transfer diagnostics |
| 54000–54029 | 30 | Independent classifier and label-quality development evaluation |
| 55000–55019 | 20 | Seven-scenario matched operational recovery |

These are **development** populations. They are disjoint by seed block and have not been tuned against final confirmatory outcomes. Ground truth is used for offline scoring and only the explicitly labeled M6/M7 diagnostic training. `prediction_ledger.jsonl` contains held-out per-observation probabilities; `trials.jsonl` contains all 840 attempted operational runs. No unsuccessful scientific trial was discarded.

From the publication worktree root, run:

```powershell
..\..\.venv\Scripts\python.exe -m pytest tests/integration/test_revision11_1.py tests/integration/test_revision11_2.py tests/unit/test_self_labeler.py -q -p no:cacheprovider
..\..\.venv\Scripts\python.exe run_revision11_2.py --output results/revision11/11_2/my-new-run
..\..\.venv\Scripts\python.exe -m tools.analyze_revision11_2 results/revision11/11_2/my-new-run
..\..\.venv\Scripts\python.exe -m tools.revision11_2_budget_match results/revision11/11_2/my-new-run
..\..\.venv\Scripts\python.exe -m tools.finalize_revision11_2 results/revision11/11_2/my-new-run
..\..\.venv\Scripts\python.exe -m pytest -q
```

Use a **new output directory**: artifacts are created exclusively, never silently overwritten. Repeating this deterministic experiment on another machine may change CPU timing but should reproduce simulated protocol outcomes with compatible dependency versions. The helper computes paired intervals, encoder-transfer diagnostics and election-attempt context from saved data. A `--summarize-existing` runner option can reconstruct a failed summary from an intact trial ledger without rerunning or excluding trials.

`artifact_manifest.json` records SHA-256 for 30 saved artifact files and 12 current reconstruction sources; all artifact hashes were verified against the staged Git bytes. Windows-generated JSONL line endings were normalized to LF for publication without changing any event values. The superseded pre-normalization manifest is retained and labeled. The base Git commit is recorded with `git_dirty=true`, so it does **not** alone identify the exact uncommitted run source. The raw-trial algorithm modules remained unchanged after the run, but summary and provenance code was repaired after the ledger was written. This provenance limitation should be resolved by a clean source-bound rerun before any publication-scale claim.

## Actual execution and environment issue

The focused revised regressions passed: `tests/integration/test_revision11_1.py tests/integration/test_revision11_2.py tests/unit/test_self_labeler.py` produced **28 passed**. The micro-overhead benchmark passed alone in 0.19 s test time on the latest rerun. All `src/**/*.py` modules are below 250 LOC and all functions below 45 LOC by AST inspection.

The full suite was attempted with unique workspace-owned test directories and process-local `TEMP`, `TMP` and `TMPDIR`, plus explicit `--basetemp`. Pytest still creates mode-0700 temporary directories that the managed Windows sandbox refuses to enumerate (`PermissionError [WinError 5]`), including at session cleanup. The earlier verbose attempt observed **232 passed, 56 setup errors and one strict microbenchmark failure under suite load** before pytest's cleanup exception prevented a normal summary. The latest normal `python -m pytest -q --tb=line -p no:cacheprovider` attempt completed with **237 passed, 56 setup errors and zero assertion failures**; its same access denial occurred under the default pytest temporary root. It is **not** a clean full-suite pass. No security protection, standard-library behavior or test assertion was changed. Local full logs are retained in ignored scratch; `results/revision11/11_2/run_failures.json` preserves the failure summary. Run `python -m pytest -q` from an authorized ordinary terminal to resolve the verification gate.

The first experiment runner attempt stopped after data collection due a validation-dictionary `KeyError`; the second wrote all 840 trial rows but failed only while serializing an `np.int64` summary count. Both partial attempts are retained and named. The count conversion was fixed, and the summary was regenerated from the original trial ledger. A later audit caught that the initial probability summary included evidence-ineligible predictions; that summary is archived and the corrected summary uses only correlated, two-positive, agreement-eligible decisions. These are analysis/runner defects, not omitted bad outcomes.

## H1–H5 development verdicts

| Hypothesis | Verdict | Basis |
|---|---|---|
| H1: improved supervision without unacceptable coverage loss | **Contradicted** | V2 resolved accuracy .819 vs legacy .651, but coverage .494 vs .989 and correct labels per candidate .405 vs .644; permanent-crash coverage remains zero in its scenario. |
| H2: corrected supervision improves held-out classification | **Contradicted for dual; no local gain** | The equal-candidate supplementary study gives V2-minus-legacy dual macro-F1 −.063 [−.084,−.043] and local −.017 [−.047,.012]. The primary unequal-coverage comparison also shows no reliable NN gain. This is a development, not confirmatory, conclusion. |
| H3: encoder sharing adds benefit | **Inconclusive overall** | V2 dual improves paired held-out macro-F1 by .024 [.008,.040] versus V2 local, but legacy dual is worse, immediate installation effects vary, and recovery has no corresponding advantage. |
| H4: better classification improves recovery decisions | **Contradicted in this cohort** | V2 local installed zero timers and V2 dual seven, against 32 for each legacy ML arm and 66 for witness-only; V2 online produced zero new labels. |
| H5: ML adds application value over witness-only | **Contradicted in this cohort** | All methods complete with the same easy application accuracy, while witness-only has faster fault-only median checkpoint completion and zero unnecessary handovers. ML adds pretraining cost. |

These are bounded development conclusions, not universal null results. The logistic model scored macro-F1 .743 on the held-out corpus versus V2 neural .626/.651, but was not integrated into the operational trial interface. Native classifier transfer and physical multi-machine behavior remain unverified by this phase. For the current manuscript, the AI discriminator should be a **supporting experimental contribution**, not a claimed source of operational superiority. Prompt 11.3 should proceed only after an untouched confirmatory population and a clean authorized full-suite run; it should preserve these negative findings rather than tune them away.
