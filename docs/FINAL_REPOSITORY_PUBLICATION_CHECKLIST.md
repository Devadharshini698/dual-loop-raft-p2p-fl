# Final repository publication checklist (changes since `bce5a26`)

## Reviewable change groups

- [ ] **Native integration and tests:** review modified `physical_testbed/`, native runners, checkpoint/recovery helpers, `src/baselines/` and new/modified tests. Confirm Raft voting, majority commit and log matching were not relaxed.
- [ ] **Experiment scripts and reports:** review 9.8C–E native intervention/matched-evaluation scripts and reports, Prompt 10 simulator analysis, formal traceability and statistical/ablation verdicts. Preserve original native verdicts and separate posthoc corrections.
- [ ] **Raw and derived results:** retain all 600 final simulator rows, all 40 native attempts including five pre-fault failures, separate source snapshots, per-file manifests and bounded-formal output. Keep exploratory and historical runs labelled; do not silently delete them.
- [ ] **Manuscript package:** include `main.md`, `main.tex`, clearly marked offline-preview `main.pdf`, the 13 vector figures, bibliography, metadata snapshot, claim checker, reproduction guide, ledger and novelty matrix. Keep generated PNGs and renderer scratch folders out of Git.
- [ ] **Source and disclosure:** compare staged paths with the frozen 175-source manifest; check ZIP SHA-256/member checksums and scanned archives; check for credentials, private keys, personal paths, `.venv`, `__pycache__`, and temporary files. The healthy-validation Markdown now uses `<PROJECT_ROOT>` placeholders.
- [ ] **Regression:** run the project `.venv` command `& '..\..\.venv\Scripts\python.exe' -m pytest -q`, `python manuscript/verify_claims.py`, and the src module/function budget audit in the final staged worktree. Do not use the globally installed Python for the Flower tests.
- [ ] **Publication:** verify local author/committer `Devadharshini S <sdevadharshini698@gmail.com>`, confirm remote `main` still descends from `bce5a26`, push without force, and compare remote SHA with the published local commit.

## Manuscript submission tasks after repository publication

- [ ] Have the supervisor review scope, novelty and every key inference against the claim ledger. The 12 named citation metadata records are checked, but the literature survey is not systematic.
- [ ] Apply the target journal's template and compile `main.tex` in a functioning LaTeX installation. The current `main.pdf` is an offline content preview, not LaTeX output.
- [ ] Inspect all typeset figures/tables and perform the journal's final bibliography/style checks. Do not claim physical-machine durability, automatic Flower failover, ML recovery superiority or a complete formal proof.

The researcher explicitly authorized committing and publishing this reviewed repository update in the final editorial request. This checklist records review requirements; it does not itself claim that Git publication has completed.
