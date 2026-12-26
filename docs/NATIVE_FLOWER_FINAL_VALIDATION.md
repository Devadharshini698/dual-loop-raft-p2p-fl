# Final native Flower validation

The Linux pilot remains **NOT EXECUTED**. This session has no authorized Linux execution target. `wsl --list --quiet` returned `Wsl/E_ACCESSDENIED`. Docker selected `desktop-linux`, but its Linux engine pipe was unavailable. No independent Linux host was supplied. The retained Windows attempt remains a failed run. Flower started the ServerApp, Application Control denied the client worker with WinError 4551, and the checkpoint journal recorded zero completed rounds. The Linux gate was not replaced with a simulator or local mock.

[Environment probe output](../results/experiments/native_validation/environment-probes) · [Retained Windows worker log](../results/experiments/native_validation/flower-loopback-e6bf0627/supernode0.log) · [Windows ServerApp log](../results/experiments/native_validation/flower-loopback-e6bf0627/healthy.log)

## Reproduce on an authorized Linux machine

Run from the existing repository root on an authorized Linux host using Python 3.12.10. The selected versions match the existing runner environment. Choose unused local ports. All network endpoints for this single-host pilot bind to loopback.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.5.4 flwr==1.40.0 'pytest>=8,<10'
python --version
python -m pip show numpy flwr
python -m pytest -q
python run_loopback_flower_resume.py --raft-manifests --healthy-only --recovery-policy standard --peer-seed 42 --port 23860
```

The runner starts five separate Raft peers, a real Flower SuperLink, and five SuperNodes whose workers perform the existing client training and evaluation. Each client has deterministic disjoint train, validation and held-out test partitions. The healthy run must exit successfully with `healthy-evidence.json`, two journaled rounds, matching durable committed prefixes on all five voters, successful payload replay, a matching checkpoint SHA-256 and final held-out accuracy. Preserve the entire printed `work/loopback-*` directory, including logs, process IDs and exit codes, checkpoint, Raft state and provenance. On a failure, retain the same directory and leave the recovery gate closed.

The launcher now resolves installed Flower entry points from the active interpreter's script directory. It records process exits and errors on both successful and failed runs. If WinError 4551 appears in a worker log, it surfaces the policy error before waiting out the full healthy trial deadline. These launcher changes have been checked in the current environment; the Linux Flower process chain still needs an authorized execution.

## Matched recovery after the healthy gate

Once the healthy run succeeds, run both commands with the same dependencies, seeds, client set, initial application model and fault sequence. Each command reruns its own healthy reference on fresh state.

```bash
python run_loopback_flower_resume.py --raft-manifests --raft-faults --verify-missing-payload --recovery-policy standard --peer-seed 42 --port 23870
python run_loopback_flower_resume.py --raft-manifests --raft-faults --verify-missing-payload --recovery-policy witness --peer-seed 42 --port 23880
```

The existing recovery driver stages real Flower contributions for logical round two before the fault. It confirms the leader's uncommitted proposal, terminates the leader, restores a quorum, observes a successor commit, and terminates that successor. The driver also interrupts the Flower ServerApp after manifest commitment and before its model checkpoint. A new Flower submission with the same experiment and checkpoint completes reconciliation. Raft elects successors automatically when a quorum can communicate. Flower restart and resubmission are explicit runner actions.

Require consistent committed prefixes, two completed logical rounds, one accepted receipt per client per round, exact replay of the stored checkpoint, and the same final model and held-out accuracy as the same-seed healthy reference. Record fault-stage markers, process results, missing-payload rejection and `matched_resume_evidence.json`. Report the staged-payload replay as such. It does not establish recovery from accepted client uploads lost before durable staging. Use the process-crash rollback test coverage or the separate `--kill-during-checkpoint` native case if specifically testing a death inside the SQLite write transaction.

## Checkpoint recovery boundary

| Interruption | What is available and how it is recovered |
| --- | --- |
| A Raft leader process dies while the Flower coordinator is alive | The surviving quorum retains committed manifest metadata. The active Flower coordinator still owns the staged contribution tensors and checkpoint on its disk. Raft leadership can change without moving those files. |
| The Flower coordinator process dies, then restarts using the same durable disk | Explicitly resubmit the original experiment against the same checkpoint and applicable manifest evidence. Before acknowledgement, committed manifest plus surviving staged payloads can reproduce aggregation. After the SQLite transaction commits, the journal and checkpoint establish the completed logical round, even if the caller missed the response. Reconciliation checks contribution digests and replays FedAvg against the saved model. |
| The coordinator disk or host is unavailable | Raft peers retain the manifest only, with the session, logical round, base-model digest and contribution metadata and hashes. Those peers cannot supply the tensors or the checkpoint model. An independently stored and sufficiently recent SQLite backup may be validated and used for manual recovery after the former coordinator is fenced. Missing payloads fail closed. |

Manifest commitment authorizes local model application and precedes durable checkpoint completion. The ServerApp returns the aggregated model after the local journal and checkpoint transaction completes. The final model's payload checksum is stored locally. Consistency with the Raft manifest is established by reconstructing the model from verified contribution payloads. Loss of the coordinator disk is outside the intended fault model of this validation. No storage service, Raft algorithm or model architecture changed.

## Status

| Check | Status | Evidence |
| --- | --- | --- |
| Healthy native Flower training | NOT EXECUTED | Authorized Linux unavailable; historical Windows trial failed at worker startup before round one. |
| Native Raft leader replacement | PASS | Four prior separate-process, real-UDP loopback trials. Replacement during Flower training is unexecuted. |
| Native Flower training recovery | NOT EXECUTED | Requires a successful healthy run. Neither matched recovery arm ran. |
| Duplicate-safe retry | PARTIAL | Raft manifest retries and checkpoint/receipt regression tests passed. Native worker retry and resumed model application were not measured. |
| Process-crash checkpoint recovery | PARTIAL | SQLite rollback, saved checkpoint reopen and staged payload replay are covered by local tests. Native Flower restart through this gate is unexecuted. |
| Independent-host checkpoint recovery | NOT EXECUTED | No independent-host trial; Raft manifests alone do not preserve payloads after coordinator-disk loss. |

[Native protocol](NATIVE_FLOWER_VALIDATION.md) · [Previous measured results](NATIVE_EXPERIMENT_RESULTS.md) · [Checkpoint durability analysis](CHECKPOINT_DURABILITY_ANALYSIS.md)

Windows regression command `.venv/Scripts/python.exe -m pytest -q` passed **239 tests in 37.21 s with zero warnings**. All 55 core modules are below 250 lines. The tests cover the new healthy gate and distinguish final test accuracy from an earlier validation score.
