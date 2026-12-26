# P0 native Flower remediation report

## Verdict

**P0 PARTIALLY RESOLVED — An executable-selection defect and startup diagnostics were repaired, but corrected native Flower execution remains unverified after the recorded Windows Application Control denial.** This checkout does not establish a current-code healthy socket-based Flower round, combined Raft–Flower recovery, or independent-host checkpoint durability. No native success or held-out accuracy is inferred from unit tests or older runs.

## Original blockers and root causes

| Gate | Failed command and retained error | Source and causal finding | Status |
| --- | --- | --- | --- |
| Corrected healthy native Flower | `.venv/Scripts/python.exe run_loopback_flower_resume.py --raft-manifests --port 23860`; `work/loopback-e6bf0627/supernode0.log:34` records `OSError: [WinError 4551] An Application Control policy has blocked this file`. The previous parent run ended after a 260-second `subprocess.TimeoutExpired` (see `docs/EXECUTION_BLOCKER_AUDIT.md:8`). | Flower SuperExec's `flwr/supercore/superexec/executor/subprocess_executor.py:83` calls `subprocess.Popen` for its `flwr-clientapp` worker and Windows Application Control denied that child. The retained traceback shows SuperExec running from the **global** Python installation. Current `.venv` execution also resolved the global Flower child entry points through `PATH` until this remediation; the virtual environment has its own copies. The path mismatch is confirmed, but whether it alone caused the policy denial is **unresolved**. `healthy.log` stops at initial client parameters; SQLite contains zero completed rounds and zero checkpoints. | Prior run blocked. The prohibited worker launch was not repeated after the path correction. |
| Corrected held-out client evaluation | Same command and upstream denial; no current-code client worker reached `PhysicalFlowerClient.evaluate` (`flowerapp/dual_loop_flower/client_app.py:82`). | The server requests validation before the final test round (`flowerapp/dual_loop_flower/server_app.py:155` and `:182`). Disjoint train, validation and test shards are implemented. In-process SDK tests pass, but the socket-based native path did not execute. | Blocked in native execution. |
| Combined Raft–Flower recovery | No corrected combined command was launched after the failed healthy gate. Historical denied combined attempt: `.venv/Scripts/python.exe run_loopback_flower_resume.py --learn-cycles 30 --raft-manifests --raft-faults --port 24800`, with WinError 4551 in `work/loopback-8c90a3d6/supernode0.log` (`docs/EXECUTION_BLOCKER_AUDIT.md:7`). | The recovery driver cannot stage real client contributions or compare resumed models until a healthy run completes. `run_loopback_flower_resume.py:290` starts the healthy gate first. The worker denial is the upstream cause; a successful Raft election alone does not complete a Flower round. | Not executed against corrected client code. |
| Process-crash checkpoint recovery | No new native failure transcript after the healthy gate. Historical `work/loopback-a64c8498` verifies two healthy and two resumed rounds, but reports `accuracy_split: legacy_training_shard`. | Local SQLite checkpoint and journal are atomic (`flowerapp/dual_loop_flower/checkpoint.py:88`); committed manifest reconciliation checks staged payloads (`flowerapp/dual_loop_flower/manifest_commit.py:42`). Current component tests pass. Current native worker execution has not retested this path. | Component verified; current native recovery blocked. |
| Coordinator host or disk loss | No independent-host raw run or exact failed command. | Raft commits a manifest and payload digests; contribution tensors and the model checkpoint remain in coordinator-local SQLite. A surviving peer cannot reconstruct missing payloads from hashes. This is a known storage/fault-model limitation, not an access-denied or SQLite bug. | Unsupported; no independent-host durability claim. |

Earlier `work/loopback-ac915658` failed at `os.link` with WinError 5; the active manifest path uses a Windows create-only rename. Earlier status-file WinError 5 has bounded retries in `physical_testbed/store.py`. Subsequent UDP pilots passed. Neither historical error explains the current WinError 4551. WSL returned `Wsl/E_ACCESSDENIED` and Docker's Linux engine endpoint was absent in the prior capability audit. These are authorization/availability constraints; the exact security-policy rule blocking Flower's child executable remains unknown to this project.

## Incremental investigation actually performed

1. Import and configuration: `.venv/Scripts/python.exe` is Python 3.12.10; Flower 1.40.0, NumPy 2.5.4 and pytest 9.1.1 import. Both Flower app modules import. `run_loopback_flower_resume.py --help` exits 0. `sysconfig.get_path('scripts')` resolves this virtual environment's `Scripts` directory, and `flower-superlink.EXE`, `flower-supernode.EXE`, `flower-superexec.EXE`, `flwr-clientapp.EXE`, `flwr-serverapp.EXE` and `flwr.EXE` are present there. Read-only lookups showed `shutil.which('flower-superexec')` and `shutil.which('flwr-clientapp')` selecting global Python copies while explicit lookup in the virtual environment selected its copies. Flower 1.40.0's `start_client_internal.py:209` launches `flower-superexec` by name; `supercore/constant.py:269` and `subprocess_executor.py:83` show that SuperExec launches `flwr-clientapp` by name. Inherited `PATH` therefore matters at both levels. After the launcher correction, lookups using its effective `PATH` select the virtual environment's executables.
2. Filesystem, process and networking: a disposable `work/p0-probe-*` directory supported write/read, child Python returned `42`, local TCP and UDP exchanged packets, and a SQLite database was reopened after commit. These narrow probes do not authorize Flower workers.
3. Flower startup and registration: the retained failed run's SuperLink log shows its listener started and five `Activated node_id=` records. `healthy.log` shows a ServerApp started and requested initial parameters. The SuperNode worker then failed at WinError 4551. The latest run's `healthy.db` has zero `completed_round` and zero `checkpoint` rows. No fresh worker startup was attempted after this confirmed policy denial.
4. Client training and held-out evaluation: the current in-process Flower SDK test produced two 5-client rounds, with 150 validation examples in round 1 and 150 test examples in round 2. It is a component exercise using local status fixtures, not a native process/socket result or publication accuracy estimate. Split isolation, evaluation split selection and checkpoint reopening also passed targeted tests.
5. Historical recovery evidence: `.venv/Scripts/python.exe -c "... verify_loopback_recovery.verify(Path('work/loopback-a64c8498')) ..."` returned 5 peers, 2 rounds, 5 clients per round, digest `135f53fdc586faf0df884309b9959ed2f2efd28c6c1ea49fd0091aeadb0c7da6`, accuracy 0.9977777777777778, and **`accuracy_split: legacy_training_shard`**. This is retained as historical process evidence, not held-out validation of the corrected client.

## Minimal corrections

| File | Previous behavior | Correction |
| --- | --- | --- |
| `physical_testbed/supervise_flower.py` | Supervisor had no reusable listener or worker-policy readiness check. | Added bounded `wait_for_listener` checking the launched child and its local port, `check_worker_logs` surfacing the recorded WinError 4551 without another worker attempt, and `prefer_flower_scripts` to put the active interpreter's scripts directory first. |
| `run_loopback_flower_resume.py` | SuperLink and SuperNodes used fixed 5- and 6-second sleeps; an early child exit could be hidden until the healthy-run deadline. Inherited `PATH` could select a globally installed Flower child executable. | Requires an initial Raft leader, checks the actual SuperLink and five SuperNode listeners, checks process survival during the healthy gate, reuses the policy-denial diagnostic, and passes a `PATH` preferring the active virtual environment to all Flower children. The existing long fault-driver function was split into equivalent small helpers to meet the repository function-size rule. No Raft, model, dataset or checkpoint algorithm changed. These startup changes do not prove Windows Application Control will allow the corrected worker. |
| `tests/unit/test_flower_supervisor.py` | No tests for listener, policy-denial or executable-path checks. | Added tests for an open listener, exited child, closed-port timeout, retained policy-denial log, and active-environment executable precedence. Existing regression assertions were not weakened. |

## Validation ledger

| Command or operation | Result | Classification |
| --- | --- | --- |
| `.venv/Scripts/python.exe -m pytest tests/unit/test_flower_supervisor.py tests/integration/test_data_leakage.py::test_flower_sdk_rounds_use_distinct_evaluation_sets tests/unit/test_flower_checkpoint.py tests/unit/test_native_flower_manifest.py -q` | 19 passed in 3.40 s | Passed; includes four new supervisor tests. |
| `.venv/Scripts/python.exe -m pytest -q` | 243 passed in 39.75 s after the final launcher and test edits; no skips, failures or warning summary. | Passed. Previous diagnostic baseline was 239 passed; the difference is four focused tests. |
| `.venv/Scripts/python.exe -m py_compile run_loopback_flower_resume.py physical_testbed/supervise_flower.py` | Exit 0 | Passed. |
| `check_worker_logs(Path('work/loopback-e6bf0627'))` | Raises the expected actionable `RuntimeError` pointing to `supernode0.log` | Passed negative-path probe; no worker launched. |
| In-process `sdk_rounds` from `tests/integration/test_data_leakage.py` | Validation and test each received 150 examples over two rounds; both local synthetic accuracies were 1.0 | Passed component exercise only; do not report as native or broad model accuracy. |
| Line count over `src/**/*.py` | 55 modules; maximum 249 lines (`src/recovery_replay.py`); zero violations of the under-250 budget | Passed. |
| Corrected healthy Flower process run, client registration in a new run, one native round, held-out native evaluation | Not reattempted after documented WinError 4551 | Unverified after path repair; prior run blocked by Windows Application Control. |
| Corrected combined interruption/recovery, native checkpoint restoration, independent-host durability | Not attempted after the healthy gate failure | Blocked or outside current fault model as specified above. |

All failed historical run directories and legacy outputs were retained. Training and evaluation data remain separate; the older training-shard score is not rebranded as held-out. The new checks do not alter quorum, voting, log matching, duplicate contribution rejection or atomic checkpoint completion. No simulated execution was substituted for the failed native run.

The first version of the executable-precedence test failed on Windows because it compared `.exe` with `.EXE` as case-sensitive strings. The assertion was corrected using Windows path normalization; the final focused and full suites pass. No application assertion was relaxed. No test was skipped. Native worker execution and recovery were intentionally not attempted after the confirmed policy denial.

## Remaining issues and readiness

- **Healthy native validation:** application imports, configuration, local ports, client code and persistence tests are ready to exercise. An authorized worker environment and a fresh two-round process run are still required. The corrected `PATH` may remove one cause, but no successful worker start has been observed after it.
- **Combined recovery:** not ready to claim until the healthy gate passes and a same-seed interrupted run verifies exact checkpoint/model identity and duplicate-safe contributions.
- **Independent-host durability:** unsupported by the present manifest-only Raft replication and coordinator-local payload storage. A separate durability design would be needed if host/disk loss is within the required fault model.
- **Independent reproduction:** the working tree is not a committed source snapshot; the recorded `HEAD` alone cannot reproduce these test results.

## Reproduction and owner actions

Use an authorized Linux host or VM with Python 3.11 or 3.12, permission to launch Flower's child workers, loopback TCP/UDP, and writable persistent storage. WSL on this Windows account currently returns access denied; an administrator must grant access if that route is chosen. Do not disable or bypass Windows Application Control for this project. From a clean checkout of the **tested** source revision:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install -e ./flowerapp
.venv/bin/python -m pytest -q
.venv/bin/python run_loopback_flower_resume.py --raft-manifests --healthy-only --recovery-policy standard --peer-seed 42 --port 23860
```

Preserve the printed `work/loopback-*` directory even on failure. A healthy pass requires `healthy-evidence.json`, two completed journal rounds, five unique contributions per round, a final `accuracy_split: test`, matching Raft committed prefixes and a verified checkpoint. Only after that passes, run the existing combined driver and verify its artifacts:

```bash
.venv/bin/python run_loopback_flower_resume.py --learn-cycles 30 --raft-manifests --raft-faults --peer-seed 42 --port 24800
.venv/bin/python verify_loopback_recovery.py work/loopback-PRINTED_RUN_ID
```

Record every unsuccessful run. If client readiness remains false or the combined result differs from its same-seed healthy reference, report that result rather than changing thresholds. Independent-host/disk-loss recovery additionally needs an explicit durable payload availability design and separate validation; the present shared-local-storage setup cannot establish it.

## Source and dependency provenance

Local `git rev-parse HEAD` is `167c1bf9a510ff5797fa7a9542520751be12d92c`. **The worktree has extensive pre-existing uncommitted and untracked changes**, including these corrections, so that hash does not identify the tested source. No commit or push was created by this remediation. The active dependency check found Python 3.12.10, Flower 1.40.0, NumPy 2.5.4 and pytest 9.1.1. The core `src/` dependency policy was unchanged. A reviewed source snapshot and fresh authorized-host results are required before claiming independent reproduction.
