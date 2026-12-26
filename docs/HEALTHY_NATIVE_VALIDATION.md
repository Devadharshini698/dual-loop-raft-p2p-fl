# Corrected healthy native Flower validation

## Verdict

**HEALTHY NATIVE VERIFIED — Both corrected native training rounds completed with real local Flower processes and sockets, and the required model, Raft, split and checkpoint integrity checks passed.** This is a **single-host Windows loopback** result without injected faults. It is not combined recovery, physical-machine tolerance or evidence that the failure classifier improves recovery.

## Environment and execution gate

The exact experiment command, run once from the repository root, was:

```powershell
& .venv/Scripts/python.exe run_loopback_flower_resume.py --raft-manifests --healthy-only --recovery-policy standard --peer-seed 42 --port 23860
```

It exited **0** and retained `work/loopback-b604191e/`. Filesystem creation and completion timestamps for the run are **2026-12-26 07:38:43–07:39:55 UTC**, as reported by the host filesystem. The Flower CLI reported two rounds in **40.13 s**. This is one run, without a confidence interval or a baseline comparison.

| Check | Observed result |
| --- | --- |
| Python | `C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts\python.exe`, Python 3.12.10 |
| Dependencies | Flower 1.40.0, NumPy 2.5.4, pytest 9.1.1; declared requirements compatible |
| Flower executable directory | `C:\Users\devad\Documents\Codex\2026-10-19\files-mentioned-by-the-user-working\.venv\Scripts` |
| Resolved entry points | `flower-superlink.EXE`, `flower-supernode.EXE`, `flower-superexec.EXE`, `flwr-clientapp.EXE`, `flwr-serverapp.EXE`, `flwr.EXE` — **all in the directory above** under the corrected launcher `PATH` |
| Application Control | The virtual-environment `flower-superexec`, `flwr-clientapp` and `flwr-serverapp` each exited 0 with `--help`. The native run then launched actual ClientApp workers without WinError 4551. No policy was disabled or bypassed. The earlier global-install failure remains in `work/loopback-e6bf0627/`. |
| Storage and ports | `work/` write probe passed; `127.0.0.1` ports 23860, 23880–23884 and 23960–23964 were available before the run and released afterward. |
| Configuration | 5 Raft voters, 5 Flower clients, seed 42, recovery policy `standard`, no scenario or injected faults; 90 train, 30 validation and 30 test examples per client; 6 features, 3 classes, 2 local epochs, learning rate 0.2. |
| Source | Local `HEAD` `167c1bf9a510ff5797fa7a9542520751be12d92c`; 237 pre-existing changed/untracked paths before this report. `provenance.json` contains per-source SHA-256 hashes. **HEAD alone does not identify the tested dirty worktree.** No commit or push was made. |

The prior Application Control denial was associated with a globally installed Flower child. The corrected launcher selected virtual-environment entry points. This run demonstrates that the current path works here; it does not establish the exact Windows policy rule or guarantee it works on another account.

## Execution stages and evidence

| Stage | Observed evidence | Result |
| --- | --- | --- |
| Five Raft peers and valid leader | Runner status printed node3 as `LEADER` and nodes1,2,4,5 as `FOLLOWER`; launcher waited for a quorum-confirmed leader. | PASS |
| Flower SuperLink and SuperNodes ready | Launcher checked their bound TCP listeners; logs show SuperLink on 23860 and five active SuperNodes. | PASS |
| Native workers and registration | `superlink.log` contains five SuperNode activations; `supernode*.log` records `flwr-clientapp` starts and actual train/evaluate messages. | PASS |
| Round 1 fit, evaluation, commit | `healthy.log` records five fit results, zero failures, five evaluate results, zero failures; committed Raft manifest index 0. Distributed validation loss **0.5661094235**, accuracy **1.0**. | PASS |
| Round 1 persistence | `completed_round` has logical round 1 with five distinct accepted receipts; `staged_round` retains the contribution payloads. The next round's base-model digest equals reconstructed round 1 parameters. | PASS |
| Round 2 fit, held-out evaluation, commit | Five fit and five evaluate results, zero failures; committed manifest index 1. Distributed test loss **0.3540471602**, accuracy **1.0**. | PASS |
| Final checkpoint | `checkpoint` records session `healthy`, round 2, Raft term 1, leader node3. Stored payload SHA-256 **`6ad81f5770eb7791de8b75dbc34299cdbe4b40ebf885d825122e01e73fe24791`** matches its journal and independent recomputation. | PASS |
| Process shutdown | `healthy` CLI exited 0; all 11 long-running Raft/Flower services were deliberately terminated by the harness and recorded Windows exit code 1. No recorded PID remained and all 11 local ports could bind again. This is **controlled cleanup, not graceful zero-code service shutdown**. | PASS for no orphans; graceful signal semantics not demonstrated |

The successful Flower trace is in `work/loopback-b604191e/healthy.log`; all service logs, `processes.json`, `healthy.db`, five Raft state files, `healthy-evidence.json` and `provenance.json` remain in that run directory. The log scan found **no** `Traceback`, `ERROR`, `WinError 4551` or `failed` line. The earlier failed run was not overwritten.

## Scientific and model integrity

The current `client_app.partitions` generator uses independent deterministic streams per peer and split. A fresh recomputation found **750 distinct feature rows across all five clients and all three splits**. Each client contributed 90 train, 30 validation and 30 test examples. The global class counts were:

| Split | Class 0 | Class 1 | Class 2 | Total |
| --- | ---: | ---: | ---: | ---: |
| Train | 153 | 168 | 129 | 450 |
| Validation | 58 | 57 | 35 | 150 |
| Test | 53 | 66 | 31 | 150 |

The second-round accuracy is explicitly tagged `split: test`; it is **not** the historical training-shard score. Reloading the saved checkpoint and evaluating the deterministic held-out test shards independently gave **150 correct of 150**, distributed across classes as 53/53, 66/66 and 31/31. The synthetic clusters are deliberately easy, so 1.0 accuracy is a health check of this workload, not a real-world generalization claim.

The initial model is zero-initialized. Reconstructing FedAvg from the five staged payloads yielded parameter norms **0.4599576319** after round 1 and **0.7522133156** after round 2, with different parameter digests (`2a516474…` and `99e2d848…`). The final checkpoint's parameter digest equals the reconstructed round 2 model. Thus actual model updates occurred.

The SQLite journal has exactly rounds **1 and 2**; each has **five unique client identities**. `healthy.log` reports **zero duplicate contributions received** in each round. All five Raft peers have the same committed prefix containing the two Flower manifests, as checked by `verify_loopback_recovery.audit_healthy`. The checkpoint's payload digest was checked against both the stored bytes and reconstructed model. This is evidence for at-most-once application in this healthy run, not a crash/retry stress test.

The run used five separate Raft UDP processes and Flower's SuperLink, SuperNodes and ClientApp workers over actual local sockets. `provenance.json` records `scenario: null`. No simulator or built-in Flower fallback supplied these outcomes. Raft's standard quorum rules were not changed by this validation.

## Failed stages, limitations and readiness

**No training or integrity stage failed in this run.** The previous run `work/loopback-e6bf0627` failed before the first client result with `OSError: [WinError 4551] An Application Control policy has blocked this file` and zero completed rounds; it remains preserved. The service exit codes of 1 reflect the runner's deliberate Windows termination after the successful CLI run. All processes and listeners were gone, but graceful zero-code service termination was not tested.

This single run does not test leader failure, Flower resubmission, duplicate retry under interruption, exact resumed-model equality, independent hosts or coordinator disk loss. The final accuracy is on seeded synthetic non-IID shards. A dirty worktree limits independent reproduction unless its source hashes and a reviewed source snapshot are retained.

**Ready to begin combined recovery validation:** the corrected healthy gate passed. The combined fault experiment must still be run separately against an equivalent same-seed healthy reference; no recovery success is claimed here.

## Reproduction and regression commands

```powershell
& .venv/Scripts/python.exe -m pytest -q
& .venv/Scripts/python.exe run_loopback_flower_resume.py --raft-manifests --healthy-only --recovery-policy standard --peer-seed 42 --port 23860
```

The regression command run in this validation returned **243 passed in 40.81 s**, zero warnings. All **55** `src` Python modules remain below 250 lines (maximum 249). Preserve the printed new `work/loopback-*` directory, including unsuccessful attempts, and run `verify_loopback_recovery.audit_healthy` against its path before using its metrics. Do not substitute the in-process SDK test for the native worker result.
