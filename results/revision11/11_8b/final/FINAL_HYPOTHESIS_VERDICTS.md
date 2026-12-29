# Revision 11.8B | Hypothesis and invariant decisions

**Eight hypotheses have support within the tested boundaries. H42 has partial support.** These are engineering evidence decisions derived from observed process and application events. They carry no population significance level. The letter before a case identifies the cohort in [FINAL_RESULTS.csv](FINAL_RESULTS.csv). R has five seeds, M and X use seed 42. A single controlled execution establishes an observed example.

| ID | Proposition | Decision | Evidence and boundary |
|---|---|---|---|
| H36 | Repeated forwarding can restore eligible contributions | Supported within observed schedules | M recovered 16/17 observed N2 refusals. MR3 delivered four, MR4 three, MR5 five. MR7 lost both routes. MR4 stopped later. |
| H37 | Restart can preserve the original client contribution | Supported at tested boundaries | R/C3 recovered 5/5 with replay. X/C1, C2 and D8 retained the update before or after sending. C13 reconciled on a new client boot. Runner action was available. |
| H38 | Relay failure preserves identity and authorization safety | Supported for two boundaries | X/C4 terminated after ingress, yielding 1/5 with no unauthorized progress. C5 terminated after forwarding and reached 5/5. One execution per boundary. |
| H39 | Leadership change preserves committed membership | Supported in the controlled cases | X/L1, C11, C12, L3 and CF3 each recorded a higher-term replacement and one valid logical chain. L2 and CF6 preserved the prefix through a minority interval. M/MR4 shows a liveness limit. |
| H40 | Interrupted server persistence avoids incompatible checkpoints | Supported at tested process boundaries | R/C9 and C10 recovered 5/5 each. X/C6–C8 and C14 extend the boundary. SQLite storage and staged payloads survived. Disk and host failure remain outside scope. |
| H41 | Replay has at most one logical effect | Supported for observed histories | X/D1–D12 include D7 within C14. M/MR8-N1 repeated five fits. C9 reverified an existing authorization. No duplicate durable effect was observed. |
| H42 | Clients can distinguish pending, unknown, rejected and committed outcomes | **Partially supported** | The R, M and X adapter claims matched 480/480, 500/500 and 680/680 committed identities. Each pending entry lacked a false committed receipt. C13 and CF5 demonstrate later reconciliation. A receiver rejection and a missing response do not establish separate terminal states in a client journal. |
| H43 | Recovered models equal the intended weighted aggregates | Supported on every available prefix | R, M and X matched 96, 100 and 136 reference comparisons respectively. All 367 completed checkpoints were reconstructed. MR5-N1 has no output model. |
| H44 | Combined faults preserve authorization and contribution integrity | Supported for the declared examples | CF1 reuses C3 and CF4 reuses C9. CF2 reuses C4, which halted. CF3, CF5 and CF6 each completed one run. This supports integrity even where progress stopped. |

## Invariants and disconfirming observations

| ID | Checked property | Observation | Residual uncertainty |
|---|---|---|---|
| I1 | At most one membership effect | One identity per applied client per logical round. No duplicate effect across 605 R, 550 M and 680 X memberships. | Retransmission, refitting and aggregate recomputation can occur. |
| I2 | Authorization precedes durable application | Every checkpoint has an earlier matching authorization in that applying worker's sequence and a corresponding final prefix entry. | Instantaneous per-voter state is only partially sampled. |
| I3 | Contiguous progression | Every completed chain starts at 1 and each base matches the predecessor. Incomplete runs stop on a prefix. | Progress under arbitrary delay is unproven. |
| I4 | No conflicting checkpoint | One journal row per completed round and compatible final SQLite bytes. D10 and C12 repeat physical entries without a conflicting logical command. | No power-loss testing. |
| I5 | Late input cannot rewrite prior state | D4–D7 and D10 preserved the accepted model after a recorded rejection. | Late arrivals outside the observed schedules remain untested. |
| I6 | Durable acknowledgement corresponds to application | Each adapter acknowledgement matched one applied identity, client, base, sample count and payload digest. | N0 has no equivalent receipt protocol. A provisional response is insufficient. |
| I7 | Staged membership survives restart | C7, C8 and the five C9 runs restored the staged membership against surviving storage. | Replicating a manifest alone cannot restore lost tensors. |
| I8 | Correct recovered model | Every comparable checkpoint and numerical array matched. | Only the latest SQLite model blob is retained per run. |
| I9 | Round, session and base isolation | D9 rejected a changed payload. D10–D12 rejected stale or incompatible context. | D10's old round also carries an old base. No single-field attribution for that case. |
| I10 | Consensus rules preserved | All final five-peer committed prefixes agreed within each execution. Recorded leadership tests show majority support and minority refusal. | Standard Raft was common to these runs. No proof over arbitrary histories or ML-induced timing changes follows. |

The strongest contrary observations concern **liveness**. Seed 43 did not finish a healthy N2 run. MR4-N2 failed to complete after three successful forwards. C4, MR7 and the direct-only stops show that maintaining integrity can leave training incomplete. These outcomes contradict any universal completion claim. A stronger H42 claim would require per-client, causally linked durable observations of all four states and their transitions. The current record remains closed without that claim.
