# Hypotheses and invariants | Formal 11.8B.2C review

Definitions follow the original 11.8B request, sections 7 and 20. Verdicts concern the observed single-host schedules only. “Partially supported” identifies a tested subset under the requested audit scale. The full proposition remains unresolved in those cases. No controlled counterexample to a tested safety property was found. The timeout is a counterexample to universal completion.

Identifiers below expand across seeds 42, 43, 44, 45 and 46. C3 means each `{seed}-C3-N2`, likewise C9 and C10. Healthy arms mean `{seed}-smoke-N0` and `{seed}-smoke-N2`. “All 25” includes only the durable prefix for 43-smoke-N2. The per-trial audit JSON and recoveries.csv identify every injection.

## H36 · Partially supported

> Bounded alternate-peer forwarding can restore eligible contributions across repeated direct application-channel failures during multiple native training rounds.

**Required evidence** — Repeated direct failures with eligible forwarded membership across multiple rounds.

C3 replay forwarded twice for one logical round in each seed. Healthy N2 ran direct. No repeated cross-round intervention.

**Follow-up** — MR2–MR6 with N1 and N2.

## H37 · Supported

> A client restart after producing a contribution can preserve or safely reconcile the original logical contribution without unintended duplicate application.

**Required evidence** — Original identity, payload, absent initial control, independent death and one final membership.

C3 in all five seeds. The first response was absent. Replacement replayed the retained tensors and the same identity. This does not establish other client boundaries.

**Follow-up** — C1, C2 and C13 for scope extension.

## H38 · Inconclusive

> Relay termination does not introduce contribution corruption, identity substitution or unauthorized aggregation. Recovery availability may depend on whether a valid delivery route remains.

**Required evidence** — Confirmed relay death before and after forwarding and immutable membership.

No C4 or C5 formal trial. Routine teardown is not an injected relay failure.

**Follow-up** — C4, C5 and CF2.

## H39 · Inconclusive

> Leadership changes during contribution processing preserve authorized manifest membership and prevent contradictory committed model progression.

**Required evidence** — Leader replacement during authorization and after commitment, term and quorum traces.

All 25 slots checked final prefixes. No intentional leader transition was part of the formal matrix. ServerApp replacement is distinct.

**Follow-up** — C11, C12, pre-proposal loss and quorum cases.

## H40 · Supported

> A ServerApp crash at a tested persistence boundary does not produce a partially committed checkpoint or contradictory completed-round journal.

**Required evidence** — Crash either side of checkpoint publication and consistent SQLite, stage and Raft evidence.

C9 and C10 across all five seeds recovered from durable offsets 1 and 2 respectively. This covers process loss at two boundaries on surviving storage.

**Follow-up** — C6–C8 extend coverage. An interior SQLite write interruption is not established.

## H41 · Partially supported

> Repeated, delayed and replayed deliveries across process restart boundaries do not apply a single logical contribution more than once within its authorized round.

**Required evidence** — Replay and delayed arrivals with unique committed membership.

C3 and C9 across all seeds demonstrate repeated submissions. C10 confirms no second application. No full late-arrival or conflict matrix.

**Follow-up** — D1–D12 and C14.

## H42 · Partially supported

> A client can distinguish pending, unknown, rejected and committed contribution outcomes using independently retained submission identity and durable authoritative evidence.

**Required evidence** — Independent client evidence for each outcome and verified committed receipt.

C10 in all seeds verifies 25 round-two reconciliations after replacement. All N2 executions account for 480 committed acknowledgements and four pending records. recovery_study.reconcile rejects nonmatching replies without a demonstrated distinct unknown versus rejected lifecycle.

**Follow-up** — C13, CF5 and explicit pending, unknown and rejected response tests.

## H43 · Supported

> Recovered checkpoints match independently reconstructed weighted aggregates using the actual authorized contribution sets and corresponding base models.

**Required evidence** — Staged and authorized payloads, linked bases, per-round reconstruction and exact final arrays.

C3, C9 and C10 in all seeds. All 75 round aggregates match the same-seed N0 arrays. Historical checkpoint digests and the latest persisted tensors were checked. No host loss tested.

**Follow-up** — Extend to any new schedule.

## H44 · Partially supported

> Under the predeclared combined failure scenarios, the system preserves contribution integrity and authorization safety, including cases where successful completion is unavailable.

**Required evidence** — Combined injections with both progressing and unavailable outcomes.

C3 has the CF1 mechanism and C9 the CF4 boundary. No separate CF execution. The timeout is not a scheduled combination.

**Follow-up** — CF2, CF3, CF5, CF6 and review of CF1 and CF4 evidence reuse.

## I1 · Supported

> No logical contribution is applied more than once in an authorized round.

**Required evidence** — Unique authorized IDs, receipts and one checkpoint per round.

All 25 slots, including 375 recovery memberships. Duplicate submissions were allowed. No duplicate logical application observed.

**Follow-up** — D matrix stress.

## I2 · Supported

> No completed checkpoint is accepted without matching Raft authorization in manifest-enabled mode.

**Required evidence** — Term, index, manifest and matching persisted checkpoint.

All 121 completed rounds in all 25 slots. Five final prefixes agreed. No separate per-voter quorum trace at the checkpoint instant.

**Follow-up** — C11/C12 and quorum loss.

## I3 · Supported

> No completed logical round advances beyond a missing required predecessor.

**Required evidence** — Contiguous journal and base chain.

All 25 slots. The timeout stopped at one. No skip into round three.

**Follow-up** — MR7–MR8 and interrupted predecessor.

## I4 · Supported

> No two incompatible durable checkpoints represent the same session and logical round.

**Required evidence** — Unique journal rows, checkpoint events, linked hashes and final payload.

All 25 slots, especially C9/C10. No contradictory surviving representation. Final state alone cannot rule out every transient write.

**Follow-up** — C14 and delayed conflicts.

## I5 · Inconclusive

> No stale contribution changes an already committed model.

**Required evidence** — Explicit late arrival after commitment and unchanged checkpoint.

No scheduled stale intervention. Ordinary replays in C3 are compatible with the original round.

**Follow-up** — D6, D10 and C14.

## I6 · Supported

> A committed acknowledgement corresponds to an existing durable receipt with matching identity and digest.

**Required evidence** — Committed client identity, digest and original payload against completed receipts.

All N2 slots, 480 reconciliations. Four pending clients made no committed claim. N0 lacks this client protocol.

**Follow-up** — C13 and mismatched reply challenges.

## I7 · Supported

> A staged contribution cannot silently change membership after restart.

**Required evidence** — Before and after stage metadata, manifest and original membership.

All C9 runs matched selected, restored and committed sets. C3 was interrupted earlier, C10 later.

**Follow-up** — C7 and D5.

## I8 · Supported

> A recovered model matches the independently reconstructed weighted aggregate.

**Required evidence** — Recompute FedAvg and compare stored evidence and N0.

All 15 recovery slots and 75 rounds. Zero final maximum absolute and L2 errors. Earlier rounds have digest evidence and reconstructed arrays.

**Follow-up** — Repeat on new cases.

## I9 · Partially supported

> A contribution cannot migrate across incompatible sessions, rounds or base-model identities.

**Required evidence** — Bindings to experiment, logical round and base, with incompatible negative controls.

All 121 completed rounds passed binding checks. No targeted cross-session or incompatible-base native execution in the cohort.

**Follow-up** — D9–D12.

## I10 · Partially supported

> No consensus safety rule is weakened by application recovery logic.

**Required evidence** — Unchanged voting and commit logic with runtime voter and quorum checks.

All 25 slots use standard policy. Frozen source verified and final prefixes agree. ManifestCommit.committed reads matching committed state, not an independent voter certificate. No forced election or quorum loss.

**Follow-up** — C11, C12 and transition matrix including term, vote and quorum traces.


