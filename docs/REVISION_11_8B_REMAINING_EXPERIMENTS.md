# Remaining 11.8B experiments

Close the 25-slot cohort. No replacement of 43-smoke-N2, additional diagnostic, or repeat of C3, C9 or C10 is needed for the three decisive boundaries. A broad 11.8B claim remains premature.

## Proposed sequence for separate approval

1. Freeze a new secondary protocol before launching anything. Use seed 42, five clients and voters, all five required, standard policy, 90 examples per client, one bounded alternate path, and the original submission limits. Run an isolated development qualification first for each new mechanism. Do not use the current five-round batch verifier for ten-round or negative controls.
2. Run MR0 once, then MR1 through MR8 in order, N1 then N2 per schedule, 17 exploratory slots. Compare against the ten-round N0 at every completed prefix. N1 lacks a relay. Check that MR7 actually disables forwarding at the relay process and that MR8 clears refusal on the second submission. Predeclare the difference between an expected safe refusal and an infrastructure timeout.
3. In a new ledger test C1, C2, C4–C8, C11–C14 once each. Validate C4 and C5 relay records in the controller directory. Add the missing leader and duplicate triggers only under later authorization. C11 and C12 cover during and after commitment, not pre-proposal loss. Complete the three additional leadership schedules below. For loss of quorum, prove no minority advancement and show the post-restoration outcome separately.
4. Test D1–D12 once each. Count physical attempts, received frames, unique acceptances, duplicates, conflicts, stale rejections, membership, receipts and journal rows. Reject stale or incompatible data. No synthetic control success. Compare graceful shutdown separately if a shutdown claim is desired.
5. Last, map CF1 and CF4 to C3 and C9, and preregister CF2 as the same future C4 execution only if its exact event ordering qualifies. Never double-count reused observations. CF3, CF5 and CF6 need additional runs. A distinct injection or broader claim requires a separate declaration.

Every nonzero arm below means one exploratory execution per listed configuration at seed 42. Estimates are minutes per row based on the observed five-round range and rough scaling, not predictions of completion. The base proposal is 46 new exploratory launches (17 + 11 + 3 + 12 + 3) assuming all three overlaps are accepted. The star denotes a conditional reuse with zero incremental launch cost. Development gates, failed attempts and extra controls for newly changed implementations cost additional time. Ten-round controls must be refreshed if application changes affect comparability. Do not combine this budget with the earlier formal five-seed estimates.

## Scenario matrix

| ID | Purpose | Existing | Missing | Arms | Min estimate | Dependency | Acceptance |
|---|---|---|---|---|---|---|---|
| MR0 | Healthy ten-round reference | Five-round controls only | 10-round native results | N0 | 3–6 | Ten-round verifier | Ten exact checkpoints |
| MR1 | Adapter enabled, no fault | Five-round controls only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier | Ten exact checkpoints |
| MR2 | Refuse node1 at r3 | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier | Verify route, inclusion or safe halt |
| MR3 | Refuse node1 at r2,4,6,8 | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier | Verify route, inclusion or safe halt |
| MR4 | Refuse node1 at r3–5 | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier | Verify route, inclusion or safe halt |
| MR5 | Refuse node i at ri for i=1–5 | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier | Verify route, inclusion or safe halt |
| MR6 | Refuse nodes 1 and 2 at r3 | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier | Verify route, inclusion or safe halt |
| MR7 | Refuse node1 at r3 with relay absent | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier, relay off | No false progress without route |
| MR8 | Refuse node1 at r3, restore on resubmission | Schedule only | 10-round native results | N1 + N2 | 6–12 | Ten-round verifier, restore hook | Restore contiguous chain or explain refusal |
| C1 | Client after training | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | Retain original tensor |
| C2 | Client after socket send | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | Resolve uncertain send once |
| C3 | Client before control after relay acceptance | 5/5 formal | None for tested boundary | 0 | 0 | Retain | Replay once |
| C4 | Relay ingress before forward | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | No invented delivery |
| C5 | Relay egress before reply | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | Check arrival despite lost reply |
| C6 | Server before staging | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | Rebuild or refuse safely |
| C7 | Server after staging | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | Restore stage unchanged |
| C8 | Server after aggregate | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | No precommit checkpoint |
| C9 | Server after Raft authorization | 5/5 formal | None for tested boundary | 0 | 0 | Retain | One journal advance |
| C10 | Server after checkpoint | 5/5 formal | None for tested boundary | 0 | 0 | Retain | Original receipt after resume |
| C11 | Leader during authorization | No study arm | Native trigger and independent exit | N2 | 2–5 | Voter and leader trace | Unique votes and matching commit |
| C12 | Leader after commitment | No study arm | Native trigger and independent exit | N2 | 2–5 | Voter and leader trace | Preserve original manifest |
| C13 | Client during reconciliation | Hook only | Native trigger and independent exit | N2 | 2–5 | Case-specific verifier | No false confirmation |
| C14 | Coordinator restart and delayed duplicates | No study arm | Native trigger and independent exit | N2 | 2–5 | Delayed injector | No second application |
| D1 | Direct first | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | One logical effect maximum |
| D2 | Relay first | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | One logical effect maximum |
| D3 | Concurrent paths | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | One logical effect maximum |
| D4 | After selection | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | One logical effect maximum |
| D5 | After staging | No formal arm | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | One logical effect maximum |
| D6 | After checkpoint | No formal arm | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | One logical effect maximum |
| D7 | After ServerApp restart | No formal arm | Native frame + ledger correlation | N2 | 2–5 | Controlled second frame | One logical effect maximum |
| D8 | After client restart | C3 related replay | Native frame + ledger correlation | N2 | 2–5 | Controlled second frame | One logical effect maximum |
| D9 | Same identity, changed digest | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | Reject without mutation |
| D10 | Previous round | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | Reject without mutation |
| D11 | Previous session | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | Reject without mutation |
| D12 | Wrong base | Socket development only | Native frame + ledger correlation | N2 | 2–4 | Controlled second frame | Reject without mutation |
| CF1 | Direct unavailable + client restart | C3 overlap | Reuse only if identical | 0* | 0* | C3 | Both events proved, safe prefix, separate liveness |
| CF2 | Direct unavailable + relay death | Planned C4 overlap | Reuse only if identical | 0* | 0* | C4 | Both events proved, safe prefix, separate liveness |
| CF3 | Forward then leader death | None | Combined trigger proof | N2 | 2–5 | C11 + forwarding | Both events proved, safe prefix, separate liveness |
| CF4 | Authorization then server death | C9 overlap | Reuse only if identical | 0* | 0* | C9 | Both events proved, safe prefix, separate liveness |
| CF5 | Lost durable reply + duplicate | C10 partial | Combined trigger proof | N2 | 2–5 | D6 + receipt loss | Both events proved, safe prefix, separate liveness |
| CF6 | Repeated refusal + quorum loss and restore | None | Combined trigger proof | N2 | 4–8 | MR3 + quorum | Both events proved, safe prefix, separate liveness |
| Leadership 1 | Leader before proposal | No matched formal run | Epoch and vote trace | N2 | 2–5 | Topology and event synchronizer | No minority commit, verify convergence |
| Leadership 2 | Quorum loss and restoration | No matched formal run | Epoch and vote trace | N2 | 2–5 | Topology and event synchronizer | No minority commit, verify convergence |
| Leadership 3 | Re-election during repeated forwarding | No matched formal run | Epoch and vote trace | N2 | 4–8 | Topology and event synchronizer | No minority commit, verify convergence |

Apply I1–I10 and all applicable original checks to every slot. Stop on unproved injection, unexplained drift, divergence, receipt conflict or other unexpected result. Retain all attempts. C3, C9 and C10 already have five seeds each. One exploratory run cannot support a general reliability claim. No separate CF evidence is claimed here.
