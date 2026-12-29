# Publication findings and remaining experimental scope

## Finding suitable for the manuscript

We studied application-aware contribution recovery in Raft-coordinated federated learning on a single Windows host. Five real UDP peers coordinated model manifests while Flower trained five synthetic non-IID clients. A bounded relay enabled 16 of 17 observed direct-path refusals to yield a committed contribution. Across eight matched ten-round schedules at seed 42, forwarding-capable runs reached 71 of 80 possible checkpoints and direct-only runs reached 29. The difference of 42 checkpoints is descriptive. One forwarding run completed on retrospective review despite a provisional timeout. Another recovered all three blocked transfers but halted one round short after the client views diverged during a leadership transition.

The protocol recorded no duplicate or unauthorized application in the 110 completed MR rounds, including ten healthy reference rounds. The two transport arms used 540,626 and 238,519 measured application bytes respectively. A forwarded membership required 1,063 additional framed bytes over a matched direct membership. Completing more rounds increased total communication. A transfer can be recovered without restoring end-to-end liveness.

## Claim boundaries

- The supported contribution is bounded recovery of actual application tensors with authorization, durable identity checks and an explicit failure boundary. Raft and Flower are prior technologies.
- The schedule uses a bound, non-listening loopback destination to cause a real refusal. MR7 leaves the relay absent. The study supplies no remote network, arbitrary packet-loss or relay-crash evidence.
- The arms use standard Raft. There is no intervention by the learned planner or sharing of failure-discriminator encoders. Results cannot establish an ML gain, calibrated crash discrimination or improved consensus safety.
- The results depend on trusted clients, shared storage, surviving coordinator data and runner-managed resubmission. There is no autonomous ServerApp migration or protection against host or disk loss.
- One seed, fixed ordering, unequal exposure after stopping, repeated samples, an easy synthetic workload and synchronous logging preclude strong comparative or scalability claims. The test split was exposed before a final checkpoint in nine attempts. Eight never finished and have no reportable final accuracy.
- The earlier cohort is separate. It includes a healthy N2 infrastructure timeout and 15 complete recovery runs under three selected crash boundaries. Do not pool the two cohorts as independent replications of the same treatments.
- Keep the MR3 verifier failure and reassessment, MR4 negative outcome, seven expected noncompletions and 40 pending client records with the results.

## Remaining native matrix

The original 11.8B sections on crashes, duplicates, leadership and combinations and the historical closure_v21c/remaining.csv inventory are the sources. The 17 MR slots are now consumed. C3, C9 and C10 have their original five seeded executions each. No additional repetition of those slots is required for this exploratory extension. The 11 crash, 3 leadership, 12 duplicate and 3 combined questions yield 29 labels. C14 and D7 share one prospective event sequence, leaving **28 unique formal launches**, each with N2, standard Raft, five rounds, five required clients and seed 42. If the two boundaries are not both observed, neither may be claimed from the shared trial. Never replace a failed attempt.

| Slot | Case | Required intervention and evidence |
|---:|---|---|
| 1 | C1 | Terminate node1 after training and local persistence, before transmission. Confirm retained replay. |
| 2 | C2 | Terminate node1 immediately after socket send. Distinguish sending from collection. |
| 3 | C4 | Refuse direct delivery, terminate the relay on ingress before forwarding. Require the r1 prefix and safe r2 halt. Also addresses CF2 if both events are verified. |
| 4 | C5 | Relay exits after forwarding before replying. Check authority membership and durable outcome independently. |
| 5 | C6 | ServerApp exits after membership selection before staging. Match both selections and one durable stage. |
| 6 | C7 | ServerApp exits after staging. Restore the original stage before aggregation. |
| 7 | C8 | ServerApp exits after computation before authorization. Check repeated computation and a single application. |
| 8 | C13 | Terminate client after receipt response before marking the journal. Observe independent reconciliation. |
| 9–11 | D1, D2, D3 | Direct first, relay first, then synchronized concurrent requests. Require actual ordering or overlap, two arrivals and one logical inclusion. |
| 12–14 | D4, D5, D6 | Send a duplicate after selection, staging or checkpoint respectively. Require receiver rejection and matching model. |
| 15 | D8 | Terminate client after provisional acceptance, then confirm physical retransmission after replacement. C2 is the control. |
| 16–19 | D9, D10, D11, D12 | Send a changed payload with the same identity, an actual older round, a foreign session or a wrong base. Require a correlated receiver rejection. |
| 20 | C14 and D7 | Terminate ServerApp after the second checkpoint, replay the original contribution to the replacement before new training and verify refusal. Controls D6 and historical C10. |
| 21 | L1 | Leader process exits before the proposal. Verify new leadership and convergence. |
| 22 | C11 | Exit after local append and persistence, before broadcast during authorization. |
| 23 | C12 | Exit after the leader's durable commit. Verify actual ordering against checkpoint publication. |
| 24 | L2 | Stop three follower processes, observe a two-voter proposal without commitment, restore and check convergence. |
| 25 | L3 | Forward in r2 and r4, then terminate before r4 proposal. Controls L1 and MR3-N2. |
| 26 | CF3 | Forward before the r2 leader dies during authorization. Controls C11 and MR2-N2. |
| 27 | CF5 | Withhold a durable receipt response, then send a duplicate. Require explicit loss, rejection and subsequent reconciliation. Controls D6 and isolated receipt loss. |
| 28 | CF6 | Repeat refusals in r2 and r4, then lose and restore quorum at r4. Controls L2 and MR3-N2. |

The default intervention round is 2. The repeated-forwarding cases intervene at 4. The original MR2/MR3 controls have ten-round schedules, so they demonstrate mechanism availability rather than perfectly matched five-round treatment effects. CF1 reuses C3 and CF4 reuses C9 only for the observed mechanism. They do not add independent trials. The direct-refusal and relay-termination sequence in C4 likewise contributes one observation. The original 29-slot proposal can instead remain 29 separate launches if separate C14 and D7 estimates are required. That is outside this consolidated plan.

Controlled deterministic checks cover trigger order, rejection, deduplication, bounds, ledger ordering, provenance and qualification. Existing socket development checks exercise D1–D4 and D9–D12. These supply protocol-level evidence only. All remaining formal questions still require native end-to-end observations, including the deterministic wrong-context inputs. The prospective implementation is a candidate until the application probes, restart ownership and verification pass qualification.

## Review requirements

The prospective source files are isolated under work/x33, prepared from the frozen MR archive. The 229-file runtime has eight modified files and two additional probes. There are no changes to src, the Raft voting and replication methods, the eligibility rule, checkpoint writer or contribution identity calculation. The experimental overlay records voter and majority events, introduces controlled process exits and sends deliberate test frames. Compare results only within these instrumentation assumptions. No timeouts were enlarged. The original 600/300-second submission limits, 3-second socket deadline, 120-second collector window and 25-second manifest deadline remain. D1–D3 and the negative deliveries are explicit experimental challenges. They do not introduce a production retry path.

Inspect the development report, proof of each event, process exits and sealed originals before formal review. A missing trigger, unverified commitment, missing acknowledgement, unresolved process, duplicate application, changed source or failed gate stops continuation. A predeclared C4 safe stop counts as an observed control, never a successful training run. A legitimate but unanticipated negative outcome remains reserved for analysis. A second committed Raft position, even an identical inherited command after leadership change, requires review under this conservative gate. It is not automatically a second application.

See REMAINING_RUNBOOK.md for commands, limits and regression status. No new native trials were reserved during preparation.
