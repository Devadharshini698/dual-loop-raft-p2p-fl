# MR33-F2 micro-overhead investigation

**Verdict.** Ready for one controlled qualification through the existing F2 command. Formal execution is still gated. No diagnostic result replaces a failed regression. No runtime, test, pytest configuration, launcher, freeze or trial record was changed.

## What failed

The original Phase 4 engineering requirement is a compulsory wall-time regression target. It is not a Raft or Flower deadline. It is absent from the trial outcome definitions. The original test history begins at `432c945`. In `tests/unit/test_fast_loop.py:84–93`, a model with seed 21 and a 1,000 by 10 sample array with seed 22 are created before the timer. Every timed step predicts once, then updates once with the same array view, label i modulo 3 and weight 1.0. A single duration greater than or equal to 100 ms fails. This does not time the full node engine, network, drift detection or FedAvg.

| Prior session prefix | Profile | Full suite | Timed batch | Exit |
|---|---|---|---:|---:|
| 6403f91b | Standard | 567 passed, 1 failed in 240.27 s | 176.9634 ms | 1 |
| f01abd3e | Standard | 568 passed in 122.28 s | Below limit, exact value unlogged | 0 |
| f01abd3e | Strict | 567 passed, 1 failed in 136.72 s | 134.6427 ms | 1 |

Both failures were assertions in the same test. The strict warning profile cannot by itself explain both. The earlier three complete pairs passed in 87.05/74.05, 141.14/112.05 and 88.75/72.12 seconds. The [log index](../../mr33_perf/historical.json) includes the hashes of all nine full-suite logs in `work/x33/batch/logs`. The latest strict log SHA-256 is `f45dc49a87f00c5ebc0e410cf04906873afac202aec66881d6f3bc913226e266`.

## Bounded diagnostic

The [plan](../../mr33_perf/PLAN.md) was written before measuring. The project interpreter ran `python -B -m mr33_perf.diagnose` once. Windows 11 build 26300, 12 logical processors, Python 3.12.10, NumPy 2.5.4, default 5 ms interpreter switch interval, GC enabled. The diagnostic compares the timed loop's syntax tree with the actual test and refuses an existing output. It imports the actual production class. See [all raw measurements](../../mr33_perf/observations.jsonl), including setup, PID, CPU counters, GC events, worker exits, profiler and hashes. SHA-256 `e597f605ee3840dceae9ef870ab02885d922b963c286af25da2e42aa46609a79`.

| Process / condition | 1 | 2 | 3 | 4 | 5 | At or above 100 ms |
|---|---:|---:|---:|---:|---:|---:|
| Ambient A (ms) | 40.42 | 32.36 | 26.55 | 35.70 | 36.10 | 0 |
| Ambient B (ms) | 31.50 | 25.94 | 25.23 | 27.05 | 26.80 | 0 |
| Ambient C (ms) | 25.90 | 57.72 | 40.17 | 49.23 | 50.09 | 0 |
| Competing Python thread (ms) | 68.26 | 353.29 | 440.70 | — | — | 2 |
| cProfile (ms) | 67.08 | — | — | — | — | Attribution only |

- Ambient median 32.36 ms, range 25.23–57.72 ms. All 15 were retained. First-process setup took 23.09, 26.77 and 16.80 ms respectively. Subsequent setups took 0.17–0.38 ms. The slowest ordinary timed batch was a second batch.
- One finite CPU-bound Python thread competed for up to a second per challenge. In challenge 1, setup alone took 1,015.54 ms. Treat its timed overlap as inconclusive. Challenges 2 and 3 exceeded the limit with 93.75 and 15.625 ms of reported benchmark-thread CPU, respectively. Whole-process CPU was 390.625 and 453.125 ms. Windows CPU accounting changes in coarse 15.625 ms increments and the samples bracket the wall timer. Never subtract these readings to correct a result. Machine-wide busy estimates were only 21.0% and 17.1% on those two challenges. Aggregate utilization alone cannot exclude thread contention.
- No cyclic GC event was recorded in any of the 19 measured intervals. All 19 ended with the same SHA-256 for the concatenated parameter and bias arrays, `16f15baac00bec8639ecc92c625be42252ec147f1268bec0ca95a118e1caf4e0`. This is a final-state check for the fixed inputs.
- `src/ml/fast_loop.py:42–56,83–104,124–151` already reuses the prediction for immediate training on the same input. The profile counted 1,000 forward passes and 1,000 updates. Self times were 17.29 ms forward and 35.14 ms update. The update performs masked backpropagation, weight decay, gradient application and norm refresh in preallocated arrays. There was no second redundant forward pass. These are profiled wall times, not estimates of production latency.
- Windows [power events](../../mr33_perf/power.json) from Kernel-Power event 105 put both failures between AC disconnection at 07:53:36 and reconnection at 10:31:40 local time. All seven successful historical suite logs also fall in battery intervals. The new diagnostic began at 10:33:56 local on AC. The active plan queried afterward reported energy-performance preference 45 AC / 60 battery, maximum state 100% on both. This confounds a direct comparison. No power settings were changed.
- Reviewed the explicit relay, thread-pool and worker lifecycles in the preceding integration tests. The MR relay threads run in helper processes with shutdown or join paths. No persistent CPU consumer was established. Neither failed log contains per-thread CPU, GC, thermal, runnable queue or scheduler traces. The controlled challenge demonstrates sensitivity, not the cause of either historical overrun. A sustained algorithmic bottleneck has not been reproduced. Changing the model for these results is unjustified.

## Verification and remaining gate

- `python -B -m pytest -q -p no:cacheprovider --tb=short --basetemp=<fresh> -c pytest_118b.ini tests/unit/test_fast_loop.py` ran once, 4 passed in 0.51 s, exit 0, no warnings reported. A preceding PowerShell redirection failed before Python launched because the managed terminal denied its named pipe. No test ran in that invocation.
- Full standard and strict `--collect-only` returned 568 unique tests each, exit 0, identical ordered node IDs. The benchmark is number 453. See [collection and size checks](../../mr33_perf/checks.json).
- A fresh `tmp_path` check on `tests/unit/test_scenario_file_race.py::test_incomplete_outage_json_is_never_accepted` produced a fixture error and terminated with WinError 5 in pytest cleanup, exit 1, no summary. This is separate from the two measured benchmark failures. The full suites were not repeated in this managed environment.
- Git's `wc.exe` could not create its signal pipe, Win32 error 5. All 65 current newline counts independently matched the last ordinary PowerShell wc record, 6,980 total. The repository budget checker passed, maximum 249 lines per module and 44 per function. A fresh ordinary gate still runs wc.
- `mr33.prepare.frozen()` passed. Both copies of the classifier have SHA-256 `b952573c4d7f2470f2177d19f356507bdbabd3c163dc233699a3cca9d08f49a2`. Test SHA-256 `79b108378832a4b6e70965e7bfead98293f5697404dbe19cdc1ef9c18ea1be51`. Source manifest `46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175`. The test is pinned as a regression input. The classifier is also included in the runtime. The frozen controller passes the standard recovery policy and native learning is inactive for that policy. No timing, recovery or trial comparability change was made.
- F2 read-only review returned exit 0, verifying F1, development and D10 reassessment. The original D10 record remains unverified with a separate acceptance. F1 has 17 reservations. F2 has zero. No pause request. The unreserved order is D11, D12, C14 (also D7), L1, C11, C12, L2, L3, CF3, CF5, CF6.

## Single controlled handoff

Use ordinary PowerShell on AC, with unrelated CPU-heavy workloads closed. Keep the same Windows installation, virtual environment and original scripts. Do not separately invoke verify, which would duplicate the work. The first F2 action is execute. It generates a new session, checks sizes and hashes, runs the focused and both full suites, validates the linked evidence and environment, then runs the C12, F1 and F2 supplements before a reservation. Stop on any new failure and preserve its session ID. No automatic retries. See the [separate measurement proposal](MICRO_OVERHEAD_PROSPECTIVE_POLICY.md) if the original protocol needs a future reviewed amendment.

```powershell
Set-Location -LiteralPath (git rev-parse --show-toplevel) -ErrorAction Stop
.\run_mr33_f2.ps1 execute -Review '9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657' -Revision 'caa148ab1b88f44158ba63fd57aed2d44f83ef1e28399d211ede26673b158ebc'
Write-Host "MR33-F2 exit code: $LASTEXITCODE"
```
