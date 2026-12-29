# V2.1B prospective continuation amendment

Effective at the UTC timestamp in results/revision11/11_8b/continuation_v21b/amendment.json. This amendment applies only to the original V2.1 plan after the first seven slots. The original runner stops on every unsuccessful outcome. The formal protocol requires review and a verified smoke. This amendment permits passing the single reviewed 43-smoke-N2 runtime timeout once, following successful diagnostic qualification. The original failure remains in the denominator and the old runner remains stopped. Do not interleave the old runner.

## Scope and evidence

The original SHA-256 plan and progress ledger are pinned in original.json and linked from amendment.json. The frozen formal118b_verify.compare and run_revision11_8b_batch.validate require the same seed's verified smoke N0, including exact membership and tensors. The protocol describes N2 as a separate transport control. This exception to the smoke stop permits seed 43 C3/C9/C10 absolute outcomes and N0 model checks only. No paired healthy N2 timing or final model exists for seed 43. The diagnostic is excluded even if successful. A byte-identical reference copy in the new directory serves only as verifier input.

Run in the following order, each slot once. The machine-readable plan.json is checked against the complete frozen matrix.

| Seed | Ordered remaining arms |
|---|---|
| 43 | C3-N2, C9-N2, C10-N2 |
| 44 | smoke-N0, smoke-N2, C3-N2, C9-N2, C10-N2 |
| 45 | smoke-N0, smoke-N2, C3-N2, C9-N2, C10-N2 |
| 46 | smoke-N0, smoke-N2, C3-N2, C9-N2, C10-N2 |

Standard policy, five peers, five clients, five rounds, 90 examples each, all five required. Match application and peer seeds. Inject only at logical round two as frozen. Keep one direct send, at most one relay and the single explicit resubmission in crash cases. The 600 and 300 second submission limits remain unchanged. An additional post-execution writer observation limit cannot extend training.

## Procedure in ordinary PowerShell

From work/github-publication, run each line separately and inspect its output. Every launch command reruns focused, standard and strict checks plus the frozen preflight. The wrapper requires the project venv and existing flower_native_temp two levels up.

~~~powershell
.\run_v21b.ps1 verify
.\run_v21b.ps1 diagnostic
~~~

One diagnostic per invocation, up to three, each in a new attempt directory. Inspect the terminal record, runtime_10038 list, snapshots and worker logs. Stop for review on recurrence or any failure. A verified diagnostic is a tooling prerequisite only. It cannot repair a missing formal reference.

Only after review, explicitly start the remaining batch. Use a second ordinary PowerShell session in the same directory for status and pause.

~~~powershell
.\run_v21b.ps1 continue
.\run_v21b.ps1 status
.\run_v21b.ps1 pause
~~~

The pause marker stops dispatch at a slot boundary. Wait for the original wrapper to return. Avoid Ctrl+C, closing the terminal or powering off. Resume only between verified slots. After completion generate the timestamped summary.

~~~powershell
.\run_v21b.ps1 resume
.\run_v21b.ps1 summary
~~~

Outputs under work/ev21/results/revision11/11_8b/continuation_v21b include diagnostics/attempt-N, reservation records, per-key started, ownership, event, result, snapshot and terminal records. The first terminal links to the amendment and subsequent terminals link to their predecessor. Each key is reserved exclusively. Treat an orphan reservation as consumed pending review, even if launch cannot be confirmed. Never recycle a key. Status is advisory while a slot is open. Summary requires the batch lock. The local ledger is tamper-evident, without an external immutable store or signature.

Every new timeout, unexpected failure, rejected input, missing trigger, unsealed slot, changed file or failed verification blocks dispatch. A successful model comparison alone is insufficient. Preserve all evidence and review authorization, membership, receipts, model and crash proof before any further amendment. No auto-retry. A new infrastructure issue does not inherit the seed-43 exception.
