# Revision 11.8B | Final independent experimental audit

**Verdict A — Experimental phase closed. The evidence is publication-ready for a bounded, single-host recovery study.** All 70 formal configurations have distinct attempts, native run directories and terminal outcomes. The final 11 complete the extended ledger. No configuration remains unreserved. No replacement trial was needed. This judgement covers the evidence package. The interim manuscript still needs its results and limitations synchronized before submission.

**Main finding.** A second delivery path preserved 16 of 17 observed refused contributions. It could neither supply a missing Flower control response nor resolve incompatible views of the leader. When the eligible set was incomplete, preserving the last valid model was a different outcome from finishing training.

## 1. What was counted

The three designs have different units, versions, interventions and stopping conditions. The table reports full scheduled training separately from integrity. No pooled success rate is appropriate.

| Formal cohort | Design | Full schedules | Durable rounds / scheduled | Physical manifest entries | Applied client memberships | Durable client receipts / eligible | Pending |
|---|---|---:|---:|---:|---:|---:|---:|
| R · Native recovery | 5 conditions × 5 seeds | 24/25 | 121/125 | 121 | 605 | 480/480 | 4 |
| M · Multi-round forwarding | 8 pairs + 1 reference | 9/17 | 110/170 | 110 | 550 | 500/500 | 40 |
| X · Extended boundaries | 17 original + 11 continuation | 27/28 | 136/140 | 138 | 680 | 680/680 | 5 |

The extended cohort satisfied 28/28 prescribed outcomes after the documented D10 reassessment. C4 required a safe stop and remains incomplete for training. N0 uses native Flower array delivery. Its 125 R and 50 M memberships have no adapter receipt protocol. N1 uses a direct application channel. N2 permits one relay hop. All designs used standard Raft, five voters and five required clients on one Windows host.

**Accounting.** R retains the first seven V2.1 slots and the next 18 B.1 slots. M retains 7 original, 2 first-continuation and 8 second-continuation slots. X retains 17 original and 11 MR33-F2 slots. No smoke run enters by name alone. Only the formal healthy controls are counted. The two early development and two diagnostic executions, three multi-round development controls, 14 extended development controls, verifier checks, replays of evidence, and copied reference material are excluded. Prior failed qualifications remain historical records. No formal run was relaunched.

| Scope | Source of independent checks | Result |
|---|---|---|
| Combined report | Byte-level SHA-256 of the named JSON, cross-checked with the supplied digest | Exact match |
| Original 25 | Frozen verification on disposable copies, original ledgers and retained native evidence | 25 matching records, including the timeout |
| Multi-round 17 | Three linked ledgers, member seals, reassessments and regenerated trials, rounds, preservation and communication tables | All four tables agree |
| Extended 28 | Original 17, independent D10 evidence, all 11 later terminal records and assessment outputs | Agrees with combined report, no open slots |
| Direct reconstruction | Fresh reading of SQLite, five persisted voter states per run, client journals and ordered application events | 350 voter files, 367 logical checkpoints, 1,835 applied memberships and 49 pending records accounted for |

The audited file is `work/x33/batch/formal-f2-summary-fae9e24df45a42219c849fae9b8d2454.json`. Its SHA-256 is `de2f97dbae5db17328ccc7ddb47ce7b270451b91b0a308cf717dbf42815faf7b`. The wrapper exit of zero was reported by the operator. The ledgers, terminal states and counts independently establish closure. An individual controller can exit nonzero on a stopped run.

## 2. Native crash recovery

| Condition | Full / attempted | Durable rounds | Round progression | Exit to progress, median [range] s | Sample SD, s | Restart to progress, median s |
|---|---:|---:|---|---:|---:|---:|
| N0 healthy | 5/5 | 25 | 0 → 5 | — | — | — |
| N2 healthy | 4/5 | 21 | One stop at 1 | — | — | — |
| C3 client after forwarding | 5/5 | 25 | 0 → 1 → 5 | 100.875 [100.110–124.422] | 10.397 | 9.813 |
| C9 after authorization | 5/5 | 25 | 0 → 1 → 5 | 61.469 [58.454–63.609] | 1.848 | 7.328 |
| C10 after checkpoint | 5/5 | 25 | 0 → 2 → 5 | 62.703 [61.016–66.282] | 2.214 | 7.437 |

Each of the 15 deliberate interruptions has an armed fault, an observed worker exit of 86 and distinct worker boot identities. The runner resubmitted the Flower job. The endpoint is the first new durable round after recovery. The exit interval includes waiting and orchestration. The second clock starts at the recorded recovery start. Medians across the 15 interventions were 63.609 s and 7.437 s respectively.

* **C3.** The authority received node1's forwarded payload in round 2. The client died before its Flower control returned. Replay reused the same identity and digest and produced one membership.
* **C9.** The ServerApp died after authorization and before the round-2 checkpoint. The restored stage and two authorization observations per run led to a single persisted round 2.
* **C10.** The ServerApp died after round 2 persisted and before acknowledgement reconciliation. Recovery advanced to round 3. All 25 affected round-2 client receipts matched the retained submissions across the five trials.
* **Healthy N2, seed 43.** One round persisted. Four later submissions remained pending. Node5 lacked a second training response. The Flower HTTP path logged WinError 10038 and Flower code 800. The 600 s submission deadline expired at 635.425 s total recorded elapsed time. This is a healthy infrastructure timeout. The precise socket invalidation cause remains unresolved. The later diagnostic does not replace it.

Descriptive 95% Wilson intervals are 79.6–100% for 15/15 interrupted runs and 80.5–99.3% for 24/25 overall in R. Each 5/5 arm spans 56.6–100%. Shared host, related seeds, different fault types and the version boundary limit the independent-binomial interpretation. [Timing and uncertainty table](tables/01_recovery.csv) · [Figure 1](figures/01_recovery.svg)

## 3. Multi-round forwarding

Each entry is N1 / N2. Each paired schedule uses seed 42 and ten planned rounds. MR0-N0 separately completed 10/10. The paired numerators include only the eight schedules below.

| Pair | Condition | Rounds | Direct refusals | Durable N2 forwards | Pending | Application bytes |
|---|---|---:|---:|---:|---:|---:|
| MR1 | Healthy | 10 / 10 | 0 / 0 | 0 | 0 / 0 | 72,410 / 72,410 |
| MR2 | One refusal | 2 / 10 | 1 / 1 | 1 | 5 / 0 | 18,708 / 73,473 |
| MR3 | Alternating | 1 / 10 | 1 / 4 | 4 | 5 / 0 | 11,468 / 76,662 |
| MR4 | Consecutive | 2 / 9 | 1 / 3 | 3 | 5 / 5 | 18,708 / 73,639 |
| MR5 | Rotating client | 0 / 10 | 1 / 5 | 5 | 5 / 0 | 4,228 / 77,725 |
| MR6 | Two simultaneous | 2 / 10 | 2 / 2 | 2 | 5 / 0 | 17,651 / 74,536 |
| MR7 | Both unavailable | 2 / 2 | 1 / 1 | 0 | 5 / 5 | 18,708 / 18,708 |
| MR8 | Restoration | 10 / 10 | 1 / 1 | 1 | 0 / 0 | 76,638 / 73,473 |
| **Matched totals** | **Eight pairs** | **29 / 71** | **8 / 17** | **16** | **30 / 10** | **238,519 / 540,626** |

Full schedules were 2/8 and 6/8. The difference of 42 rounds corresponds to 145/400 and 355/400 planned memberships. Among unique submissions actually observed, the counts were 145/175 and 355/365. Stopping changes exposure. Of eight first-refusal client events common to both arms, N2 recovered seven through the relay. N1 recovered none immediately and one later on resubmission. The other nine N2 refusals occurred after the paired N1 run stopped.

**MR3-N2.** The original delivery verifier failed. A provisional relay reply timed out in round 2. The authority received the update 4,172 ms after refusal and persisted its checkpoint at 6,937 ms. The committed client receipt and ten exact rounds support retrospective completion. Counting only prospectively unambiguous completions gives 5/8 N2 schedules. Both readings retain all eight.

**MR4-N2.** Three forwarded contributions succeeded. In round 10 three client views indicated node1 in term 1 and two indicated node5 in term 2. The newest view lacked three votes of agreement at the application layer. The application rejected all five direct arrivals before selection. Nine checkpoints remain genuine. Five contributions remain pending. The election timeout's cause is unresolved.

MR5-N1 committed zero rounds, so no reconstruction error can be assigned. MR7 stopped in both arms. MR8-N1 repeated five fits while retaining one logical effect per client. [All pairs](tables/02_forwarding.csv) · [Figure 2](figures/02_forwarding.svg)

### Delivery latency and traffic

Among the 16 recovered forwards, the median from first direct attempt to authority receipt was 2,093 ms [2,047–6,250]. From refusal to receipt it was 47 ms [16–4,172]. From refusal to checkpoint it was 2,765 ms [1,563–6,937]. These are conditional durations. MR7 has no successful delivery time. All 25 refusal observations across both arms are in [refusals.csv](data/refusals.csv).

| Group | Runs | Frames | Direct requests | Both relay legs | Receipt requests | Provisional replies | Durable replies | Total bytes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M · N1 | 8 | 634 | 167,710 | 0 | 31,620 | 14,104 | 25,085 | 238,519 |
| M · N2 | 8 | 1,470 | 339,335 | 31,296 | 77,420 | 31,160 | 61,415 | 540,626 |
| X · N2 | 28 | 2,822 | 698,101 | 18,582 | 148,676 | 59,368 | 117,813 | 1,042,540 |

A successful send includes four framing bytes. In M, each of 16 forwarded updates cost 2,511 bytes against 1,448 for the identical healthy direct contribution, a difference of 1,063 bytes each or 17,008 across those matches. The gross 302,107-byte difference also includes unequal completed work, stopped attempts and resubmission. C4 explains the one unmatched relay ingress in X. R and MR0 did not expose these frame measurements. Blanks represent missing or inapplicable values. The counters omit Raft, Flower control, transport headers and lower-layer retransmissions. [Traffic](tables/03_communication.csv) · [Figure 3](figures/03_communication.svg)

## 4. Extended boundaries

Each X row represents one five-round seed-42 configuration. All 28 are separately listed in [the control register](tables/05_extended_controls.csv). The original block stopped at D10. The subsequent 11 were D11, D12, C14, L1, C11, C12, L2, L3, CF3, CF5 and CF6.

### Process failure and durable progress

The observer identified ten targeted client, relay or ServerApp exits with code 86. The worker's terminal sequence, role-specific markers and process observations establish the boundary. C4 and C5 have a generic client role tag in the crash event. Relay ownership is established separately by relay ingress, matching boot identity and relay process exit. Each time below runs from observed exit to the first *new* checkpoint. C13 and C14 already held round 2. A same-tick C14 checkpoint is excluded by event order.

| Case | Boundary | New durable progress, s | Observed result |
|---|---|---:|---|
| C1 | Retained client update before send | 124.094 | Replay from retained update |
| C2 | Client after direct send | 125.391 | Replay without second effect |
| C4 / CF2 | Relay received, had yet to forward | — | Stopped at 1/5. Five pending, zero false receipts |
| C5 | Relay forwarded before reply | 3.593 | Validated at destination, 5/5 |
| C6 | Membership selected before staging | 69.047 | Resumed from checkpoint 1 |
| C7 | Membership staged | 79.266 | Original stage restored |
| C8 | Aggregate computed before authorization | 72.359 | Original stage restored |
| C13 | Client sent receipt request | 71.078 | Replacement reconciled the receipt |
| D8 | Client restart after direct send | 126.609 | Two arrivals, one membership |
| C14 / D7 | Round 2 durable before reconciliation | 71.453 | Restored round 2, rejected late replay, continued at 3 |

### Leadership and quorum

The seven controls below use the supervisor's observation of termination as time zero. The election interval ends at a recorded successor event. The checkpoint interval ends at persistence of the target round. Each election has at least three distinct voters. Stopped peer process records were linked to peer events by node identity and lifecycle. Launcher and worker PIDs are separate. Five leadership interventions yielded five distinct higher-term successor events. The two minority controls each stopped three peers.

| Case | Target | Intervention | Leaders | Election ms | Target checkpoint ms |
|---|---:|---|---|---:|---:|
| L1 | 2 | Before proposal | 1 → 4 | 93 | 172 |
| C11 | 2 | After append | 3 → 5 | 93 | 234 |
| C12 | 2 | After commitment | 3 → 4 | 172 | 31 |
| L2 | 2 | Quorum loss | 3 retained | — | 672 |
| L3 | 4 | Before proposal during repeated forwarding | 3 → 4 | 62 | 203 |
| CF3 | 2 | Forward followed by leader loss | 3 → 1 | 79 | 219 |
| CF6 | 4 | Repeated refusals and quorum loss | 3 retained | — | 687 |

The median observed exit-to-election interval was 93 ms across five different controlled interventions. C12's existing authorization permitted a checkpoint before the new election. Its 31 ms interval cannot measure successor recovery. L2 observed two acknowledgements at index 1 while the commit index remained 0. CF6 observed two at index 3 while commit remained 2. Each advanced with a restored majority. The evidence samples these transitions and does not establish an uninterrupted trace of every peer state. [Leadership](tables/04_leadership.csv) · [Figure 4](figures/04_leadership.svg)

### Duplicate and replay controls

| Cases | Verified stimulus | Observed effect |
|---|---|---|
| D1, D2, D3 | Direct first, relay first, overlapping requests | Two routes validated, one duplicate removed and five unique members in each target round |
| D4, D5, D6 | After selection, staging or checkpoint | Three closed-round refusals |
| D7 within C14 | Delayed duplicate after server recovery started | Separate rejection evidence within the same execution |
| D8 | Post-restart delivery | Two arrivals around client death, one application |
| D9 | Same identity, changed payload | Conflicting contribution refused |
| D10, D11, D12 | Previous round, different session, wrong base | Three context mismatches with zero new challenge receipts |

D3 sent requests within one recorded tick. The arrivals were 1,766 ms apart. This demonstrates overlap in flight. D10 replayed a 975-byte round-1 frame during round 2. Its prior base also differed. D11 and D12 isolate the other context checks. [Replay ledger](tables/06_replay.csv)

**D10 remains originally unverified.** The first verifier raised `ValueError: positions, stages, receipts` on six physical positions against five staged and five completed rounds. An independent wire check correlated the prior-round token and refusal. Separately, round 5 appears at zero-based index 4 in term 1 and index 5 in term 4 with identical content. The inherited entry has no separate proven term-1 majority before the change. The higher-term entry advanced the committed prefix. A single round-5 checkpoint and five receipts followed. The reassessment accepts the observed behavior. It retains the original rejection.

**C12 is a different case.** Formal round 2 appears at indices 1 and 2, terms 1 and 2, with identical membership, payload digests and base. Both majority records are available. Only one logical checkpoint exists. The earlier development verifier rejection and its amended review stay outside X.

### Combined failures

| Evidence link | Trials | Full | Rounds | Decisive observation |
|---|---:|---:|---:|---|
| CF1 via R/C3 | 5 | 5 | 25/25 | Forward plus client death and replay |
| CF2 via X/C4 | 1 | 0 | 1/5 | No surviving delivery route, safe halt |
| CF3 | 1 | 1 | 5/5 | Forward plus higher-term leader |
| CF4 via R/C9 | 5 | 5 | 25/25 | Authorization followed by ServerApp death |
| CF5 | 1 | 1 | 5/5 | Lost durable response, EOF, rejected duplicate and later reconciliation after 15.234 s |
| CF6 | 1 | 1 | 5/5 | Two refusals plus majority loss and restoration |

These are links into existing denominators. They add no reservations. [Combined controls](tables/07_combined.csv) · [Figure 5](figures/05_replay_combined.svg)

## 5. Integrity and decision

The independent pass checked SQLite integrity, completed journal order, stage equality, tensor shapes and finite values, five 90-sample payloads per completed round, contribution digests and identities, and authorization before persistence within the applying worker's ordered events. The mean uses each payload's sample count divided by 450. Every persisted base matched its predecessor. The reserialized checkpoint matched the completed digest and the last available SQLite payload byte for byte.

| Cohort | Rebuilt | Healthy control rounds | Other rounds compared | Maximum absolute parameter error | Duplicate / unauthorized durable effects observed |
|---|---:|---:|---:|---:|---:|
| R | 121 | 25 | 96 | 0 | 0 / 0 |
| M | 110 | 10 | 100 | 0 | 0 / 0 |
| X | 136 | 0 within X | 136 | 0 | 0 / 0 |

For X, the seed-42 N0 trajectory also matched the first five MR0-N0 checkpoints and the separately held development reference. All five final committed prefixes agreed within every execution. One zero-round case has no parameter comparison. Earlier model blobs were reconstructed using completed records, staged tensors and successor bases. Only the latest checkpoint payload per run was available for direct SQLite comparison.

All 1,660 adapter receipts matched independent client journals. The 49 pending records had no false committed receipt. Logical identity is scoped to a trial. Reusing an identity in a matched control does not imply duplicate execution. There were 369 physical manifest entries and 367 logical checkpoints. Both extra entries are explained above. These are inventory counts, not independent samples.

**Closure decision.** No material evidence discrepancy requires reopening an experiment. Preserve the negative outcomes and use the [claims and roadmap](FINAL_PUBLICATION_CLAIMS.md), [hypothesis decisions](FINAL_HYPOTHESIS_VERDICTS.md), [limitations](FINAL_LIMITATIONS.md) and [reproduction guide](FINAL_REPRODUCIBILITY.md) alongside [the 70 records](FINAL_RESULTS.csv).
