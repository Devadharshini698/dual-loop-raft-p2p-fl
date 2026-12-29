# Native contribution delivery across ten training rounds

**Study design.** Each configuration was attempted once with seed 42. Five independent UDP Raft peers and five Flower clients ran on one Windows host. Five eligible contributions of 90 examples each were required. Every client used two local epochs at a learning rate of 0.2. N0 carried arrays through Flower, N1 used the direct application channel and N2 enabled one alternate relay hop where available. Standard Raft was common to all arms. Faults were scheduled application-socket refusals, not a general network outage.

## Progress and preservation

Each pair is ordered N1 / N2. Committed memberships count five per authorized round. Refusals are observed, not scheduled. Relay recoveries require authority receipt, inclusion and durable acknowledgement.

| Pair | Scenario | Rounds out of 10 | Memberships | Direct refusals | N2 relay recoveries | Pending clients by round |
|---|---|---:|---:|---:|---:|---:|
| MR1 | Healthy adapter | 10 / 10 | 50 / 50 | 0 / 0 | 0 | 0 / 0 |
| MR2 | One refusal, r3 | 2 / 10 | 10 / 50 | 1 / 1 | 1 | 5 / 0 |
| MR3 | Alternating, r2/4/6/8 | 1 / 10¹ | 5 / 50 | 1 / 4 | 4 | 5 / 0 |
| MR4 | Consecutive, r3–5 | 2 / 9² | 10 / 45 | 1 / 3 | 3 | 5 / 5 |
| MR5 | Rotating client, r1–5 | 0 / 10 | 0 / 50 | 1 / 5 | 5 | 5 / 0 |
| MR6 | Two clients at r3 | 2 / 10 | 10 / 50 | 2 / 2 | 2 | 5 / 0 |
| MR7 | Both routes unavailable | 2 / 2 | 10 / 10 | 1 / 1 | 0 | 5 / 5 |
| MR8 | Restoration on resubmission | 10³ / 10 | 50 / 50 | 1 / 1 | 1 | 0 / 0 |
| **Total** | **One matched seed** | **29 / 71** | **145 / 355** | **8 / 17** | **16** | **30 / 10** |

¹ Completed on retrospective review with a provisional reply timeout. ² Five direct deliveries in r10 failed the common Raft-view check. ³ Explicit resubmission reused five tensors. MR8-N2 reached r10 without resubmission.

MR0-N0 completed 10/10 rounds with 50 memberships in 211.36 s. It is excluded from the paired totals and application-transport denominators. N1 completed two of eight training schedules and N2 completed six. Excluding the retrospective MR3-N2 completion from the success numerator leaves five unambiguous N2 completions out of eight. All eight remain in the denominator.

N1 preserved 145 of 175 unique submitted updates and N2 preserved 355 of 365. These fractions condition on reaching a round. Against the fixed 400-membership budget per arm, N1 achieved 36.25% and N2 achieved 88.75%. The difference was 42 rounds or 210 memberships. At the first refusal common to each affected pair there were eight targeted client events per arm, including two in MR6. Seven were committed by forwarding in N2, zero immediately in N1 and one later in N1 by restoration. A further nine N2 refusals were only observable because the N1 arm had stopped. The resulting 16/17 is conditional on exposure.

## Communication and elapsed time

The byte columns include the four-byte frame prefix for completed sendall operations. They include traffic from uncommitted attempts. The denominator for B/round is the number of completed logical checkpoints. The elapsed difference is N2 minus N1. The relay column counts both relay request legs including framing and excludes replies.

| Pair | Bytes N1 / N2 | B/round N1 / N2 | N2 relay bytes | Seconds N1 / N2 | Difference, s |
|---|---:|---:|---:|---:|---:|
| MR1 | 72,410 / 72,410 | 7,241 / 7,241 | 0 | 267.67 / 259.84 | −7.83 |
| MR2 | 18,708 / 73,473 | 9,354 / 7,347.3 | 1,956 | 210.28 / 263.95 | +53.67 |
| MR3 | 11,468 / 76,662 | 11,468 / 7,666.2 | 7,824 | 164.92 / 333.97 | +169.05 |
| MR4 | 18,708 / 73,639 | 9,354 / 8,182.1 | 5,868 | 164.56 / 273.52 | +108.95 |
| MR5 | 4,228 / 77,725 | — / 7,772.5 | 9,780 | 111.64 / 187.86 | +76.22 |
| MR6 | 17,651 / 74,536 | 8,825.5 / 7,453.6 | 3,912 | 124.19 / 182.86 | +58.67 |
| MR7 | 18,708 / 18,708 | 9,354 / 9,354 | 0 | 118.64 / 116.91 | −1.74 |
| MR8 | 76,638 / 73,473 | 7,663.8 / 7,347.3 | 1,956 | 260.53 / 175.52 | −85.02 |
| **Total or pooled rate** | **238,519 / 540,626** | **8,224.8 / 7,614.5** | **31,296** | **1,422.44 / 1,794.42** | **+371.98** |

The 779,145 application bytes comprise 507,045 direct request bytes, 15,648 into and 15,648 out of the relay, 109,040 receipt requests, 45,264 provisional replies and 86,500 durable replies. This is 2,104 frames. The 5,285 replay bytes in MR8-N1 overlap these categories. Native Flower gRPC, Raft UDP, network headers and failed connection handshakes are unmeasured here.

Each successful forwarded update in rounds 1–8 accounted for 2,511 bytes including receipt exchange versus 1,448 for the corresponding healthy direct update. The observed incremental application cost is 1,063 bytes per such update, or 17,008 over 16. This matched-frame comparison is different from the 302,107-byte difference in total traffic, which includes unequal training progress. The lower pooled N2 bytes per committed round reflect the mix of interrupted and completed sessions. This is insufficient evidence of general bandwidth savings.

## Latency, model integrity and evaluation

| N2 pair | Included forwards | Median refusal to authority, ms | Median refusal to checkpoint, ms |
|---|---:|---:|---:|
| MR2 | 1 | 1,438 | 4,672 |
| MR3 | 4 | 39 | 3,405.5 |
| MR4 | 3 | 47 | 2,562 |
| MR5 | 5 | 47 | 2,110 |
| MR6 | 2 | 304.5 | 3,460.5 |
| MR8 | 1 | 860 | 2,407 |
| **All observed forwards** | **16** | **47** | **2,765** |

The first timestamp is DIRECT_FAILURE on the same host. Authority receipt ranged from 16 to 4,172 ms. The corresponding checkpoint range was 1,563–6,937 ms. Counting from DIRECT_ATTEMPT instead gives a median of 2,093 ms to authority receipt. MR6 shares a checkpoint across two client observations. MR7 lacks recovery latency. MR8-N1 took 76,953 ms from direct refusal to the recovered checkpoint, including resubmission. These timings include local scheduling and synchronous evidence writes.

The maximum absolute and L2 differences were zero for every reconstructed round, including partial prefixes. MR5-N1 has no comparable aggregate. All nine ten-round runs had the same checkpoint SHA-256, 0fe99aef5282c65e5ea510a0dbea8caf97792a108583f19c8f3be45cad28fbe3. All nine independently reconstructed models classified 150/150 synthetic test samples correctly on the same seed. No final accuracy is assigned to the other eight attempts. This is a consistency check on a simple workload. It does not measure failure-classifier quality or generalization. The audit details earlier test-split exposure.

## Figures and underlying data

The results directory results/revision11/11_8b/mr33 includes trials.csv, rounds.csv, preservation.csv, communication.csv, audit.json and pairs.json. A blank field denotes inapplicability or an unavailable measurement. Contribution rows distinguish commitment on a given attempt from preservation after replay.

1. figures/progress.svg shows all 17 prefixes, including the zero-round case.
2. figures/comparison.svg pairs completion with observed recovery exposure.
3. figures/communication.svg reports bytes per committed round and gross relay legs.
4. figures/latency.svg shows all 16 recovered updates and both latency endpoints.
5. figures/boundaries.svg distinguishes the four critical failure boundaries.

The observations are clustered within a single seed, recorded in a fixed execution order and exposed to changing host load. No inferential confidence intervals or causal superiority estimates follow from these pairs.
