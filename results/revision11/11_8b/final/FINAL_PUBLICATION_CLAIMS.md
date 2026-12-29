# Publication claims and remaining work | 11.8B

## Evidence-aligned results paragraph

We evaluated application-aware contribution recovery using five Raft peers and five Flower clients on a single Windows host. Across five seeds, runner-managed resubmission restored all 15 deliberately interrupted five-round workloads. One of five healthy adapter runs timed out after the first round. Across eight paired ten-round schedules at seed 42, the forwarding-enabled configuration committed 71 of 80 scheduled rounds and the direct-only configuration committed 29. Forwarding preserved 16 of 17 observed direct-path refusals, including seven of eight client events at the first refusal common to both configurations. Each matched forwarded update used 1,063 additional application-frame bytes. One forwarding run finished on retrospective review after a provisional response timeout. Another stopped after nine rounds when participant views of the leader diverged. In 28 extended controls, 27 runs finished all five rounds and the remaining control stopped as prescribed after relay termination. Across the three separately evaluated cohorts, all available non-reference checkpoint comparisons matched the healthy model trajectory exactly. No duplicate or unauthorized durable application was observed.

## What can be claimed

| Defensible claim | Required qualifier |
|---|---|
| The implementation separates a received payload, authorized membership, durable application and client acknowledgement. | This is the experimentally tested contribution. A new Raft algorithm, or priority for combining Raft and Flower, is outside this evidence. |
| Forwarding enabled additional progress in selected refusal schedules. | Report the direct-only arm, early stops, one seed, fixed execution order, 7/8 common exposures, 16/17 observed N2 exposures and both byte costs. |
| Process failures at the tested boundaries can preserve exactly reconstructed application state. | Mention explicit runner resubmission, surviving local storage and five required participants. |
| Committed effects remained unique in the observed histories. | Repeated work, duplicate frames and repeated identical physical entries occurred. The claim is about durable logical effects. |
| The system preserved a valid prefix in the observed minority and unavailable-route cases. | Quorum observations are bounded. Some training schedules failed to finish. |

## Claims to remove or narrow

* Do not report a pooled success percentage for 70 configurations. The three schedules and endpoints differ.
* Do not equate qualifying 28 outcomes with 28 completed training runs. Preserve the original D10 disposition as well as the reassessment.
* Do not claim uninterrupted or autonomous Flower takeover, independent-host durability, Byzantine protection, universal Raft correctness, or four-state client classification.
* Do not infer end-to-end network savings, encoder-compression benefit, improved model accuracy, better crash prediction or ML superiority. Standard Raft was common to the native cohorts.
* Avoid interpreting 47 ms as total recovery, C12's 31 ms as election time, or nine scheduled-run completions in M as nine paired wins.

## Roadmap review

The available specifications assign *full performance benchmarking* to 11.8C and reserve an independent final evaluation for 11.9. They do not prescribe an approved 11.8C matrix, sample count, deadline or acceptance threshold. No additional numbered phase or experiment is inferred.

| Work item | Required before which claim | Status and next action |
|---|---|---|
| 11.8B integrity and controlled recovery | Single-host correctness and descriptive results | Closed. Use the present audit with all unsuccessful runs. No further reservation is needed. |
| Manuscript synchronization | Submission of the current bounded paper | Replace the interim 17/28 status and pending cases, align the abstract and conclusion, cite the three denominators, include sensitivity to MR3 and D10 and preserve H42 as partial. Review venue page limit, anonymization and artifact policy. |
| 11.8C full performance evaluation | General latency, throughput, scaling, efficiency or comparative performance claims | Pending, separately authorized work. Prespecify comparable work, timing endpoints, resource and traffic boundaries, unsuccessful-run handling and uncertainty before any performance comparison. No new matrix was created here. |
| 11.9 independent research evaluation | Independent generalization or final superiority claims under the existing roadmap | Pending. Keep 58000–58049 and 61000–61049 reserved and isolated from tuning. This audit did not open or use those populations. |
| Beyond the documented phases | Expanded guarantees only | Independent machines, loss of the coordinator disk, autonomous replacement, complete H42 client state traces and adversarial behavior are optional for this bounded paper. They require new evidence for stronger claims. |

The roadmap basis is the original 11.8B specification immediately before section 20, the 11.8B.2 performance deferral, the 11.5 independent population reservation and the 11.6 holdout instructions. The local protocol and control names are indexed in [the reproduction guide](FINAL_REPRODUCIBILITY.md).

**Submission estimate.** No native runtime remains for 11.8B. Allow 45–75 minutes for the manuscript and figure update and 30–45 minutes for a clean build, citation, venue and evidence check. Plan roughly 75–120 minutes before submission of the bounded paper, excluding coauthor approval and venue-specific changes. A credible duration for 11.8C or 11.9 needs an approved scope. Neither belongs in the remaining editing estimate.
