# 11.8B.3A.1 · MR3-N2 delivery investigation

## Decision

Retain the original failed verification. Accept ten completed rounds under a separately identified retrospective verifier amendment. Count one client provisional response timeout. No replacement trial. The client did not confirm timely relay success. Receiver inclusion and later durable acknowledgement are independently observed.

Session 1e926e7bfa5141f5b606eb9211081f8f, attempt 0652c9c7e3614a99aa8fcf6d26ed2d4f, MR3-656b3f309d, loopback-b5d9de33. The formal wrapper exited 1. The native launcher and sole submission (PID 52656) exited 0. Native progression 0 → 10. No failed logical training round. The first evidence mismatch was round 2, node1, scheduled direct refusal and one-hop forwarding, observed on that route.

- ID 26b1fc2edc6abca30c7cf90042a1287cc07ce613ac1498846c0530d0433983ab
- Token f73f5f90ce975ac460dc09e62548945371424f47803b264316505167926532e8
- Payload digest 4fd9ba63419cd06a452d1d01200ab91149962ac8c6d1000c42f48e6cb11ed2ff
- Base 2a516474b9363bfab632330906cf39334aaf6216bea016743e6a10b8c31686e9

## Original evidence contract

| Event | Expected | Observed |
|---|---:|---:|
| CLIENT_SUBMITTED | 1 | 1 |
| DIRECT_ATTEMPT | 1 | 1 |
| DIRECT_FAILURE | 1 | 1 |
| RELAY_ATTEMPT | 1 | 1 |
| RELAY_IN | 1 | 1 |
| RELAY_FAILURE | 0 | 1 |
| CONTRIBUTION_RECEIVED | 1 | 1 |
| CONTRIBUTION_VALIDATED | 1 | 1 |
| CONTRIBUTION_COLLECTED | 1 | 1 |
| FRAME_SENT (separate check, two request/reply pairs and receipt pair) | 6 | 6 |
| RECEIPT_RECONCILED (separate check) | 1 | 1 |

No missing or duplicated events. One unexpected TimeoutError. All 22 selected journal rows including fit and checkpoint context, process boots, UTC, monotonic timestamps, sequence numbers and frame hashes are preserved in results/revision11/11_8b/mr31/reassessment.json. Original 205-file snapshot SHA-256 30f14c2bf107e5f26aa34db4c45b23434b2581256e5278ad741c38282aebd634.

## Causal sequence

UTC on 2026-12-28. Client 25196 recorded refusal and relay attempt at 18:02:29.785 and 29.789, followed by successful send at 29.818. Relay worker 51988 recorded ingress at 29.931. Client sequence 8 timed out at 32.840. Relay forwarded at 33.949, authority 51972 received at 33.957, validated at 33.963 and sent pending at 33.967. The relay sent pending at 33.968. Sending does not prove client receipt. The authority collected at 36.443 and persisted at 36.724. Evaluation worker 51560 reconciled at 53.512. The 4,015 ms monotonic gap between ingress and onward send exceeded the client's response window. The split between synchronous journal persistence, scheduling, connection and send delays is unobserved. No causal attribution to disk or OS is justified.

The frozen contribution_transport.exchange sends then waits with a three-second frame deadline. native_delivery.deliver returns a missing-route control with the same token on response timeout. Collector.collect matches the control to the actual validated pending body by token and original client. Thus the late arrival preceded collection even though the client timed out. The provisional response is not the durable receipt. No restart, replay, token collision, wrong grouping, N1 substitution, missing flush or duplicate application was found. Ownership drained to zero. mr3a/transport.py:72 allowed no RELAY_FAILURE on a forwarded body. mr3a/verify.py also counted only unavailable relays. The original error reproduced against the sealed data.

## Independent checks and amendment

mr31/reconstruct.py reads immutable SQLite after confirming empty WAL. Both MR0-N0 and MR3-N2 have ten ordered manifests, five agreeing final prefixes, 50 unique identities, 90 examples per contribution, 450 per round. Recomputed payload fingerprints, weighted arrays, chained bases and ten serialized checkpoint hashes matched exactly. Latest checkpoint 0fe99aef5282c65e5ea510a0dbea8caf97792a108583f19c8f3be45cad28fbe3. All 50 client receipts matched, zero pending. No unauthorized advancement, duplicate logical application or numerical divergence detected. Final held-out accuracy 1.0 on 150 synthetic examples. The amended full verifier additionally checks staging, tensor equality, log positions, collection and frame multisets. It found 208 frames, 44,855 direct bytes, 3,912 in each relay direction, 13,078 reply bytes and 10,905 receipt request bytes, totaling 76,662 application bytes. Four forwarded memberships include one late response. No retransmission or wire-cost inference.

Separate mr31 verifier copies are compared to the frozen version in verifier.diff. The only new accepted path requires exactly one extra timeout on the original sender after a successful request and observed ingress, before onward send, with both complete exchanges, correct roles, identity, chronological evidence, matching console timeout, durable reconciliation and committed membership. Replay is ineligible for this exception. All original checks remain. Unclassified combinations halt. No change to the runtime, eligibility, aggregation, budgets or consensus. This is retrospective for slot seven and prospective for the remaining ten. Report the original failure and amended outcome together.

## Continuation

The first seven original terminal records remain in work/mr3/mr/formal (four original completions, two safe stops, one verification failure). The separate reviewed view has five completions and two safe stops. MR4–MR8 N1 and N2 are unstarted. Use run_mr31.ps1 verify in ordinary PowerShell, then execute only after successful full regression and preflight. The new formal31 ledger anchors its ten-slot suffix to the original terminal and revision digest. The original MR0 reference remains authoritative. The same batch launcher, job drain, reservation and seals apply. Combined summaries report completed training with a separate adjudication.json identifying the original failure and timeouts. Keep both ledgers. Use status and pause in another terminal. Use resume only after a clean between-slot pause. Use summary to regenerate outputs. Never repeat execute on a reserved suffix. No rerunning development. Stop on unexpected evidence.

Managed checks cover focused tests and matching standard/strict collection only. Both full 525-test executions, literal wc and environment preflight remain required in ordinary Windows PowerShell. Single host, trusted processes and surviving storage. One secondary seed does not establish general reliability or performance superiority.
