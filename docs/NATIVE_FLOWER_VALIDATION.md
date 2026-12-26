# Native Flower validation protocol

## Healthy gate

Start the peers, relay, SuperLink and SuperNodes using the [deployment guide](MULTI_HOST_VALIDATION.md). In the Flower 1.40.0 startup used here, the Runtime, Control and Fleet APIs share the configured SuperLink HTTP port. Set a run-local `FLWR_HOME`, create its `config.toml` and add the following profile, using the address and port from `lab.json`.

```toml
[superlink.validation]
address = "10.20.0.10:9092"
insecure = true
```

Submit against an empty run directory and use absolute paths. Example for three peers, with equivalent five- and seven-peer runs using `min-agreeing-peers=3` and `4` respectively and corresponding partition/client counts.

```bash
flwr run flowerapp validation --stream --run-config "num-rounds=2 num-partitions=3 min-training-clients=3 min-agreeing-peers=2 seed=42 experiment-id='validation-001' checkpoint-path='/lab/validation/validation-001/checkpoint.db' manifest-inbox='/lab/validation/validation-001/flower-inbox' raft-state-directory='/lab/validation/validation-001/raft-mirror'"
```

Align the absolute paths with the relay's output directory. Preserve the returned Flower run ID, both round logs, client training/evaluation sample counts, held-out test accuracy, accepted contribution identities, and checkpoint digests. The existing client uses separate deterministic non-IID training, validation and test splits. The application classifier and the local failure discriminator are separate. The synthetic task is for reproducible systems validation.

Require a majority-confirmed leader, worker startup, two completed journaled rounds and a matching committed manifest before starting recovery experiments. Verify the checkpoint with the collected peer logs. For matched repeats keep the client count, seed, partitions, initialization, eligible contributors, fault trigger and round budget fixed.

## Controlled fault matrix

| Case | Trigger and confirmation | Outcome to record |
| --- | --- | --- |
| Healthy | No injection, two rounds and successful client execution | Round times, held-out accuracy, unique contribution IDs, model digest |
| Planned restart | Stop and restart a voter with the same identity and disk at a recorded round boundary | Confirm old process exit, increased boot ID, prefix and encoder restoration |
| Temporary communication interruption | On an isolated host data interface issue timed loss, optionally 100% egress loss | Confirm `tc qdisc show` and independent peer observations; distinguish egress loss from full isolation |
| Delayed communication | Apply seeded delay and jitter on the data interface | Retain actual commands, qdisc state and packet/timestamp evidence |
| Leader replacement during FL | Stop the majority-confirmed active Raft leader after observing the target phase | Record task stage, confirmed successor, explicit resubmission if needed, repeated computation, exact digest |
| Checkpoint interrupted or commit acknowledgement lost | Use the existing local Flower fault hooks on an authorized execution host after the healthy gate | Require both the phase marker and process exit, verify replay or fail-closed outcome |
| Repeated retry | Resubmit the same manifest and verify the existing contribution retry regression; use comparable staged client receipts on a live Flower run | Count immutable accepted contribution IDs and completed logical round identities |

The existing controller supports planned restart for its configured systemd service and scoped netem on a dedicated data interface. Its default is a dry run. Example invocations for authorized lab hosts follow.

```bash
python -m physical_testbed.faultctl --config lab.json --run-id validation-001 --node-id node2 --apply crash --duration 2
python -m physical_testbed.faultctl --config lab.json --run-id validation-001 --node-id node2 --apply loss --percent 100 --duration 2 --seed 42
python -m physical_testbed.faultctl --config lab.json --run-id validation-001 --node-id node2 --apply delay --milliseconds 100 --jitter 20 --duration 2 --seed 42
```

The `crash` CLI operation above performs a service stop and restart, which is a planned interruption. For actual termination of a local leader process, the UDP pilot kills the process and verifies the exit and successor. For explicit Flower interruption cases, the repository's loopback runner offers `--raft-faults`, `--kill-before-aggregation` and `--kill-during-checkpoint` with `--raft-manifests`. Those hooks are local, with explicit runner-managed recovery. Repeat loss and delay scenarios only after confirming restoration. Keep each command, process exit, recovery attempt, timeout and missing artifact.

The current environment failed the healthy gate. The FL fault matrix has not executed. There is no measured client training recovery time, held-out accuracy or exact native Flower model comparison in this validation.
