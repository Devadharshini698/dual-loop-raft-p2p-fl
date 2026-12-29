# Hypotheses and invariants after the multi-round audit

The original statements are retained in docs/REVISION_11_8B_FORMAL_HYPOTHESIS_VERDICTS.md. This assessment combines the earlier 25-slot five-round cohort with the new 17-slot ten-round cohort while keeping their designs separate. No development or prospective trial contributes evidence. Supported means observed under the tested conditions. No entry constitutes a proof.

| ID | Verdict | Basis and remaining discriminator |
|---|---|---|
| H36 · Repeated forwarding | Supported for observed deliveries | Sixteen authorized forwards after 17 exposed refusals. MR3 recovered four, MR4 three and MR5 five across rounds. MR4 still lost final training progress. MR7 had no alternate path. |
| H37 · Client restart | Supported for C3 | Five seeded C3 runs retained the original update. MR8-N1 shows replay on runner resubmission but does not isolate a client crash. C1, C2, D8 and C13 extend the boundary. |
| H38 · Relay termination | Inconclusive | MR7 establishes behavior with no listener. It cannot establish mid-flight process death. C4 and C5 remain essential. |
| H39 · Leadership change | Partially supported | MR4-N2 preserved nine checkpoints and refused an inconsistent view across an observed election. No controlled death or temporary loss of quorum was injected. C11, C12 and L1–L3 remain. |
| H40 · Interrupted persistence | Supported at tested boundaries | C9 and C10 each recovered in five seeded runs around checkpoint publication. C6–C8 and C14 remain different boundaries. No disk failure tested. |
| H41 · At-most-once effects after replay | Partially supported | C3/C9 repeated submissions and MR8-N1's five repeated fits retained unique effects. Independent post-commit, delayed and conflicting challenges remain. |
| H42 · Client receipt discrimination | Partially supported | 480/480 prior adapter acknowledgements and 500/500 MR acknowledgements agreed with committed identities. Four prior and 40 MR records remained pending. No complete client lifecycle distinguishing unknown from rejected has been established. C13 and CF5 alone cannot prove all states. |
| H43 · Reconstruction | Supported on all comparable prefixes | Previously 75 recovery rounds matched the same-seed control. All 110 MR journal rounds reconstructed exactly, including the 10 control rounds. The 100 non-control rounds matched their reference. |
| H44 · Combined failure integrity | Partially supported | C3 supplies the CF1 mechanism and C9 the CF4 mechanism without additional independent replications. MR7 observed joint unavailability and MR4 a spontaneous transition. Neither substitutes for controlled CF2/3/5/6. |

| Invariant | Assessment | Observation and scope |
|---|---|---|
| I1 · One logical application | Supported | 550 unique MR memberships within trial scope. MR8-N1 replayed five fits without a second logical effect. |
| I2 · Manifest before checkpoint | Supported | 110 positions matched 110 completed journals plus preceding confirmation events. No complete instantaneous per-voter trace in MR. |
| I3 · Contiguous progression | Supported | All predecessor bases and offsets matched. No skip after an incomplete required round. |
| I4 · No incompatible checkpoint | Supported | Distinct session-round journals, hashes, model arrays and matching latest payloads. Transient overwrites beyond the evidence are unobservable. |
| I5 · Stale input cannot mutate committed state | Inconclusive | The MR8 replay occurred before the relevant round committed. D6, D10 and C14/D7 remain. |
| I6 · Committed acknowledgement corresponds to durable receipt | Supported | 500/500 MR adapter claims verified independently. No such client protocol for the 50 N0 memberships. |
| I7 · Staged membership survives restart | Supported for C9 | The primary C9 evidence shows unchanged membership. MR8 restored an earlier checkpoint and had no completed stage for the refused round. C7 and D5 extend the test. |
| I8 · Correct recovered model | Supported | Exact array and checkpoint agreement for retained prefixes, including all ten MR8 rounds after recovery. |
| I9 · Session, round and base isolation | Partially supported | Valid bindings verified. D9–D12 still need controlled negative native arrivals. |
| I10 · No weakening of consensus | Partially supported | Standard Raft and consistent prefixes, including refusal during the MR4 split. Forced elections and loss/restoration of quorum still require observations. |

The unsuccessful healthy seed-43 N2 attempt remains in the original cohort. MR3-N2 remains a retrospective adjudication and MR4-N2 remains unsuccessful. A failure to finish a session is a liveness observation. Neither a stopped session nor a passing unit test by itself establishes safety.
