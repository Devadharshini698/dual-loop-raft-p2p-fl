# One-laptop demonstration

## Before presenting

Use the repository root and the existing Windows virtual environment. The frozen evidence is already in results/matched/native_validation.json. The Observatory reads the latest native outage directory and the saved matched study separately. A newly started healthy job has no outage marker yet, so the panel can still show an older run. Always match its run ID to the console before calling it live.

The full compound run previously took roughly 3–5 minutes per format, plus setup. Reserve 15–20 minutes for all three. For a short review, run one format and explicitly identify the six saved comparison rows as prior measurements. Keep the original results file intact by using the individual commands below. The matched batch controller replaces the study file.

### Terminal A — Observatory

```powershell
.\.venv\Scripts\python.exe run_observatory.py --port 8517 --no-browser
```

Use the existing server if it is already running. Open http://127.0.0.1:8517/ and scroll to **Local Raft and Flower**. The top sections are teaching simulations. The saved comparison table below the peer states does not automatically become a new matched study when an individual trial runs.

### Terminal B — author and validate conditions

Use the prompt in docs/LOOPBACK_SCENARIO_PROMPT.md with the following request.

> A factory gateway loses its outbound path to the first follower for 1.2 seconds after the second training round is staged. Then run the consecutive leader failure exercise.

The existing AI-authored plan is docs/validation/factory.json. For exact reproduction use that file. For new authoring, save only the generated JSON under a new name and validate it before use. The accepted plan specifies the trigger, endpoints, duration and recovery sequence. It contains no predicted performance or commands.

```powershell
$demoPython = '.\.venv\Scripts\python.exe'
& $demoPython loopback_scenario.py docs/validation/factory.json
```

Say “The assistant describes the fault. The deterministic runner applies it. Only the processes and their logs determine the result.”

### Native execution

Run one command at a time. Each starts five UDP Raft processes, one Flower SuperLink and five SuperNodes. Use unused loopback ports. The same schedule and seed apply to each format.

```powershell
& $demoPython run_loopback_flower_resume.py --raft-manifests --raft-faults --validation-encoder original --scenario docs/validation/factory.json --port 20100
& $demoPython run_loopback_flower_resume.py --raft-manifests --raft-faults --validation-encoder lossless --scenario docs/validation/factory.json --port 20300
& $demoPython run_loopback_flower_resume.py --raft-manifests --raft-faults --validation-encoder int16 --scenario docs/validation/factory.json --port 20500
```

For the other matched block, substitute docs/validation/retail.json for all three and use fresh port ranges. Record the printed work/loopback-… directory for every run. Never use the last saved run as a substitute for a failed or incomplete live run.

### What to show and say

1. **Healthy control.** “Five local Raft peers coordinate a Flower job. The first job completes two rounds. Its digest is our reference.” Show the console's healthy line and the evaluation history in healthy.log. The healthy and interrupted jobs use different experiment IDs with the same workload.
2. **Directional outage.** “Once the second round is staged, the sender suppresses leader-to-follower UDP sends for the configured interval. This is an application-level loss injection on real local sockets.” Show the matching run ID, blocked sends and witness reports. The fault affects Raft, not the Flower connection.
3. **Quorum loss.** “Three followers stop. Two surviving voters cannot commit the new round. The controller checks that the checkpoint is still at round one.” Show the fault-request marker. The controller checks the uncommitted proposal before killing the first leader.
4. **Restoration and second crash.** “Three followers return. A successor commits the manifest, then the controller stops it before the checkpoint completes. Raft leadership and Flower execution are separate.” Show fault-quorum-committed and the leader IDs in matched_resume_evidence.json when available.
5. **Recovery.** “The runner explicitly resubmits Flower. The replacement ServerApp reads the staged tensors from shared local storage, checks the committed manifest and completes the round.” Show the new console digest and the matched journal result. The last reported peer role can outlive a stopped process.
6. **Exactness.** “The independent audit checks five persistent prefixes, five distinct contributors per round, reconstructed FedAvg and equality of checkpoint bytes and evaluation accuracy.” Use the read-only verification command below. If it raises an error, report the run as unverified.
7. **Communication.** “The encoder is a transport fixture. The three payloads differ in size. Total traffic also depends on retransmissions and elections. We cannot use these trials to claim identical live classifier decisions.”

### Verify and compare actual new runs

Set each path to the exact directory printed by the corresponding command. The placeholders below are intentionally invalid until replaced.

```powershell
$demoRuns = @('work/loopback-ORIGINAL','work/loopback-LOSSLESS','work/loopback-INT16')
foreach ($demoRun in $demoRuns) {
    & $demoPython verify_loopback_recovery.py $demoRun
    if ($LASTEXITCODE -ne 0) { throw "Verification failed for $demoRun" }
}
& $demoPython -c "from pathlib import Path; import sys; from summarize_validation import collect; rows=[collect(Path(p)) for p in sys.argv[1:]]; assert len({r['duration_ms'] for r in rows})==1; assert len({r['encoder']['mode'] for r in rows})==3; [print(r['run'],r['encoder']['mode'],r['encoder']['bytes'],'payload bytes',r['healthy']['udp_bytes'],'healthy UDP bytes',r['interrupted']['udp_bytes'],'interrupted UDP bytes',r['verified']['accuracy'],r['recovery']) for r in rows]" @demoRuns
```

For a single run use only the verification command with its actual path. Show the six archived comparison rows separately. The saved original, lossless and 16-bit payload sizes were 2,496, 2,240 and 746 bytes. The six archived application checkpoints matched their controls at 99.78% accuracy. Fresh wall times and packet counts may differ.

### Optional congestion illustration

```powershell
& $demoPython -c "from src.fault_stream import stream; a,b,c=stream(42,'latency'); print(len(a),sum(not r['received'] for r in a),len(b),c)"
```

Say “This is a simulated delay proxy, not an actual bandwidth-constrained network.” The native scenario format cannot express queue congestion.

### Closing statement

“The simulator tests whether diagnosis changes recovery. The laptop experiment tests whether real Raft and Flower processes can recover a committed round. The recovered model matched the uninterrupted model in six recorded trials. Native failure decisions still use timeouts and protocol evidence. We have not established end-to-end live classifier control, disk-loss recovery or physical multi-machine failover.”
