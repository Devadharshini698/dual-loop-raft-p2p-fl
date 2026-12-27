# Prompt 9.8D.1: native intervention readiness gate

## Scope and decision

This is one bounded development investigation, not a statistical recovery comparison. It preserves the verified 9.8C results and all unsuccessful 9.8D/9.8D.1 runs. The tested checkout is dirty at Git HEAD `bce5a26076c93eb5b1ab252dd92a69e1ba2597a2`; the ZIP source manifest and each run's `provenance.json` identify the actual source bytes. No Raft voting, quorum, log matching, model architecture, alarm threshold or retry algorithm changed. No commit or push was made.

| Gate | Verdict | Evidence boundary |
| --- | --- | --- |
| Model freshness correctness | **PASS** | Restored model readiness is retained, while age is unknown until a real local training update or committed encoder install. Focused restart and timer tests pass. |
| Healthy native Flower execution | **PASS in the verified project virtual environment** | Standard, local and dual healthy two-round runs passed; a scenario-loaded dual health run also passed. A separate global-install dual pilot failed and remains preserved. |
| Treatment isolation | **PASS in the four-arm development pilot** | Standard did no learning; witness did no ML inference/training; local installed no shared encoder; dual installed committed encoders. |
| Native intervention measurement readiness | **PASS for mechanism observations; limited for causal comparison** | Four virtual-environment arms delivered actual UDP faults, finished Flower recovery and passed the existing integrity verifier. Live timing and leader identity varied. |
| Actual ML recovery intervention | **NOT OBSERVED** | Local and dual affected followers were ready but stale when the positive-witness prediction was made; neither installed a timer. |
| Collaborative learning benefit | **INCONCLUSIVE** | Distinct learned encoder versions were committed and installed, but no collaborative policy action changed this measured recovery. |
| Prompt 9.8E readiness | **CONDITIONAL GO for a predeclared measurement study; no superiority claim** | Use the project virtual environment, retain every failed/abstaining run, report delivered observations and condition on actual eligibility. An ML benefit has not been shown. Full statistics were not started. |

## Freshness root cause and contract

`physical_testbed/learning.py` initializes `last_update=None`. A resolved protocol label trained through `_train_and_log` sets it to the current injected clock; `physical_testbed/encoder_exchange.py` sets it only after a validated, committed encoder installation. `physical_testbed/learning_state.py` persists weights, counts, replay and committed version, but no timestamp. The native `MonotonicClock` starts a new origin in each process. Reusing a raw age from the old process would be invalid. Restoration therefore deliberately leaves a ready model with unknown freshness. The planner's confirmed-witness path rejects `None` or age above 30 label horizons (60 s at the default 2 s horizon) as `stale_model`. The model remains available for inference, but its advice cannot change an election timer. Raft term, role and quorum checks still apply.

The 9.8D traces show the exact lifecycle: the local observer restored 24 updates at 12:08:10.212 UTC, predicted at 12:08:15.179 and first retrained at 12:08:15.189; dual restored 22, predicted at 12:09:36.199 and retrained at 12:09:36.208. The 9.8D.1 regression fixture confirms that a ready restored model abstains under a new clock origin, a **new resolved local label** can restore freshness, an uncommitted encoder cannot, and a committed install can. `status` now publishes `model_fresh` and `model_age_ms` separately from `classifier_ready`. The gate itself was not relaxed and no timestamp or label was invented.

The fixed 9.8D.1 post-restoration evidence window uses the existing 260 ms real UDP outage mechanism before the 300 ms measured outage. It records its own fault ID, delivered drops, resolved labels and before/after status. It is applied to every arm, including arms that do no ML work. It is **not** a guarantee of eligibility: the affected peer can become leader or the measured outage can target a different follower. In both corrected learned runs, the refreshed node1 became leader before the measured fault, which targeted node2. Node2 was ready but stale immediately before the fault. Its second, positive-witness prediction fell back for `stale_model`; a new protocol label arrived **11 ms later in local and 13 ms later in dual**. Those delayed labels correctly did not alter the earlier decision. A later status showed node2 fresh, but no later eligible positive-witness prediction occurred in that episode. This is a real negative intervention result and a limitation of the preparation sequence.

## Healthy Flower failures and current gate

The two preserved 9.8D standard-arm attempts are under `results/experiments/native_validation/intervention-9.8d/runs/development/seed-42/directional/duration-300/standard/attempt-1` and `attempt-2`; their exact commands and raw controller logs are retained. Both used the **global** Python 3.12.10 environment, NumPy 2.4.4 and Flower 1.40.0. The earlier verified 9.8C standard healthy trial used the project `.venv` (NumPy 2.5.4, Flower 1.40.0). This environment difference was missed in the previous diagnosis.

| Attempt | Earliest meaningful failure | Confirmed boundary |
| --- | --- | --- |
| 9.8D attempt 1 | Flower ServerApp raised `ObjectPushError` while pushing the initial `get_parameters` message; `healthy.log` exits 201. | Five SuperNodes registered and ServerApp started. No checkpoint or directed fault. The underlying push-session failure is not identified by the retained SuperLink log. |
| 9.8D attempt 2 | Flower delivered five fit results, but the Raft application gate accepted only four matching client views in round 1: `insufficient_consistent_clients`; round 2 then reported `round_out_of_order`. | No checkpoint or directed fault. The rejected fifth view was not logged individually, so its cause remains unresolved. |
| 9.8D.1 global-install dual fault attempt | `ObjectPushError` again during the initial healthy Flower exchange. | UDP learning warm-up finished; the measured directional fault never started. This failure is retained as `attempt-1`. |

There is no evidence of WinError 4551, port binding failure, SQLite corruption or a crashed Raft peer in those attempts. The global environment succeeded in other runs, so it is a **material configuration difference, not a proven sole cause** of either error. No application-control policy was bypassed. The 9.8D.1 plain healthy gates for standard, local and dual all passed on the current source, as did a scenario-loaded standard gate on the global install. A scenario-loaded dual healthy gate using the verified project `.venv` also passed. Each independent `audit_healthy` check found two committed logical rounds, five unique client receipts per round, common committed prefixes, a valid checkpoint and held-out test accuracy of 1.0 on the deliberately easy synthetic application data. The checkpoint payload SHA-256 was `3fbf15a0575b58e44d2cff4eb712eccc0e53121bddac37641e7c4ebc50008152` in these same-seed healthy runs. That accuracy is a workload health check, not a classifier or field-data generalization claim.

## Fixed four-arm native pilot

The corrected pilot used the project `.venv`, development peer seed 42, application seed 10042, the existing 60-cycle learning warm-up for local and dual, and the same scenario rule: a 300 ms leader-to-first-follower UDP drop after round 1, followed by round 2 Flower continuation. It ran sequentially in the predeclared order standard, dual, witness, local. The controller dynamically chose the valid current leader, so actual leader identities and packet counts differed despite the same seed and rule. All four `attempt-2` runs used identical hashes for the 171 source items recorded by their provenance files. Each run's verifier reconstructed its healthy and resumed models from committed manifests and staged payloads, checked five unique contributions per round, common committed Raft prefixes, held-out test evaluation and matching final model digest. All four passed with final payload digest `3fbf15a0575b58e44d2cff4eb712eccc0e53121bddac37641e7c4ebc50008152` and test accuracy 1.0.

| Policy | Delivered measured UDP drops | Positive observer witness | Installed outage timer | Observer election timeout | Leader after outage | Flower/recovery verifier |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Standard Raft | 4 | 0 (not queried) | 0 | 1 | node2 | PASS |
| Dual loop | 3 | 1 | 0 | 1 | node3 | PASS |
| Witness only | 4 | 0 | 0 | 1 | node2 | PASS |
| Local ML | 4 | 1 | 0 | 1 | node2 | PASS |

The measured leader was node1 in these corrected runs, and the directed target was node2. The local and dual target had `classifier_ready=True` and `model_fresh=False` at the prefault status. Their positive-witness predictions did not install a timer; the logged reason was `stale_model`. The local run also logged a `leadership_changed` fallback at node1; dual logged a high-entropy fallback there. Subsequent labels and encoder commits did not retroactively authorize the earlier prediction. There was no actual learned recovery intervention. These trials do not show that sharing improves or harms recovery latency.

The first 9.8D witness UDP trial installed a 375 ms timeout with 219 ms remaining, yet elected a new leader at about 1016 ms. Its original randomized deadline reconstructs to about 863 ms and the advised deadline to about 1000 ms; the timer epoch was unchanged when it fired. The 9.8D.1 global-install witness attempt installed 188 ms remaining and had no outage election. The corrected `.venv` witness attempt received no positive observer witness, installed no timer and elected a replacement. These are distinct live schedules; none alone proves that the witness rule prevented an election. A timer installation is an observed intervention, not an observed benefit.

The global-install `attempt-1` pilot records remain separate: standard, witness and local completed; dual failed before fault injection. The global local preparation refreshed node1, which then became leader; its measured node2 stayed stale. These attempts were not silently removed or merged into the corrected four-arm outcome.

## Validation and artifacts

- `python -m pytest -q` on global Python: first run **265 passed, 1 failed** because the existing 100 ms microbenchmark took 114 ms; repeats **266 passed in 36.49 s** and **266 passed in 36.25 s**, with no warning summary. The benchmark passed alone on that install.
- Project `.venv` full run: **265 passed, 1 failed**; the same benchmark took 106 ms. A subsequent isolated `.venv` run took 187 ms and failed the same threshold. The limit and classifier implementation were unchanged. The other tests pass; this timing test remains load/environment sensitive.
- Focused native freshness and intervention tests: `python -m pytest tests/integration/test_native_dual_loop.py tests/unit/test_native_intervention_pilot.py -q` → **12 passed** with no warning summary.
- The first extracted source snapshot run had **264 passed, 2 failed**: the same 100 ms microbenchmark and a transient Windows `PermissionError` in the concurrent schedule-file replacement test. That file-race test passed when rerun alone. After the evidence archive was completed, the **final** extracted source snapshot ran **266 passed in 38.56 s** with no warning summary.
- All **55** `src` modules remain below 250 lines (maximum 249), and all `src` functions below 45 lines (maximum 44).

The [sanitized evidence archive](../results/experiments/native_validation/intervention-9.8d1/evidence-sanitized.zip) includes raw trial/controller and process logs, scenario/learning configuration, Raft state, fault/status traces and 20 healthy/resume SQLite checkpoint databases, with 774 entries. Its SHA-256 is `11d3b1ae1124ae169964064eca8a0fc551dd4f1e1ed5e3d76e7398c35061a7cb`. The [exact source snapshot](../results/experiments/native_validation/intervention-9.8d1/source-snapshot-9.8d1.zip) contains 234 files, SHA-256 `6947fae2c1d76d44dd31cdb3b983eba504b18b82745c748b4c0312e5f6667674`. Both manifests retain per-entry raw and archived hashes; ZIP CRC and SHA-256 verification passed, and scans found no home path, author email, private-key header or token marker. Raw local runs remain in `work/loopback-*`; archives are derived copies. No earlier result or archive was overwritten.

The independent `verify_loopback_recovery.verify` reader replayed all four corrected pilot runs from **extracted archive contents**, including the archived SQLite payloads. Each produced the same final digest above. A transient Windows file lock delayed deletion of that temporary extraction; it was removed afterward. This confirms the retained evidence is sufficient for that model/prefix verifier, not that the experiments would produce identical wall-clock election timing on another host.

The exact executed healthy gates from `work/github-publication` were:

```powershell
python run_native_healthy_gate.py --arm standard --seed 42 --port 26000
python run_native_healthy_gate.py --arm local --seed 42 --port 26300
python run_native_healthy_gate.py --arm dual --seed 42 --port 26600
python run_native_healthy_gate.py --arm standard --seed 42 --port 26800 --scenario-present
```

The corrected scenario-loaded dual gate and four-arm pilot used the existing project virtual environment (PowerShell):

```powershell
$py = '..\..\.venv\Scripts\python.exe'
& $py run_native_healthy_gate.py --arm dual --seed 42 --port 28300 --scenario-present
& $py run_native_intervention_gate.py --arm standard --seed 42 --duration-ms 300 --port 28600 --attempt 2
& $py run_native_intervention_gate.py --arm dual --seed 42 --duration-ms 300 --port 28900 --attempt 2
& $py run_native_intervention_gate.py --arm witness --seed 42 --duration-ms 300 --port 29200 --attempt 2
& $py run_native_intervention_gate.py --arm local --seed 42 --duration-ms 300 --port 29500 --attempt 2
& $py -m pytest -q
```

These are the executed development parameters; completed attempt folders intentionally reject overwrite. For a new reproduction, use a new attempt number and free ports. Exact absolute commands, process start/end times, exit codes, configurations and source hashes are in each `trial.json` and `provenance.json`. The previous failed commands are in their own attempt folders.

## Remaining limitations and next decision

The object-push failure and four-of-five consistency rejection are not explained at the internal Flower/client level. The verified `.venv` path restores a working execution gate but does not prove they can never recur. The current preparation outage can refresh a follower that then becomes leader; it does not ensure that the next measured follower is fresh. The native classifier can legitimately abstain, and delayed self-labels must not be used for an earlier decision. One development seed, one duration and variable live scheduling cannot support a population failover rate, a causal policy ranking, or an ML superiority claim. The synthetic Flower test accuracy is not real-world application evidence. These are single-host processes with shared local storage, not independent-machine fault tolerance.

A subsequent independent-seed study would need a frozen protocol that reports readiness, freshness, witness availability, abstention and delivered packet counts for every run, including unsuccessful runs. It should treat the model's inability to act as an outcome. Prompt 9.8D.1 stops here; no 9.8E trials, statistical claims, manuscript changes or algorithm tuning were performed.
