# Related work and novelty assessment

## Verification method

The twelve named scholarly works were checked during final editorial review against Crossref DOI records or official USENIX, PMLR and arXiv pages. The retrieved title, author list, year, venue, DOI or official URL and retrieval timestamp are preserved in `manuscript/literature-verification.json`; `manuscript/references.bib` contains the corresponding machine-readable entries. **SWIM's Crossref record omits its publication year**; its 2002 year was checked against the OpenAlex record for the same DOI. Flower is cited as its 2020 arXiv preprint, not assigned an invented journal venue or DOI. A broad systematic literature search was not performed, so exhaustive novelty remains unproven.

## Closely related studies

| Verified work | What it establishes | Relationship to this project |
|:---|:---|:---|
| [Dautov and Husom, SEAMS 2024](https://doi.org/10.1145/3643915.3644093) | Raft election and log replication for self-recovery in FL, with a Flower proof of concept and re-election/traffic evaluation. Its abstract explicitly describes stateful FL recovery. | **Closest prior art.** Raft plus Flower or leader replacement is not a novelty claim. This project's final study instead compares protocol witnesses with local and shared-encoder advisory failure discrimination, and checks idempotent contribution/model recovery within a shared-disk fault model. It does not establish stronger host-loss recovery than the prior system. |
| [Ongaro and Ousterhout, USENIX ATC 2014](https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro) | Raft consensus and replicated-log safety. | The project's ML remains outside voting and quorum rules. Raft itself is not a contribution. |
| [Chandra and Toueg, JACM 1996](https://doi.org/10.1145/226643.226647) | Unreliable failure-detector theory. | Motivates the uncertainty between slow/unreachable and crashed peers; the project does not eliminate this impossibility. |
| [Hayashibara et al., SRDS 2004](https://doi.org/10.1109/reldis.2004.1353004) | Phi-accrual suspicion based on heartbeat history. | A relevant detector baseline, not the final four-arm confirmatory comparison. |
| [Das et al., DSN 2002](https://doi.org/10.1109/dsn.2002.1028914) and [Dadgar et al., DSN-W 2018](https://doi.org/10.1109/dsn-w.2018.00017) | SWIM indirect probing and Lifeguard local-health awareness. | Witness corroboration and local scheduling lag have antecedents. The final witness-only contrast isolates one protocol rule, not a new SWIM algorithm. |
| [McMahan et al., AISTATS 2017](https://proceedings.mlr.press/v54/mcmahan17a.html) and [Beutel et al., arXiv 2020](https://arxiv.org/abs/2007.14390) | FedAvg and Flower infrastructure. | The Flower application is a workload and recovery target, not a novel FL aggregation method. |
| [Collins et al., ICML 2021](https://proceedings.mlr.press/v139/collins21a.html) | Shared representations and personalized local heads in FL. | The failure classifier's shared encoder/local head follows this established design; usefulness for recovery was not shown in the final matrix. |
| [Bifet and Gavaldà, SDM 2007](https://doi.org/10.1137/1.9781611972771.42) and [Geifman and El-Yaniv, ICML 2019](https://proceedings.mlr.press/v97/geifman19a.html) | Adaptive-window drift detection and selective prediction. | The project uses related concepts but does not establish new drift or abstention theory. |
| [Shiozaki and Nakamura, IPDPSW 2025](https://doi.org/10.1109/ipdpsw66978.2025.00091) | Dynamic Raft election-parameter tuning from observed network conditions without changing core consensus. | Adaptive election timing alone is not novel. The current comparison concerns *cause-aware, corroborated* advice, and the ML arm installed none in the measured windows. |

## Defensible contribution and boundary

The defensible contribution is a **matched, evidence-audited evaluation** of witness corroboration, local classification and collaborative encoder sharing around a consensus-preserving Raft–Flower recovery path. It includes negative results: four witness-prevented handovers in specific simulator conditions, no operational ML advice, lower dual-loop held-out macro-F1 than local-only, and five pre-fault failures in the separate native study. It also distinguishes exact model/receipt integrity from latency or superiority. The architecture combines known ideas; the evidence does not justify claiming a fundamentally new consensus algorithm, the first Raft–FL integration, a novel FL training algorithm, or universal novelty of the combination.

## Remaining literature task

Before venue submission, a researcher should perform a broader systematic search for Raft-aware FL recovery, quorum-backed checkpointing, failure-discriminator gating and personalized collaborative failure detection, then read full papers to compare fault assumptions and claims. The DOI metadata and available abstracts establish relevant antecedents, but they do not by themselves settle exhaustive novelty or reproduce prior experiments.
