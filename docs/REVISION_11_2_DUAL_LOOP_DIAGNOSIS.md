# Revision 11.2: local versus encoder sharing

Five peers each train on ten independent chronological seed blocks. The five local heads start from the same reproducible initialization, remain private, and are not averaged in the robust dual treatment. At each of ten sharing steps, distinct peer reports travel over the existing simulated Raft channel; the leader aggregates a shared encoder, commits its version, and every peer installs the committed payload. `Exchange.commit` checks the committed log entry and shared checksum and asserts the local head is unchanged. The focused integration regression also checks five distinct contributors, nonzero learned encoder differences and actual ML traffic.

| Training cohort | Peer 0 | Peer 1 | Peer 2 | Peer 3 | Peer 4 |
|---|---:|---:|---:|---:|---:|
| Legacy resolved labels | 848 | 860 | 846 | 840 | 860 |
| Legacy resolved agreement | .639 | .655 | .656 | .625 | .663 |
| V2 resolved labels | 408 | 423 | 430 | 383 | 435 |
| V2 resolved agreement | .804 | .835 | .826 | .809 | .818 |
| Crash labels per peer, either policy | 80 | 80 | 80 | 80 | 80 |

The peers have heterogeneous link/healthy label counts but **identical crash counts** by construction of these seed blocks. Thus this experiment cannot establish a benefit under rare-crash client heterogeneity. Full class distributions and per-peer truth matrices are in `training_label_by_peer.json`.

There were ten actual shared-encoder installations per dual model, each with five contributors. For legacy dual, final-step report sample counts were 84–90 and drift/confidence weights 40.70–57.23; for V2 dual, sample counts were 41–46 and weights 17.61–20.68. The final mean L2 distance between submitted and committed encoders was .212 (legacy) and .059 (V2). Total **pretraining** transport for legacy dual was 342,093 ML bytes plus 152,016 protocol bytes; V2 dual used 340,911 ML bytes plus 152,016 protocol bytes. These costs are separate from the later recovery trial traffic.

An immediate before/after check on five validation seed blocks found mean macro-F1 change per installation of −.0065 for legacy dual and +.0016 for V2 dual. The ten individual changes vary in sign; the last V2 installation changed validation macro-F1 by −.0015. These repeated within-training values are diagnostics, not independent confidence intervals. The saved `training_diagnosis.json` includes every installation, contributing sample count, weight, checksum and before/after score.

On independent held-out seeds, M2 legacy dual scored macro-F1 .655 versus M1 local .671. V2 M4 dual scored .651 versus M3 local .626; the paired per-seed mean gain was .024 with approximate 95% interval [.008, .040]. The result is **policy-dependent**, and the stronger V2 dual score did not translate into superior recovery: it installed seven extensions versus 66 for matched witness-only and had six unnecessary handovers versus zero. Legacy local and dual were operationally identical on the matched trials despite differing probabilities.

The evidence does not isolate a single correctable aggregation fault. Supervision noise, lower V2 coverage, selected operational evidence, feature shift and limited crash heterogeneity all plausibly contribute. No new aggregation algorithm or unvalidated correction was introduced. This is the planned A (local) versus B (existing robust sharing) ablation; C was contingent on an identified lightweight defect and was not added. A broader non-IID failure cohort and untouched final seeds are required before claiming stable positive or negative transfer.
