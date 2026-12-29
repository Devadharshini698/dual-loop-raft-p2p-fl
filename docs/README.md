# Source and evidence guide

[Project overview](../README.md) · [Native audit](../results/revision11/11_8b/final/FINAL_EXPERIMENTAL_AUDIT.md) · [Hypotheses and invariants](../results/revision11/11_8b/final/FINAL_HYPOTHESIS_VERDICTS.md)

## What to use

| Question | Starting point |
|---|---|
| Did a specific run complete? | [Run ledger](../results/revision11/11_8b/final/FINAL_RESULTS.csv). Keep both the original and assessed statuses. |
| Which updates entered a checkpoint? | [Rounds](../results/revision11/11_8b/final/data/rounds.csv), [members](../results/revision11/11_8b/final/data/members.csv) and [receipts](../results/revision11/11_8b/final/data/receipts.csv). Include the run identifier in joins. |
| Why do 369 Raft positions represent 367 checkpoints? | [Audit](../results/revision11/11_8b/final/FINAL_EXPERIMENTAL_AUDIT.md). D10 round 5 and C12 round 2 each had two positions for one logical membership. |
| What did recovery require? | [Client persistence](REVISION_11_8B_CLIENT_PERSISTENCE.md), [restart design](REVISION_11_8B_RECOVERY_ARCHITECTURE.md) and [limits](../results/revision11/11_8b/final/FINAL_LIMITATIONS.md). |
| What remains uncertain? | [H42 and safety decisions](../results/revision11/11_8b/final/FINAL_HYPOTHESIS_VERDICTS.md). A lookup can return unknown or rejected. Only pending and committed are durable client states. |

## Implementation map

- [Flower configuration](../flowerapp/pyproject.toml) and [server coordination](../flowerapp/dual_loop_flower/server_app.py). The general example defaults to N0 with empty persistence paths. A zero minimum training-client setting falls back to the configured agreement minimum of three. The formal study required five clients, three agreeing reports and manifest-backed checkpoints. Running the default app does not reproduce that setup.
- [Contribution records](../flowerapp/dual_loop_flower/receipts.py), [delivery](../flowerapp/dual_loop_flower/native_delivery.py) and [client recovery](../flowerapp/dual_loop_flower/recovery_study.py). N0 uses ordinary Flower. N1 sends directly. In N2 a transport error permits one extra relay attempt per fit call.
- [Manifest staging and authorization](../flowerapp/dual_loop_flower/manifest_commit.py) and [checkpoint transaction](../flowerapp/dual_loop_flower/checkpoint.py). The replicated log retains membership. Recovery depends on surviving local payloads and a single coordinator writer.
- [Instrumented server](../evidence_v2/server_app.py) and [multi-round instrumentation](../mr3a/overlay.py). Study runners used versioned copies and overlays. See the frozen provenance before attributing a historical run to any current file.

## Public verification

The [published snapshot](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/c145dc28340fb423028d78210137e98c27458565) contains a derived evidence export. The [frozen guide](../results/revision11/11_8b/final/FINAL_REPRODUCIBILITY.md) records the earlier working HEAD at audit time. Its original-archive sections refer to private worktrees and are unnecessary for checking the public export.

1. Run `python -B tools/verify_publication.py` from this checkout. It reads the published data only. It checks the expected file list and totals without reconstructing model arrays.
2. For historical identities and numerical checks, use the [guarded verification sequence](ENGINEERING_MAINTENANCE.md#read-only-verification) with assertions enabled on a clean, exclusively controlled checkout. Stop if the publication check fails. The frozen numerical script alone can prefer unlisted loose JSON over its published compressed counterpart.
3. The original verifier checks the raw bytes of regenerated NumPy ZIP archives in addition to numerical model contents. Windows and Linux may encode different ZIP creator metadata. If a comparison fails, report the failing check separately. Preserve the original bytes and do not rewrite the hashes.

## Simulation and early studies

| Milestone | Scope |
|---|---|
| [Failure classifier](REVISION_11_2_CLASSIFIER_COMPARISON.md) and [operational evaluation](REVISION_11_2_OPERATIONAL_EVALUATION.md) | Separate simulator studies. Standard Raft and the shared model each had six unnecessary handovers in 140 trials per policy. |
| [Forwarding policy comparison](REVISION_11_5_RESEARCH_VERDICTS.md) | Simulated policy simplification and communication costs |
| [Multi-round forwarding](REVISION_11_7_RESEARCH_VERDICTS.md) | Simulated five-round sessions |
| [Native relay pilot](REVISION_11_8A_RESEARCH_VERDICTS.md) | Early single-host study, outside the 70 formal configurations |
| [Native recovery study](../results/revision11/11_8b/final/FINAL_EXPERIMENTAL_AUDIT.md) | Evidence of membership, publication and recovery across the 70 configurations |

## Historical materials

The [original README](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/c145dc28340fb423028d78210137e98c27458565/README.md) preserves legacy setup and demonstration commands. The [original Observatory launcher](../run_observatory.py) defaults to port 8501. Use the [current research dashboard](../dashboard/README.md) on port 8512 for the recorded evidence and guided presentation. The two launchers have separate UI builds.

The [early manuscript](../manuscript/main.md) covers an earlier research phase. The [interim experiment plan](REVISION_11_8B_REMAINING_EXPERIMENTS.md) predates closure. Historical instructions, test counts and draft claims apply to their own versions. The final native audit supersedes interim counts. No further runs are needed to inspect the public records.

Other historical paths include [the earlier demonstration](../outputs/FINAL_DEMO_SCRIPT.md), [the prior submission decision](../outputs/FINAL_SUBMISSION_AUDIT.md) and [the older native validation draft](../outputs/current_manuscript/Manuscript_Native_Validation.tex). Their filenames reflect their status at the time. Use the native audit for current experimental findings.
