# Application-Aware Fault Recovery in Raft-Coordinated Federated Learning — v1.0.0

A client sends a training update, the coordinator stops, and the reply never arrives. Did the update enter the saved model? This software follows that question from the first submission to the client's durable receipt. It pairs **Research Dashboard 12.5** with the retained evidence from **Revision 11.8B**.

![Dashboard 12.5 showing direct and relay progress across eight schedules](https://raw.githubusercontent.com/Devadharshini698/dual-loop-raft-p2p-fl/v1.0.0/docs/images/01-research-overview.png)

## Start here

Download **Raft_FL_Dashboard_v1.0.0.zip**, check its SHA-256 against **SHA256SUMS.txt**, then extract it. In the directory containing QUICK_START.md, run these commands in Windows PowerShell with 64-bit Python 3.12 installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
.\dashboard\START_RESEARCH_DASHBOARD.bat
```

Open http://127.0.0.1:8512/ locally. Choose **Failure Analysis → MR3 vs MR4** to compare an update that counted despite a timeout with a delivery that did not produce a new checkpoint. Presentation Mode provides a ten-step tour. The frontend is prebuilt. Ordinary use requires Python and the listed dependencies, with no Node.js installation.

[Quick start and source builds](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/v1.0.0/QUICK_START.md) · [Changelog](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/v1.0.0/CHANGELOG.md)

## What the software tracks

1. The client journals a submission keyed by session, round, base-model digest and contributor. A separate digest binds its content and example count.
2. A bounded relay can forward the same update after direct transport failure. Duplicate validation checks identity and content. Delivery alone gives no durable receipt.
3. The application checks leadership reports and submits selected membership for Raft authorization. Raft replicates the manifest. Model and contribution payloads use surviving local storage.
4. The coordinator persists the model and completed round together. On runner-managed resubmission it checks the authorized state and restores the durable checkpoint.
5. Clients match committed receipts against retained submission identities and digests. Unconfirmed records remain pending. A new Raft leader alone cannot restart Flower.

The dashboard separates illustrative simulations and protocol walkthroughs from recorded native results. AI & Telemetry contains demonstration readings and a separate simulator study. The formal native configurations used standard Raft without learned intervention.

## What the archived study found

| Cohort | Full completions | Durable checkpoints |
|---|---:|---:|
| Process recovery | 24/25 | 121/125 |
| Repeated delivery | 9/17 | 110/170 |
| Extended faults | 27/28 | 136/140 |

Across 70 configurations, 60 completed all scheduled rounds. The records contain 367 logical checkpoints at 369 Raft positions, 1,835 applied memberships, 1,660 matched durable adapter receipts and 49 pending client records. The 175 ordinary Flower memberships had no adapter receipt. All 332 available reference comparisons matched exactly. Auditors observed zero duplicate and zero unauthorized durable applications in these records.

Across eight paired seed-42 schedules, direct delivery reached 29/80 scheduled checkpoints and relay-enabled delivery reached 71/80, a difference of **52.5 percentage points**. The latter recorded **302,107 additional adapter-frame bytes**. Route, retry allowance and completed work differed. These bytes exclude Flower gRPC, Raft UDP and transport overhead. The C3, C9 and C10 interruptions recovered in **15/15** cases with explicit runner assistance.

## Downloads and verification

- **Raft_FL_Dashboard_v1.0.0.zip** contains the local application, production UI, required public records, instructions and notices.
- **Raft_FL_Experimental_Evidence_v1.0.0.zip** is the original portable derived export. Extract separately. With Python 3.12.10 and NumPy 2.5.4 on Windows, run `python -B verify.py` from its root. Read FINAL_REPRODUCIBILITY.md before comparing archive bytes across platforms.
- **Raft_FL_Dashboard_Screenshots_v1.0.0.zip** contains 18 genuine captures of the interface.
- **SHA256SUMS.txt** covers the three attached ZIP files. The evidence archive has its own separate 47-file manifest.
- GitHub supplies source archives for the release tag. For the complete historical checkout, use Git. The [research snapshot](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/c145dc28340fb423028d78210137e98c27458565) preserves the study implementation.

## Scope and limitations

These measurements predate the post-study engineering maintenance. The maintained software improves independent receipt reconciliation, stable contribution identity, study configuration checks, publication input verification and frontend dependencies. No new experimental evaluation of these changes is claimed.

The study used one Windows host, synthetic data, trusted participants, surviving local storage and explicit resubmission. It establishes neither independent-host durability nor a universal exactly-once guarantee. It does not establish that learned native recovery outperforms simpler methods. H42 remains partial because unknown and rejected responses are not separate terminal client journal states. The seed-43 healthy N2 timeout remains unresolved. MR3 was reassessed after a provisional timeout. MR4 stopped safely at nine of ten rounds. C4's prescribed stop and D10's reassessment remain in the ledger. Recharts 2.15.4 remains deprecated and its migration is deferred.

[Evidence and limitations](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/v1.0.0/results/revision11/11_8b/final/FINAL_LIMITATIONS.md) · [Post-study maintenance](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/v1.0.0/docs/ENGINEERING_MAINTENANCE.md)

## Citation and licence

Cite Devadharshini S, *Application-Aware Fault Recovery in Raft-Coordinated Federated Learning*, software version 1.0.0 (2026). See [CITATION.cff](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/v1.0.0/CITATION.cff). Project code is available under the [MIT License](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/blob/v1.0.0/LICENSE). The dashboard package includes third-party notices.
