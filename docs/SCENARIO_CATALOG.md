# Single-laptop scenario catalog

Run from the repository root in the existing Flower environment. The AI authoring step translates a description into conditions only. The existing validator rejects extra keys, arbitrary actions, unsupported targets and durations outside 100–3,000 ms. The controller and native process logs provide the outcomes.

| Scenario | Input and execution | Evidence |
|---|---|---|
| Congestion proxy | Simulated 180 ms direct-path delay for four 500 ms periods, starting at virtual times 4, 7, 10 and 13 seconds. Use the command below. | Seed 42 produced 160 observations, four missed arrivals, four resolved labels and zero pending suspicions. This is a delay proxy without a capacity or queue model. |
| Directional loss | Factory or roadside edge description. Use validation/factory.json or validation/edge.json. Each blocks leader-to-first-follower Raft sends for 1,200 ms. | Three matched native trials recorded 11 blocked sends each. |
| Consecutive leader failures | Retail or unreliable uplink description. Use validation/retail.json or validation/unreliable.json. After the 800 ms cut, the controller kills the proposing leader before commitment and the successor after commitment. | Three matched native trials recorded 7–8 blocked sends and exact recovery. |
| Quorum loss and restoration | Use the same native schedules. Stop three of five followers, verify the uncommitted proposal and the round-one checkpoint, then restore the followers and wait for a committed round-two manifest. | All six trials completed two rounds, with five distinct clients per round and exact checkpoint agreement. |

The three native rows describe stages of the same compound exercise. The four AI-authored descriptions are stored in validation/descriptions.json. The translated plans form two distinct schedules. Native congestion, bandwidth caps, independent stage selection and arbitrary fault sequences are outside the supported schema.

## Reproduce

For the simulated delay proxy:

```powershell
python -c "from src.fault_stream import stream; a,b,c=stream(42,'latency'); print(len(a),sum(not r['received'] for r in a),len(b),c)"
```

For the native compound exercise:

```powershell
python loopback_scenario.py docs/validation/factory.json
python run_loopback_flower_resume.py --raft-manifests --raft-faults --validation-encoder original --scenario docs/validation/factory.json --port 20100
```

Use an unused port range and substitute a supported plan and encoder as needed. For the full matched comparison use `python run_matched_native_validation.py`. Preserve the existing results file before rerunning because this command replaces it. Check the new directory printed by the runner using `python verify_loopback_recovery.py work/loopback-<id>`.

Start the existing Observatory with `python run_observatory.py --port 8517`. Scroll to Local Raft and Flower below the decision ledger. The panel displays the latest saved peer states, witness replies, blocked UDP sends, round hashes and matched comparisons. The simulation above it uses virtual time. The native panel reads actual events from the most recent local run.
