# Encoder transfer and local adaptation

The controlled study used five peers, common seed-42 initialization,
the same ordered protocol observations for each arm and the same local
heads throughout each run. All peers met readiness on training data.
The majority reference used the most frequent training label. The oracle
reference used injected classes on those same resolved training samples
only. It was excluded from operational recovery.

| Peer | Link | Crash | Healthy/slow | Local updates | Local macro-F1 | Dual robust macro-F1 | Local replay macro-F1 | Dual replay macro-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 46 | 4 | 13 | 63 | .316 | .572 | .486 | .475 |
| 1 | 35 | 4 | 20 | 59 | .409 | .460 | .484 | .386 |
| 2 | 46 | 4 | 15 | 65 | .321 | .321 | .321 | .321 |
| 3 | 40 | 4 | 11 | 55 | .325 | .325 | .325 | .325 |
| 4 | 41 | 4 | 15 | 60 | .328 | .328 | .328 | .328 |

Each arm used 302 distinct training gaps. Replay arms made 78 additional
optimizer steps from earlier resolved examples. Replay never creates a new
label or increases readiness. Compare local and shared arms with the same
replay configuration for matched optimizer budgets. The non-replay versus
replay comparison includes the cost of extra updates.

The fixed-rate sharing arm kept local gradient updates but disabled drift
acceleration. The mean arm averaged each parameter uniformly. Robust
sharing used the existing drift- and confidence-weighted trimmed mean.
Each exchange checked the installed checksum and exact preservation of
each head. The simulator installed encoders synchronously after each of
five training blocks. Native commits are measured separately.

## Immediate effect of installation

The table counts 25 paired validation comparisons per arm. Each compares
the same peer and evaluation set immediately before and after installation.
The comparisons reuse examples across versions. The difference is the
mean of peer-level macro-F1 changes.

| Method | Improved | Declined | Tied | Mean change |
|---|---:|---:|---:|---:|
| Fixed-rate sharing | 2 | 2 | 21 | −.0008 |
| Dual mean | 7 | 3 | 15 | +.0176 |
| Dual robust | 4 | 3 | 18 | −.0015 |
| Dual weighted | 1 | 2 | 22 | −.0168 |
| Dual replay | 2 | 6 | 17 | −.0215 |
| Dual combined | 2 | 4 | 19 | −.0134 |

The largest observed decline in robust sharing was about 0.155 for peer
0 at version four. The unchanged head received a changed representation.
The data show a performance decline at that boundary. They cannot
identify a unique causal mechanism for the decline.

On the pooled 438 held-out gaps, robust sharing raised macro-F1 from
0.3806 to 0.4377. It increased correct healthy/slow predictions from
32 to 59. The crash and link counts were identical. With replay, sharing
reduced macro-F1 from 0.4796 to 0.4328. The two averaging strategies
produced identical pooled confusion matrices without replay. The
rare cohort contained only three crashes. Every arm predicted all three
correctly, so it offers little evidence about rare-crash generalization.

These cases demonstrate both positive and negative transfer. The pilot
does not support a general benefit from encoder sharing or a recovery
advantage. The paired effect is specific to the sampled observations.
[Training history and encoder checksums](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/training_history.json) ·
[Per-peer metrics](../results/experiments/calibration_heldout/26d5bd3dcc5c45b3a3a4bb75484eccc1/test_metrics.json) ·
[Installation deltas](../results/experiments/calibration_diagnostics/ff9deb5125b1480c9708ba3c0f661a62/diagnostics.json)
