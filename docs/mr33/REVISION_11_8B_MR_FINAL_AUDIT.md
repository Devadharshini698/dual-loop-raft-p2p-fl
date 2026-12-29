# Independent native multi-round audit

**Verdict — Accept the 17-attempt record for descriptive reporting.** Nine runs reached ten checkpoints, seven reached an expected stopping boundary, and one failed unexpectedly at nine checkpoints. These are distinct outcomes. All 17 retained prefixes passed the safety checks available in the evidence.

## Evidence and chain of custody

The Windows transcript overnight_20261229_005231.txt records 00:52:31 to 01:20:34 IST on 29 December 2026. This is the last eight configurations plus gates and reporting. The three ledgers span multiple sessions. The sum of measured launcher durations over all 17 was 3,428.221 seconds. It excludes offline verification and any time between sessions.

| Ledger under work/mr3/mr | Formal slots | Reservations | Last case | Closure |
|---|---|---:|---|---|
| formal | 1–7 | 7 | MR3-N2 | Original verification failure retained |
| formal31 | 8–9 | 2 | MR4-N2 | Original verification failure retained |
| formal32 | 10–17 | 8 | MR8-N2 | All eight suffix records sealed |

There are 17 distinct attempt IDs, raw directories and loopback directories. Each reservation matched its start and terminal record. The two continuation anchors link their own hash chains to the preceding terminals. Each ledger begins its internal previous field at the original freeze. All 2,905 sealed file entries were checked against the ZIP member hashes and accessible originals. Snapshot coverage excludes extracted Flower runtime directories and SQLite shared memory. No replacement or duplicate formal execution appears in these ledgers. The three qualification trials are excluded.

| Identity | SHA-256 |
|---|---|
| Original MR freeze | d1d85fd3ac24f7ad30b8efa1db065f9be123975b9d91fd62e8daf378d4f62a63 |
| MR31 reassessment | 2c929e9c40717219f81896532b770ddf72be248831250e3344859ba13c7de75f |
| MR32 amendment | 3cd4c7f0cfd1aef164a4d6f615a997f4ddb9c200098fbba5d9ee5cff870bff63 |
| MR8-N2 terminal | a0c0fb1eb7e57c1796de16a1d7e201b615845b4f165d6574b5d69b6959cfd00a |
| Historical summary trials.csv | f9075c4d59f58fd1f4f593487649c0c2e74acffe8fc230ed1c73032bcf4aebbd |

The historical summary directory is work/mr3/mr/formal32/summary-1798487434742840900. Its paired.csv contains only the header. The original file remains unchanged. The new pairs.json joins all eight pairs explicitly by their independently checked matrix order. The final historical trials.csv agreed on the 17 attempt identities, completed counts and application byte totals.

## Verification method

1. Recheck the frozen source archive, derived runtime, amendments, development gate, original failure records, terminal links and progress events. The earlier five-round cohort was checked separately through the pinned seven and 18-slot continuation. It remains 24 verified and one timeout at seed 43, with the three documented console tails retained.
2. Reuse the frozen journal parser, frame verifier and case-specific reassessments. Re-evaluate the other records against their original schedules. Check source hashes, UDP lab configuration, controller and submission exits, client/server identities, process observations, worker logs and final empty Windows Job lists. Polling cannot prove the complete lifetime of each short-lived subprocess. Relay teardown alone does not demonstrate injected relay death.
3. Independently open all 17 databases in immutable read-only mode after checking empty WAL files. Require SQLite integrity, all five equal final committed prefixes, ordered stages, one matching manifest and checkpoint per completed logical round, matching voter signatures, unique client IDs and content digests.
4. Start from zero arrays. Decode each original tensor, verify the count-bound payload digest and session/round/base/client identity, and recompute both FedAvg arrays in original client order. Compare arrays exactly to the corresponding MR0-N0 round, recompute each journal archive hash and check the final stored payload byte for byte. Historical array comparisons use reconstruction plus journal hashes. SQLite retains only the latest full checkpoint. MR5-N1 has no checkpoint and no numerical error observation.
5. Bind durable claims to independently retained client tensors and receipt events. Verify the declared routes by request token, receiver validation and collection, provisional response frames and committed membership. Count traffic only from evidence of completed frame sends. Recompute the final test accuracy from the seeded partitions and reconstructed model for complete runs only.
6. Check the two failure boundaries against their own raw events. Both original status values remain failed_verification. The secondary assessment column preserves their differing interpretations.

## Reconciliation

| Check | Independently observed result |
|---|---:|
| Process journal events | 8,139 |
| Attempted logical rounds, including one replayed round | 119 |
| Rejected round attempts | 9 |
| Committed rounds / budget | 110 / 170 |
| Authorized positions / completed journal rows | 110 / 110 |
| Fit events / trial-scoped unique contributions | 595 / 590 |
| Authorized contribution memberships | 550 |
| Native N0 memberships outside the receipt adapter | 50 |
| N1 and N2 committed acknowledgements / eligible | 500 / 500 |
| Pending N1 and N2 client journals | 40 |
| Replayed fits / added duplicate applications | 5 / 0 |
| Observed conflicting prefixes or unauthorized advances | 0 |
| Cross-round or reference divergence in completed prefixes | 0 |

Nine rejected attempts account for 45 uncommitted fit events. Five later entered the successful MR8-N1 replay. The remaining 40 records were pending, with no durable commitment claim. A rejected round is different from an explicit per-client rejection receipt. Matching identities can recur in separate trials of the same seed. Counts are scoped to each execution.

## Exceptions that change interpretation

**MR3-N2** — Attempt 0652c9c7e3614a99aa8fcf6d26ed2d4f. The round 2 client timed out awaiting a provisional relay response. The authority recorded receipt 4,172 ms after direct refusal and checkpoint persistence after 6,937 ms. The same update appears once in the authorized set with a durable client receipt. All ten rounds matched N0. Keep the failure and the retrospective completion together. There was no demonstrated timely provisional response.

**MR4-N2** — Attempt ed5f99bf0d40455896e6ba17ada2fb6e. Forwarding succeeded in rounds 3–5. During round 10, node5 recorded an election timeout at 18:43:16.127455 UTC and election at 18:43:16.199109 UTC on 28 December. Three fits reported term 1 / node1 and two term 2 / node5. The newest term lacked three distinct agreeing views. The application rejected the five direct arrivals with no_consensus. No selection, new stage, authorization or checkpoint followed. All five final attempts remained pending. The cause of the timeout is unestablished. This is an unsuccessful training outcome with a verified prefix. It supplies no controlled proof of leader replacement recovery.

**MR7** — Relay absence and actual connection refusal prevented completion on either arm. There was no mid-flight relay termination. **MR8-N1** — A second runner submission cleared the refusal after round 2. All five round 3 payloads were replayed and included once. This is runner-managed recovery on surviving storage.

**Evaluation exposure** — Nine runs emitted five test observations each outside a valid final checkpoint, including MR8-N1 before resubmission. The 45 observations are excluded from final accuracy. They remain in the evidence. In particular, MR8-N1 reused the test split and cannot be treated as an untouched, independent final test. No tuning was performed in this audit.

## Reproduction and preservation

From the publication checkout use the approved virtual environment. With the historical evidence tree available, run the following read-only check. The regenerated in-memory values should match audit.json, allowing for measurement fields already recorded by the launcher.

```powershell
& $py -B -c "from mr33.audit import compute,load,DEST; a,b,c,d=compute(); assert a==load(DEST/'audit.json')['trials']; print(len(a),len(b),len(c),len(d))"
```

Expected row counts are 17, 119, 595 and 119. The independent exports live in results/revision11/11_8b/mr33. The four reports are under docs/mr33 because mr3a.plan.tracking includes every top-level docs/REVISION_11_8B_MR_*.md in the immutable source identity. Adding a matching file there invalidates the original verification procedure. The publication archive supplies the four requested filenames directly under docs.

The audit covers native single-host Flower, local sockets, shared files and durable SQLite state. It does not verify independent-machine fault tolerance, lost storage, autonomous restart, adversarial senders, ML superiority or all possible Raft histories.
