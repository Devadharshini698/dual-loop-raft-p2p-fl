# MR4-N2 · unexpected safe noncompletion and MR5–8 continuation

## Classification B

Keep this trial in the denominator as an unsuccessful ten-round run. The saved failed verification is correct. Session 9b9635e2eb7345778a1eccdd8456dd1d, attempt ed5f99bf0d40455896e6ba17ada2fb6e, MR4-bcd061e1b6, loopback-ec23b1af. Original terminal SHA-256 313025babf995bbf5dd27a5fc4c90f4e33b490dd33eb4504d94440174cd96cff. Original snapshot 5b4c414a7a372ef2d2b7515e66a517e3172e81dda3baa76630f4c2e6bef60703.

The frozen plan requires [(0,10)]. The only observed submission was [(0,9)] in 256.031 s, PID 31412, exit 0. The controller, native launcher and batch exited 1. study118b.py:40 raised incomplete durable trajectory. mr31/verify.py:29 stopped on progression mismatch before evaluating the remaining checks. No restart is authorized for MR4. The separate forensic audit reproduced the rejection first and then checked the observed prefix using the incomplete controller contract. The registered liveness target remains ten.

## Evidence

Node1 received connection refusals on the direct channel in rounds 3, 4 and 5. Three distinct contributions went through relay worker 37852 and were selected, authorized, applied and reconciled. Zero provisional timeouts or replayed fits. Across all rounds there were 50 validated and collected contributions and 196 application frames totaling 73,639 bytes. No missing Flower control, status read error, observed worker exception or evidence writer failure explains the stop. Runtime and relay exit codes of 1 are consistent with forced service teardown in the launcher. The final ownership observation records no children. The exact reason for the spontaneous election timeout is unresolved.

Round 10 on December 28 UTC spanned an election. The recorded client observations were:

| Time | Voter | Term | Leader |
|---|---|---:|---|
| 18:43:15.600 | node3 | 1 | node1 |
| 18:43:15.737 | node1 | 1 | node1 |
| 18:43:16.197 | node4 | 1 | node1 |
| 18:43:19.799 | node5 | 2 | node5 |
| 18:43:22.572 | node2 | 2 | node5 |

In work/mr3/work/loopback-ec23b1af/runs/demo/node5.jsonl, sequences 471 and 472 record timeout at 18:43:16.127455 and election at 18:43:16.199109. The ServerApp collected all five direct submissions by 18:43:25.942 and recorded no_consensus at 18:43:25.948328, selected 0, failures 0. ServerApp distinct_voter_signature compares distinct voters at the newest observed term only. Two reports at term 2 fall below three. Three older reports cannot override them. Even a valid signature requires five matching eligible updates for this experiment. This is an application eligibility failure, not proof the Raft cluster lacked a voting quorum. Later elections occurred after rejection. No evidence establishes that earlier forwarding caused these elections.

## Independent audit

mr32/audit.py reads the sealed output and immutable healthy.db after checking the WAL is empty. The offline tensor verifier reconstructs chronological FedAvg and checkpoint hashes without the training aggregator. The audit uses the formal MR0 reference, all five persisted Raft prefixes, original client payloads, fit observations, control messages and independent receipts. See results/revision11/11_8b/mr32/negative.json. Nine authorized manifests, 45 distinct applied memberships of 90 examples each, 45 matching reconciliations, five pending and zero missing round-ten submissions. The five final committed prefixes agree through index 8. All nine serialized checkpoint hashes and model digests matched MR0. Final absolute errors were zero. Last checkpoint SHA-256 e2b046cb0ac14cd9442ea0f2fcb878ce37b3fc1dda98a453a6825a5a9e8bd316. No extra staging, authorization, checkpoint, duplicate application, future fit or false durable acknowledgement was found. Round 10 was attempted, never completed. Its evaluation cannot be reported as ten-round held-out accuracy.

## Prospective amendment

Only this sealed attempt is admitted as an unexpected negative to enable the suffix. There is no new generic safe-stop exception. The old snapshots, checksums and ledgers remain authoritative. No changes to mr3a, mr31, runtime, thresholds, deadlines, routing, replay or resubmission. mr32/outputs.py preserves original_state alongside the adjudicated state, reports partial metrics, and excludes unexpected stops from completions. Compare MR4 arms only on common exposure. N1 reached the first refusal only. Do not infer a general performance advantage.

The combined record across formal and formal31 contains nine attempts, 64 durable rounds, 320 memberships, five complete trajectories including the disclosed MR3-N2 reassessment, three expected safe stops and this one unexpected negative. Keep all 17 slots in the planned denominator.

| Remaining pair | Frozen checks retained |
|---|---|
| MR5 | Rotate node i at round i for 1–5. N1 can stop at zero with no checkpoint. Do not charge unexposed faults. N2 must preserve all five original identities across separate rounds. |
| MR6 | Refuse two distinct clients in round 3. N1 has three updates, insufficient for five. N2 requires two independently correlated relay deliveries. No reliance on cross-client arrival order. |
| MR7 | No relay service. N2 must actually observe alternate refusal, N1 makes no alternate attempt. Both require four eligible clients and no advance after round 2. |
| MR8 | Refuse node1 in round 3 only on first submission. N1 requires 0 → 2 → 10, restored offset and five matching retained payloads. N2 expects 0 → 10 via forwarding. An unexpected second submission or other progression stops for review. |

The previous narrow late-response rule applies only with full ordered evidence and durable inclusion. Missing frames, unknown timeout sequences or split views cannot be converted to success. Future unexpected outcomes still halt. No remaining formal configuration was used as development data.

From the publication checkout in ordinary Windows PowerShell run .\run_mr32.ps1 verify. Require exit 0, 68 focused, both complete 538-test suites clean, wc and preflight. Then .\run_mr32.ps1 execute starts the fresh formal32 suffix only. The first action creates an exclusive anchor to the prior terminal, amendment hash, original development review and ordered suffix. The per-slot chain uses the original freeze. Use status and pause in another terminal. Use resume only after a completed between-trial pause. Use summary to regenerate combined results under work/mr3/mr/formal32. Do not remove reservations or repeat execute after starting. Preserve all three ledgers and the two separate adjudication records.

Managed regression results were 68 focused, 119 related and identical 538-test standard and strict collections. Full execution and wc are pending in ordinary PowerShell. No new native experiment was launched. Estimated 30–50 minutes for eight slots based on observed durations, plus checks. Single host and seed, trusted processes and surviving disk only.
