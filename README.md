# Application-Aware Fault Recovery in Raft-Coordinated Federated Learning

When a client sends a training update and gets no reply, did the update enter the saved model? This repository connects the original contribution to a Raft-authorized membership list, a durable model checkpoint and a receipt the client can check later.

[Experimental audit](results/revision11/11_8b/final/FINAL_EXPERIMENTAL_AUDIT.md) · [70 run records](results/revision11/11_8b/final/FINAL_RESULTS.csv) · [Figures](results/revision11/11_8b/final/FINAL_FIGURES.pdf) · [Limitations](results/revision11/11_8b/final/FINAL_LIMITATIONS.md) · [Source and evidence guide](docs/README.md)

## Explore the research

![Research overview with the three native cohorts and their denominators](docs/images/01-research-overview.png)

A new leader can coordinate the next round while a client still has no way to tell whether its last contribution counted. Retrying blindly risks counting an update twice. Discarding it can lose work. This project traces the **same contribution** across delivery, authorization, model publication and client acknowledgement. The central question is what a participant can establish after an interruption.

### Install and launch the dashboard

Use Python 3.12 and Node.js 24 with npm. From a fresh checkout in Windows PowerShell:

```powershell
git clone https://github.com/Devadharshini698/dual-loop-raft-p2p-fl.git
Set-Location dual-loop-raft-p2p-fl
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
npm.cmd ci --prefix dashboard/frontend
npm.cmd run build --prefix dashboard/frontend
.\dashboard\START_RESEARCH_DASHBOARD.bat
```

Open [localhost on port 8512](http://127.0.0.1:8512/) and select **Presentation Mode** for a ten-step tour. The interactive simulation illustrates protocol behavior. The evidence explorer reads the recorded native trials. Launching the dashboard starts no native training workers.

[Linux and macOS setup, Windows build alternative and checks](dashboard/README.md) · [Four-minute walkthrough](dashboard/DEMONSTRATION.md)

## Two recorded outcomes

| Native run | What the network reported | What the application saved |
|---|---|---|
| MR3-N2, round 2 | Client 1 timed out waiting for a relay reply. | The update arrived later, entered the authorized membership once and received a matching receipt. The run completed 10 rounds. |
| MR4-N2, round 10 | All five payloads arrived. | Only two reports agreed on the leader in the newest term. The application required three and stopped before authorization. Round 9 remained current. |

MR3 was reassessed using the original records. MR4 was an unexpected safe stop. The leadership reports were client observations, distinct from Raft election votes. See the [original and reviewed outcomes](results/revision11/11_8b/final/FINAL_RESULTS.json).

![MR3 and MR4 delivery and authorization comparison](docs/images/12-MR3-versus-MR4.png)

## Native results

Five Flower clients and five Raft voters ran as separate processes on one Windows host. The workload was a synthetic, non-IID softmax classification task. The primary measures were training progress, contribution integrity and agreement with healthy model checkpoints.

| Study | Full training runs | Durable rounds | Matched adapter receipts |
|---|---:|---:|---:|
| Process interruption and controls | 24/25 | 121/125 | 480 |
| Repeated delivery and reference | 9/17 | 110/170 | 500 |
| Targeted failures | 27/28 | 136/140 | 680 |

- **Delivery.** Across eight paired schedules at seed 42, direct delivery completed 29/80 planned rounds. Allowing a conditional one-hop relay attempt completed 71/80. The gain was 52.5 percentage points of scheduled progress. The policy changed both route and attempt budget. Measured adapter traffic increased by 302,107 bytes, including traffic from longer runs. This count excludes Flower orchestration and Raft traffic.
- **Recovery.** All 15 planned process interruptions recovered through explicit runner resubmission with local storage intact. The separate healthy seed-43 relay control timed out. C4 met its safety criterion by stopping early.
- **Integrity.** The audit reconstructed 367 logical checkpoints across 70 configurations. All 332 nonreference comparisons matched the healthy model at the same seed and round. Across 1,835 applied memberships, the audit observed zero duplicate or unauthorized durable applications. The 49 pending client records are separate from the 1,660 matched adapter receipts.

These observations cover the recorded cases. They establish neither universal exactly-once execution nor automatic failover after loss of a machine or disk.

<details>
<summary>Inspect model integrity and the comparison denominator</summary>

![Model integrity and checkpoint comparisons](docs/images/14-model-integrity.png)

</details>

## System architecture

![Control, payload, Raft and checkpoint paths](docs/images/02-architecture-protocols.png)

The native study uses Python, Flower, NumPy, UDP Raft and local SQLite. The research dashboard uses FastAPI, WebSockets, React, Vite, Cytoscape and Recharts.

### How recovery works in the formal adapter trials

1. A client journals its contribution before sending. Its identity binds the session, round, base model and client. A separate digest covers the tensors and sample count.
2. In adapter modes, framed TCP carries the update. Flower carries the corresponding control metadata. A relay forwards the same payload. The collector checks the identity and removes compatible duplicates.
3. At least three distinct, unambiguous voter reports must agree on the leader in the newest observed term. All five eligible updates must match that view. The server stages the tensors locally. Raft voters communicate over UDP and commit the ordered membership manifest by majority.
4. The server checks commitment and saves the model and completion record in one SQLite transaction. A later eligible client callback can reconcile a matching receipt. A missing final callback can leave the client uncertain.

<details>
<summary>Follow a contribution through one relay attempt</summary>

![Illustrative relay recovery walkthrough](docs/images/08-relay-recovery.png)

</details>

The standalone Flower example defaults to a minimum of three clients with persistence disabled. See the [formal configuration](docs/README.md#implementation-map) before comparing results.

## Post-study software maintenance

The maintained Flower adapter validates contribution identities and checks independent pending receipts. The generic three-client minimum remains available. An explicit five-client settings check is described in the [engineering notes](docs/ENGINEERING_MAINTENANCE.md). The published results predate these changes.

## Verify the published files without running an experiment

From this checkout, use Python 3.11 or newer. The following read-only check uses the standard library. It checks the pinned manifest, all 47 file hashes and the published run totals.

```sh
python -B tools/verify_publication.py
```

For identity and numerical checks, follow the [guarded read-only procedure](docs/ENGINEERING_MAINTENANCE.md#read-only-verification) on a clean checkout. For historical provenance, see the [original verification guide](results/revision11/11_8b/final/FINAL_REPRODUCIBILITY.md) and its qualified Windows environment. The [source guide](docs/README.md) explains platform-dependent archive bytes and which parts of that guide require private originals.

## Research history and scope

The [frozen evidence snapshot](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/c145dc28340fb423028d78210137e98c27458565/results/revision11/11_8b/final) identifies the reference data independently of branch names. Versioned paths are retained for reproducibility.

The [simulator and classifier studies](docs/README.md#simulation-and-early-studies) are separate. The formal native study used standard Raft without learned intervention. The shared classifier did not reduce unnecessary handovers relative to standard Raft in the retained operational comparison.

The repository's original Observatory and early manuscript are historical materials. See the [version guide](docs/README.md#historical-materials) before using them.

## Repository guide

| Path | Purpose |
|---|---|
| [dashboard](dashboard/) | Current research dashboard, launchers and focused checks |
| [flowerapp](flowerapp/) and [physical_testbed](physical_testbed/) | Flower application and native peer runtime |
| [src](src/) and [tests](tests/) | Simulation, learning components and regression coverage |
| [Final evidence](results/revision11/11_8b/final/) and [tools](tools/) | Retained records and read-only publication check |
| [docs](docs/README.md) | Research milestones, verification boundaries and historical materials |
| [frontend](frontend/) and [server](server/) | Original Observatory on port 8501 |

## License

[MIT license](LICENSE)
