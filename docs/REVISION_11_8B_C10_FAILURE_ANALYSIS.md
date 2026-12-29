# C10 independent acceptance audit

**Pass for the seed-42 development case.** The [audit record](../results/revision11/11_8b/C10-f7b602d64e/independent_c10_audit.json) contains the five original identities, base and payload digests, transport fingerprints, client query timestamps, journal hashes, process evidence and trajectory comparisons. Run C10-f7b602d64e used work/loopback-fe876be4, N2 and standard Raft.

## Boundary and process ownership

All 13 recorded source and protocol hashes matched. Installed Flower Python modules matched checkout text. In server_app.py the strategy selects, deduplicates and stages members, then _complete_manifest reconstructs weighted FedAvg, awaits manifest authorization (line 160), calls checkpoint.save (163) and invokes C10 (165). In checkpoint.py the completed_round insertion and checkpoint replacement commit together at line 116. The C10 trigger precedes server receipt verification and evaluation. The transaction is local to SQLite. Raft authorization is separate.

The synced round-2 marker identifies PID 51720. Its frames stop after round-2 collection. The trigger calls os._exit(86). Flower recorded task 1139926551411261434 as failed for missing heartbeat. The runner measured two committed rounds before explicitly launching a second submission. PID 52796 served task 14299240449163721807, which completed. These observations establish replacement operationally. No independent OS exit status for PID 51720 was retained. The CLI PIDs were 28880 and 40792, both with exit 0.

## Client reconciliation

Five of five original round-2 fingerprints reconstructed from the client tensors, counts, context and voter metadata matched original client controls and server collection. All five had 82-byte provisional replies. Each client's remember path persists pending state before sending. The interrupted server never scheduled round-2 evaluation. Pending state at interruption follows from that ordering and the later reconciliation branch. No historical pending file snapshot survives the final atomic replacements.

The replacement loaded the saved model and scheduled three fits. Its first aggregate was logical round 3. During that round's evaluation, each client issued a receipt query followed by one RECONCILED event for its original round-2 identity. Client PIDs for nodes 1–5 were 40464, 17032, 52676, 23944 and 42572. All five files ended committed. In study mode client_app.py calls recovery_study.reconcile, which reads the local ID and digest, skips committed rows, compares the returned state, ID and digest, persists the transition, then logs success. The server-supplied receipt map is unused in that branch. Raw acknowledgement bodies were not logged. This establishes five client-side confirmations independently of final model equality.

## Multi-round comparison

|Case|Interruption|First submission|Resubmission|Matched healthy aggregates|Unique applied contributions|
|---|---|---|---|---|---|
|C3, 4329118b71|After relay receipt, before client control|0 → 1|1 → 5|5/5|25|
|C9, 71f4eeaa47|After authorization, before save|0 → 1|1 → 5|5/5|25|
|C10, f7b602d64e|After save, before reconciliation|0 → 2|2 → 5|5/5|25|

The healthy N0 reference c656037b and all three N2 runs used seeds 42. Every round matched on five identities, sample counts (90 each), payload hashes, base and reconstructed aggregate. All five C10 peer prefixes agreed on indices 0–4 in term 1. Round 2 occupied index 1 once. Staging, journal and authorized membership agreed. No original round-2 token appeared in replacement collection, and there was no round-2 replay. Recomputing the previous model during checkpoint verification does not advance training. Each journal archive hash matched, final weight and bias errors were zero and the recomputed checkpoint SHA-256 was 5d7f688034219a8f709f0febc634a5748c70ff5a3f18edd254c68fc31f339e5e.

## Scope and verdicts

H37 is supported by C3. H40 is supported across C9 and C10. H41 is supported for these observed histories. H43 is supported across all five rounds. H42 is supported for delayed committed confirmation. The complete four-state hypothesis remains inconclusive because the client treats unresolved and rejected replies as unconfirmed and these native trials do not exercise all transitions.

The relay log is empty and C10 exercised direct delivery. Exit 1 is consistent with runner cleanup. The pre-termination poll was not logged, so the exact cause is unknown. Resubmission required the runner, surviving host storage and trusted participants. A later evaluation was available. Final-round loss of reconciliation remains untested. The recovery submission's 68.563 seconds include three rounds.

The three scenarios are ready for matched repetitions with independent seeds. Count the original failed C3 and interrupted C9 separately. These are development observations without population-level reliability estimates.
