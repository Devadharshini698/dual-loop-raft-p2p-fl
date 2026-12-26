# Native validation results

All executed network trials used separate processes and real local sockets on one Windows host. No independent Linux host or VM was used. Python 3.12.10, NumPy 2.5.4 and Flower 1.40.0 were present. The Windows Application Control result is retained as a failed native attempt, including the worker error and server logs.

| Check | Status | Evidence |
| --- | --- | --- |
| Healthy native Flower workload | FAIL | Five UDP voters elected a leader and Flower started the ServerApp. Client worker execution was blocked by WinError 4551. The CLI timed out at 260 s and SQLite recorded zero completed rounds. |
| Native leader replacement | PASS | Four single-host UDP pilots used a confirmed process kill, a new majority leader and a higher boot ID on restart. |
| Native federated training recovery | NOT EXECUTED | The healthy Flower prerequisite failed. No fault injection ran during Flower training. |
| Retry-safe model application | PARTIAL | SQLite, manifest and replay tests passed. The UDP pilots verified repeated requests commit one logical manifest per replica. Actual Flower application retries were not exercised over sockets. |
| Single-host durability | PASS | Tested for Raft process restart and local SQLite transaction/replay; complete Flower workload restart remains unverified. |
| Independent-host durability | NOT EXECUTED | No independent-host infrastructure was available. |
| Native performance improvement | NOT EXECUTED | Timing and byte observations below are descriptive single trials using manifest fixtures. They do not establish a recovery-policy benefit. |
| TLC bounded verification | NOT EXECUTED | No TLC tool JAR available. Previous Python bounded exploration remains separate. |

## Local UDP leader replacement

The controller monotonic interval starts after observing the old process's exit and ends at a majority-confirmed successor status. The interval includes status and polling delay. Payload counters are the sum of the last samples across peer incarnations. These runs submit a round-shaped manifest fixture twice before and after replacement; this is a Raft workload, without Flower training or model aggregation.

| Nodes | Policy | Observed successor ms | UDP application payload bytes sampled | Manifest count per replica | Artifacts |
| ---: | --- | ---: | ---: | ---: | --- |
| 3 | standard | 344 | 35,504 | 1 | [audit](../results/experiments/native_validation/udp-9f61a0db4f/audit.json) |
| 3 | witness | 391 | 33,848 | 1 | [audit](../results/experiments/native_validation/udp-d023cc70cc/audit.json) |
| 5 | witness | 422 | 77,919 | 1 | [audit](../results/experiments/native_validation/udp-508bfd3711/audit.json) |
| 7 | standard | 344 | 169,679 | 1 | [audit](../results/experiments/native_validation/udp-2fd703f9ee/audit.json) |

All four returned consistent committed prefixes and zero ready status samples. Encoder sharing was disabled in these fixture runs. The first two UDP attempts remain in the same result directory and retain their Windows file handling failures. The retry used the platform-specific create-only rename and retried transient access errors while reading status.

## Separate native learning run

The existing five-peer loopback learning driver ran 12 controlled outage/restart cycles. It recorded **19 protocol-derived training updates**, **four committed shared encoder versions installed across all five peers**, and no audit errors. Classifier-ready predictions and applied ML timer changes both remained at **zero**. This validates learned encoder exchange and installation on one host, under the driver's controlled native UDP conditions. [Learning audit](../results/experiments/native_validation/learning-loopback-f22328d5/learning-audit.json)

## Commands and retained evidence

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m physical_testbed.validation_pilot --peers 3 --policy standard --port 24900
.venv/Scripts/python.exe -m physical_testbed.validation_pilot --peers 3 --policy witness --port 24910
.venv/Scripts/python.exe -m physical_testbed.validation_pilot --peers 5 --policy witness --port 24920
.venv/Scripts/python.exe -m physical_testbed.validation_pilot --peers 7 --policy standard --port 24930
.venv/Scripts/python.exe run_loopback_flower_resume.py --udp-only --learn-cycles 12 --port 23960
.venv/Scripts/python.exe run_loopback_flower_resume.py --raft-manifests --port 23860
wsl --list --quiet
```

The full suite finished with **237 passed in 90.81 s, zero warnings**. All 55 core modules remain below 250 lines. The native Flower attempt returned exit code 1 after the healthy CLI timeout. WSL enumeration returned exit code 1 with access denied. [Flower ServerApp log](../results/experiments/native_validation/flower-loopback-e6bf0627/healthy.log) · [Client worker error](../results/experiments/native_validation/flower-loopback-e6bf0627/supernode0.log)

CPU samples and payload traffic by Raft message type are in the UDP audit artifacts. No Flower application traffic, native held-out accuracy, memory measurements or interrupted-round metrics were collected. There were too few trials for a variability estimate or confidence interval. Keep the matched recovery stages gated on a successful healthy run on an authorized host.
