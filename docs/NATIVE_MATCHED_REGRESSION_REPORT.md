# Prompt 9.8E regression and artifact checks

Execution environment: Windows 11, project `.venv`, Python 3.12.10, NumPy 2.5.4, Flower 1.40.0 and pytest 9.1.1. Source revision: `bce5a26076c93eb5b1ab252dd92a69e1ba2597a2` plus the local uncommitted source captured in the study snapshot. Trial seeds, order, commands and result paths are in the [frozen plan](../results/experiments/native_validation/native-matched-9.8e/plan.json) and each immutable `trial.json`.

| Check | Executed command or method | Actual result |
| --- | --- | --- |
| Full regression suite | Project `.venv` Python `-m pytest -q` | **270 passed in 42.51 s**, zero warnings |
| Trial/source freeze | `run_native_matched_evaluation.py --plan-only` after all trials | Frozen 40-trial plan and source hashes matched |
| Module size | Count every `src/**/*.py` | 55 modules, maximum 249 lines, none at or over 250 |
| Function size | AST spans of every `src` function/method | None at or over 45 lines |
| Original native records | Count original `trial.json` | 40 attempts: 17 verified, 23 failed |
| Independent measurement audit | Run study `posthoc_crash_verifier.py` then `posthoc_summary.py` | 18 original verifier false negatives corrected separately; 35 verified, five real pre-fault failures |
| Archive integrity | SHA-256 and ZIP CRC versus manifests | Raw evidence: 2,897 entries; source: 244; posthoc: 22; all archive hashes and CRC checks passed |

The complete 40-trial execution was finite and predeclared. No failed Flower attempt was retried or replaced. The original exact-name verifier results remain in place beside the posthoc PID-based correction. The five remaining failures and their stage-specific controller errors are detailed in [the results report](NATIVE_MATCHED_EVALUATION_RESULTS.md). Flower worker startup and first-round checkpoint failures show that native execution reliability is not perfect even though all regression tests passed. No physical multi-machine test was run.
