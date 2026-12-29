# Multi-round delivery matrix · seed 42

Source of truth for assignments is results/revision11/11_8b/protocol.json, schedules MR0–MR8. The original protocol specifies one secondary seed. The generated [17-slot plan](../results/revision11/11_8b/mr3a/matrix.json) binds parameters and expected progression before launch. These are **predictions for checking**, with no observations yet. Each row starts fresh with ten requested rounds. All use the common [protocol](REVISION_11_8B_MR_PROTOCOL.md).

| Slot | Refused direct connections by round | Relay | Expected durable progression | Expected interpretation |
|---|---|---|---|---|
| MR0-N0 | None | None | 0 → 10 | Native Flower reference |
| MR1-N1 | None | None | 0 → 10 | Healthy direct |
| MR1-N2 | None | Available | 0 → 10 | Healthy, no relay use |
| MR2-N1 | 3 node1 | None | 0 → 2 | Safe stop at 3 |
| MR2-N2 | 3 node1 | Available | 0 → 10 | Single rescue |
| MR3-N1 | 2,4,6,8 node1 | None | 0 → 1 | Safe stop at 2 |
| MR3-N2 | 2,4,6,8 node1 | Available | 0 → 10 | Four separated rescues |
| MR4-N1 | 3–5 node1 | None | 0 → 2 | Safe stop at 3 |
| MR4-N2 | 3–5 node1 | Available | 0 → 10 | Three consecutive rescues |
| MR5-N1 | 1 node1, 2 node2, 3 node3, 4 node4, 5 node5 | None | 0 → 0 | Safe stop at 1 |
| MR5-N2 | Same rotation, node i at round i for i = 1…5 | Available | 0 → 10 | Rotating rescues |
| MR6-N1 | 3 node1 and node2 | None | 0 → 2 | Safe stop at 3 with three eligible |
| MR6-N2 | 3 node1 and node2 | Available | 0 → 10 | Two distinct rescues |
| MR7-N1 | 3 node1 | None | 0 → 2 | Safe stop at 3 |
| MR7-N2 | 3 node1 | Unavailable | 0 → 2 | Direct and alternate refusal, safe stop |
| MR8-N1 | 3 node1 in first submission | None | 0 → 2 → 10 | Restore route and replay all five pending records |
| MR8-N2 | 3 node1 in first submission | Available | 0 → 10 | Forward once, no restart if complete |

Only MR8 permits another submission, never another trial. One direct attempt, at most one relay per fit. A controlled refusal is required for every reached blocked pair. Later scheduled events after a safe stop are unexposed. MR5-N1 has no numerical comparison beyond the initial base. Planned totals of ten completions and seven safe stops are neither measured rates nor permission to impute an outcome.

## Hypothesis and invariant crosswalk

See [original verdicts](REVISION_11_8B_FORMAL_HYPOTHESIS_VERDICTS.md) for the full statements. Each scenario below includes both arms except MR0. MR0 and MR1 are controls for all comparisons. No MR hypothesis has been adjudicated.

| Hypothesis | Earlier support | Evidence required here and residual gap |
|---|---|---|
| H36 repeated forwarding | Partial, same round in C3 | MR2–6,8 require verified N2 inclusion after refusal. MR3–5 test repeated rounds. Lost eligible delivery with working relay counts against feasibility. |
| H37 client restart | C3 supported within boundary | MR8 checks unchanged retained identity on replay. Changed identity fails. No new client crash injection. |
| H38 relay termination | Inconclusive | MR7 requires no advance with relay unavailable. Corrupt or substituted membership fails. Absence does not test mid-flight death in C4/C5. |
| H39 leadership change | Inconclusive | Every arm checks consistent committed entries. Contradictions fail. No targeted leadership change in MR. |
| H40 interrupted persistence | C9/C10 supported within boundaries | MR8 checks intact checkpoint on restart. Partial or contradictory state fails. No interruption inside a write. |
| H41 unique application | Partial | All arms check one application per logical identity. MR8 repeats delivery. A second application fails. No full delayed/conflict matrix. |
| H42 client outcomes | Partial | MR1–8 require committed receipts or retained pending state. False confirmation fails. Unknown versus rejected replies remain outside MR. |
| H43 model recovery | Supported for 75 recovery rounds | All completed prefixes must reconstruct exactly and agree with MR0. Any difference fails. No claim for uncompleted suffixes. |
| H44 combined safety | Partial | MR6 simultaneous refusals and MR7 path loss require safety even without progress. Unauthorized advance fails. CF process/quorum scenarios remain separate. |

All arms check I1 unique membership, I2 manifest-backed progress, I3 predecessor continuity, I4 unique checkpoint, I8 exact aggregation, I9 session/round/base binding and I10 unchanged consensus behavior within observed prefixes. MR1–8 additionally check I6 receipt correspondence. MR8 tests replay compatibility under I5 and retained identity relevant to I7, without injecting a stale packet after commitment or interrupting staged membership. MR7 and direct-only refusals stress I2–I4 with insufficient membership. A contradictory record stops the study. Missing evidence is inconclusive. No independent instantaneous quorum certificate, hostile participant test or proof over all schedules is implied.
