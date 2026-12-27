# Revision 11.1 reproduction and limits

Run from the repository root with the project's Python environment. The command refuses to overwrite an existing output directory and flushes every trial row as it finishes:

```powershell
& '..\..\.venv\Scripts\python.exe' run_revision11_1.py --start-seed 51000 --seeds 10 --output results/revision11/11_1/my-reproduction
& '..\..\.venv\Scripts\python.exe' -m pytest -q
```

The archived development run is `results/revision11/11_1/development-51000-51009-funnel-final/`. `configuration.json` contains Git HEAD `c51acc52586400c67baeb38b0537b00578ad5373`, a **dirty-worktree flag** for this uncommitted revision, Python/NumPy/platform versions, the 10 seeds, seven scenarios, six methods, data source and measurement method. `trials.jsonl` has all 420 raw attempts; `summary.json` has per-treatment, per-scenario and paired per-seed metrics. `training_observations.json`, `training.json`, `label_quality.json` and `communication_repro.json` preserve the pretrial evidence. Failed earlier runner attempts remain in sibling directories and are not promoted as final evidence.

The byte accounting is exclusive for protocol, witness, ML and application bytes. The `repeated_entry_candidate_bytes` field is a **subset/overlay** of total traffic, not an additional category and not a verified count of transport retransmissions. It identifies repeated serialized Raft entry payloads on the same directed link/term; benign repeated replication may be included. All counts are based on transmitted simulator messages, serialized as current JSON plus a 28-byte envelope estimate. Packet losses, elections and client retries can change total bytes even when encoder payload size is unchanged.

The identical-seed, identical-configuration probe matched within one process and across separate processes using `PYTHONHASHSEED=0` and `37`; total-byte difference was **0** in that probe. Four selected archived final rows (`standard` healthy/crash and historical `witness` delay/asymmetric) also reproduced exact total bytes. An external discrepant replay remains unexplained without its source revision, environment, dependency versions and exact command. No prior results were altered to force agreement.

Focused regression command and result in this environment:

```powershell
& '..\..\.venv\Scripts\python.exe' -m pytest -q -p no:tmpdir -p no:cacheprovider tests/integration/test_revision11_1.py tests/integration/test_baseline_benchmark.py
# 17 passed, 0 warnings
```

The full suite cannot complete here because `tempfile.mkdtemp()` creates a directory that immediately denies listing/write access under this Windows sandbox; pytest's `tmp_path` fixtures and session cleanup then fail with `PermissionError [WinError 5]`. This was reproduced with both pytest and a direct `tempfile.mkdtemp()` probe; an ordinary `Path.mkdir()` probe succeeded. This is an execution-environment ACL problem, not a reason to change test assertions. Run the normal `python -m pytest -q` command in an authorized local PowerShell session before merging. The prior clean reference test result was 270 passed; this revision has additional tests and has **not** yet achieved the AGENTS.md full-suite completion gate in this sandbox.

The full-suite diagnostic run with the temp-directory plugin disabled produced **223 passed, 56 setup errors, 0 test assertion failures**; the 56 errors are all unavailable `tmp_path` fixtures, not experiment failures. A direct invocation of the native checkpoint/status regression using an ordinary workspace directory also passed, including the new restored-versus-online counters. This direct invocation is supplemental evidence and does not substitute for the full pytest gate.

The synthetic one-round workload, 10 development seeds, pretrial-only encoder exchange and no physical machines limit generalization. Do not reuse these seeds for final confirmatory experiments or select new thresholds from them.
