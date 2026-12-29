# Seed 43 healthy N2 runtime failure

The V2.1 formal slot 43-smoke-N2, attempt 15f367cc5dd04de1a461b5079a77bb42, links smoke-908aeaffc4 and work/ev21/work/loopback-b9d27d91. The frozen record reports 635.425 s wall time, with a 600 s submission timeout and controller failure. This healthy case has no crash injection or resubmission. It remains TIMEOUT.

| Evidence | Nodes 1–4 each | Node 5 |
|---|---:|---:|
| Train messages received | 2 | 2 |
| Train responses sent | 2 | 1 |
| Direct controls | 2 | 1 |
| WinError 10038 log lines | 0 | 3 |

The repeated stack output does not identify three independent failures. In supernode4.log lines 35–39 the second train instruction reached the SuperNode and ClientApp startup began. Lines 56 and 115 identify SendTaskHeartbeat and PullMessages. Lines 101–104 and 180–183 reach the invalid socket. Line 189 reports Flower exit code 800, without proving a Windows process exit code of 800. See timeout.json for event counts, trajectory and journals. Round one had five receipts and agreed with the seed-43 N0 aggregate and checkpoint. Round two had four submissions, receptions and validations, four pending journals, zero collections, no new committed manifest and no second checkpoint. All five stored logs agreed at commit index zero. No safety violation was detected in the surviving evidence.

## Installed source investigation

Python 3.12.10, Flower 1.40.0, grpcio 1.84.0, HTTPX 0.28.1 and HTTPCore 1.0.9. Flower requires HTTPX >=0.28.1 and <1.0.0, grpcio >=1.70 and <2. HTTPX requires httpcore 1.*. The versions satisfy these declarations.

* flwr/supernode/runtime/run_clientapp.py lines 147–151 start the task heartbeat and then pull task input through the same RuntimeHttpClient. The exit handler stops the sender and closes the client. This is process-local sharing. The logs provide no evidence of a shared connection across all clients.
* flwr/supercore/runtime/runtime_http_client.py and flwr/supercore/protobuf/client.py route both calls through the underlying synchronous HTTPX client. HTTPX's installed Client docstring explicitly permits sharing between threads.
* httpcore/_sync/connection_pool.py around 288 tests connection expiry. http11.py around 283 checks readability of an idle socket. On Windows httpcore/_utils.py line 33 calls select.select. Windows rejected the descriptor with WinError 10038. The traceback does not show who closed or invalidated it.
* The frozen run_loopback_flower_resume.py lines 358–367 launch SuperLink then the five SuperNodes with readiness checks. Lines 574–580 handle direct children. The failure occurred during round two, well before controller teardown. Seed 42 and healthy 43 N0 completed earlier. There is no original per-process socket or handle time series, so cumulative leakage and startup ordering cannot be established. Late SuperExec output is a separate observation.

A heartbeat versus request lifecycle race remains plausible. No basis was found for blaming the seed, participant identity, journal fsync or a specific upstream release. No live upstream tracker was available for verification. Relevant upstream references for follow-up include [HTTPX Client](https://www.python-httpx.org/api/#client), [HTTPCore 1.0.9](https://github.com/encode/httpcore/tree/1.0.9) and [Winsock errors](https://learn.microsoft.com/en-us/windows/win32/winsock/windows-sockets-error-codes-2). No dependency or security setting changed.

## Development qualification

Zero native reproductions executed here. The managed preflight was denied temporary-file access. The recurrence rate is unknown. Use the ordinary PowerShell procedure in the continuation amendment. Each invocation launches at most one fresh smoke N2 seed 43 diagnostic. Three maximum. Do not pool them with formal runs. Even three clean attempts would only establish an intermittent symptom unreproduced in those attempts.

Read ownership.jsonl alongside processes.json, events, study0.log, SuperLink, all five SuperNode logs and controller logs. The observer samples job members about every two seconds during diagnostics, including creation FILETIME, image, handle and thread counts and IPv4 TCP/UDP table entries when accessible. These are endpoints, not a complete inventory of socket handles. Compare the last sample per process to the first, distinguishing PID reuse by creation time. Disappearance bounds termination between observations. Short-lived workers can escape sampling. Direct-child exit codes and available durable PID/boot records are separate. Successful heartbeat counts, exact HTTP socket close order and every worker exit status may be unavailable. Resource observation adds scheduling and I/O overhead.
