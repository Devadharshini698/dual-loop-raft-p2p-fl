# Independent-machine validation

**Research scope decision (Prompt 9.10): independent physical-machine experiments are intentionally deferred.** This file is an unexecuted deployment guide. No template or localhost run establishes independent-machine durability. The current authoritative single-host results are in [Prompt 9.8E](NATIVE_MATCHED_EVALUATION_RESULTS.md). The earlier Windows capability probe returned `WSL/E_ACCESSDENIED`; do not alter security controls to run this guide.

Use [three](../physical_testbed/configs/multi-host-3.json), [five](../physical_testbed/configs/multi-host-5.json) or [seven](../physical_testbed/configs/multi-host-7.json) voters. These are deployment templates. Only single-host loopback trials have executed. For independent-machine evidence, run one voter and one Flower SuperNode per host or VM, with separate writable local disks. Record which VMs share a physical host.

## Setup

Use a permitted Python environment on each host. The pilot used Python 3.12.10, NumPy 2.5.4 and Flower 1.40.0. On Linux or authorized WSL2, create a virtual environment and install the tested package versions.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.5.4 flwr==1.40.0 "pytest>=8,<10"
```

On Windows, activate with `.venv\Scripts\Activate.ps1`. The Python entry points resolve Flower executables in the active interpreter's environment. WSL is suitable only where administrators allow the execution environment and peer networking. The environment used for this pilot denied WSL access.

Copy the same repository revision and edited topology to every host. Substitute reachable IPv4 addresses, permitted UDP and Flower ports, contiguous partition IDs starting at zero, the SSH account and the actual fault interface. Use an isolated data network for the explicit insecure Flower startup shown here. Keep SSH management traffic on a separate interface before using netem. Provision writable state and evidence roots for the Raft service account and read access for the corresponding local Flower worker. The same paths may be used on independently mounted local disks. Do not mount a shared state directory. Configure authenticated SSH with verified host keys for the controller and read-only evidence access where practical.

Use a unique, identical run ID everywhere for each trial. Preserve that ID across restarts of that trial. Files go to `state_root/<run-id>/<node-id>/` for Raft state, the per-node learning checkpoint and the manifest inbox. Controller Flower checkpoints and staged contribution payloads stay on its own local disk. Standard and witness comparisons should change only `recovery_policy` in the JSON. The templates disable encoder exchange for this comparison. To test learned encoder exchange, set `share_encoder` to true in a separate treatment.

## Launch

On each voter, with its own node identity, start both commands in separate terminals. Redirect each process's output to a distinct run log and retain its PID and exit code.

```bash
python -m physical_testbed.node --config lab.json --node-id node1 --run-id validation-001 --seed 42
python -m physical_testbed.validation_start supernode --config lab.json --node-id node1 --run-id validation-001 --insecure
```

On the controller, start the SuperLink and relay in separate terminals. Adjust the SSH working directory and config location for your hosts. A legacy localhost manifest environment variable is unnecessary for this configuration.

```bash
python -m physical_testbed.validation_start superlink --config lab.json --run-id validation-001 --database validation/validation-001/superlink.db --insecure
python -m physical_testbed.multi_host relay --config lab.json --remote-repo dual-loop-raft-p2p-fl --remote-config lab.json --run-id validation-001
```

Use the steps in [Native Flower validation](NATIVE_FLOWER_VALIDATION.md) for the two-round submission. The controller relays manifest requests over SSH to all local inboxes and polls durable Raft states into its own mirror. Only a Raft leader proposes a manifest; the Flower strategy waits for a matching committed prefix. SSH failure is logged per host, while previous verified committed entries remain readable. Keep compaction disabled in this validation mode. The relay polls whole state files, so include its traffic and latency separately in measurements.

## Time and evidence

Use PTP or NTP if available and record each host's estimated UTC offset and uncertainty before and after every run. Compute local training and service intervals using a single process's monotonic timestamps. Use controller monotonic time for measurements that start at a controller-observed fault and end at a controller-observed quorum view. This includes polling delay, and the UDP pilot polls status sampled every 500 ms. Cross-host UTC event differences require a measured offset bound. Otherwise report an ordering or an interval bracket without a cross-host point estimate.

Raft logs include run ID, node ID, boot ID, stream ID, sequence, UTC and process-local monotonic time. The audit checks sequences, durable prefixes, readiness samples and encoder installs. UDP counters report application payload bytes accepted by the local socket, including encrypted envelopes when configured. They exclude headers, Flower TCP, SSH and datagrams sent after the most recent persisted status. Relay counters report JSON sizes separately. For actual traffic, capture the relevant flows at the sender interfaces on the isolated network and report capture layer and packet loss. Count each direction once. For memory collect per-process RSS on the host and record sampling cadence. The UDP pilot includes sampled process CPU time; it has no measured RSS or Flower transport bytes.

Stop the writer processes or take consistent backups before collection. Collect into a new destination for every snapshot of the run.

```bash
python -m physical_testbed.collect --config lab.json --run-id validation-001 --output-root collected --apply
python -m physical_testbed.backup_checkpoint --source validation/validation-001/checkpoint.db --destination collected/validation-001/checkpoint.db
python -m physical_testbed.validation_audit --config lab.json --run-id validation-001 --folder collected/validation-001 --checkpoint collected/validation-001/checkpoint.db
```

Also retain the controller's `relay.jsonl`, Flower inbox, controller and peer stdout/stderr, process exits, fault ledger, capture files, source revision, package versions, and lab configuration. Use `physical_testbed.manifest` to capture provenance and record the SSH host inventory and time synchronization separately. Run the audit with `--reference-digest` only after capturing a comparable uninterrupted reference. Document unmatched contribution sets. The audit can establish whether observed versions were learned, committed and installed from the recorded events. No shared encoder update or ready sample means that property was not demonstrated in the trial.

[Durability boundary](CHECKPOINT_DURABILITY_ANALYSIS.md) · [Executed results](NATIVE_EXPERIMENT_RESULTS.md)
