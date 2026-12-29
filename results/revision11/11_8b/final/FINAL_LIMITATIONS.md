# Limits of the native evidence

**No material blocker remains for reporting the observed 11.8B case studies.** Several stronger claims remain unsupported. A successful closure audit establishes the accounting and integrity of the reported histories. It cannot demonstrate that every future run will finish.

## Boundaries that must accompany the results

1. **One host.** The participants used distinct processes with real local sockets, five UDP Raft peers and five Flower clients. Faults include targeted application-channel refusals, controlled process termination, delayed or duplicate messages and temporary majority loss. Host resources, local timebase and storage were shared. Campus networks, WAN links, independent power and host failures were outside the design.
2. **Storage and ownership.** The Raft log authorizes manifest membership. The coordinator's surviving SQLite journal, staged tensors and model bytes enable reconstruction. Client journals retain submission details. Electing a Raft leader does not transfer a running Flower ServerApp. Where a new submission was required, the runner issued it. Failure of the only storage device could make a committed payload unavailable.
3. **Participation.** The application required five contributions of 90 samples each. A Raft majority can authorize a valid set without ensuring five eligible client returns. MR4-N2 illustrates a consistency check rejecting a mixed view. C4 illustrates an absent payload. Neither justifies reducing the membership requirement.
4. **Experimental independence.** R uses five seeds across five conditions on the same host and crosses a tooling amendment. M and X each use one seed and fixed execution order. Per-round observations share model history. The descriptive intervals for R do not account for correlated conditions. No significance claim is supported for the eight M pairs or individual X boundaries.
5. **Cost attribution.** The observed sent bytes include the application frame length and replies, including sends in incomplete rounds. The counter excludes protocol traffic below the socket, Raft traffic and Flower orchestration. Missing counters for R and MR0 are unknown. The matched relay overhead is conditional on a delivered update. Gross totals depend on achieved training progress.
6. **Timing and failure classification.** Clock readings use host-local event markers. Timestamp ties require sequence numbers and logical order. Supervisor observation may lag physical termination. Launcher lifetimes differ from client and server worker lifetimes. Shutdown statuses alone cannot establish an injected death. The first seven R records lack the later empty-job evidence. Polls cannot prove absence of every transient process.
7. **Model and validation data.** The workload is synthetic and small. The earlier M report recorded 150/150 correct predictions for each of nine finished models at seed 42. Their identical parameters explain the repeated result. M retained 45 nonfinal test callbacks across nine runs, including MR8-N1 before resubmission. X retained 20 across C1, C2, C4 and D8. The audit makes no untouched-test or generalization claim. Model equivalence is the endpoint. Unfinished runs receive no imputed final accuracy. These cohorts do not assess the failure-discrimination classifier.
8. **Durable effects.** A contribution can be sent several times. Re-execution may recompute a model. The observable claim is one authorized durable effect per identity and round. Checkpoint rows plus final payloads and client journals cannot rule out every transient error between samples, collusion or deliberate corruption. A hash establishes content consistency against the recorded digest. It does not establish authorship or independent custody.
9. **Reassessment.** M/MR3-N2 and X/D10 use retained evidence to answer narrower questions than the original verifier accepted. The original statuses remain present. Without retrospective credit, M/N2 has five clear completions out of eight. In X the original-state ledger contains 26 completed, one expected stop and one unverified. The separate D10 review establishes a 27th full training outcome. Physical history and logical application must remain distinct.

## Unresolved observations

| Issue | Classification for this paper | Implication |
|---|---|---|
| Healthy N2 at seed 43 timed out | Non-blocking negative finding | No replacement result. The socket invalidation mechanism remains unresolved. |
| MR3-N2 provisional response timeout | Non-blocking evidence qualification | Durable completion is supported. Timely provisional delivery remains unverified. |
| MR4-N2 stopped at nine rounds | Non-blocking liveness failure | The exact cause of the election timeout remains unknown. No round 10 or trial-wide success claim. |
| C4 safe noncompletion | Required negative control | It passed its safety condition while failing to complete training. |
| H42 missing four-way durable client-state evidence | Blocker only for the stronger H42 claim | Receiver rejection, timeout and client-persisted state are distinct. Limit the conclusion to demonstrated pending and committed outcomes. |
| Host-loss durability, autonomous recovery and general performance superiority | Outside the tested scope | Omit these claims. A separate validation program would be needed if they become research goals. |

The two historical verifier failures, timeout and incomplete schedules remain in [the per-trial records](FINAL_RESULTS.json). The export also preserves the recorded failure reasons and links to the original source hashes.
