# MR33-F2 • D10 investigation and final 11-slot handoff

**Decision on 29 December 2026 — A. A valid native execution was rejected by the verifier.** The original F1 terminal remains `unverified`. A separate retrospective assessment accepts the D10 previous-round replay control. The 11 unstarted cases can proceed through MR33-F2 only after its ordinary PowerShell preflight passes. This review launched no experiments.

## 1. Original record and exact failure

The frozen [matrix](../../results/revision11/11_8b/mr33/remaining.json) and [inventory](../../results/revision11/11_8b/closure_v21c/remaining.csv) require previous-round replay over a native frame, rejection without mutation, and ledger correlation. The run used seed 42, standard Raft, N2, five clients and five scheduled rounds. The challenge targeted node1 in Round 2.

| Evidence | Location or identity |
|---|---|
| Formal session | `52a06a1e3f8d4d49adcbb43aecb545b1` |
| Attempt | `4e9e58b477504e7cb09f04115be556d0` |
| Original | [Sealed result](../../work/x33/batch/formal/D10/result.json) and [terminal](../../work/x33/batch/formal/D10/terminal.json) |
| Source record | [Controller record](../../work/x33/results/revision11/11_8b/D10-c71effc3d8/record.json) |
| Native directory | [loopback-1888ec5b](../../work/x33/work/loopback-1888ec5b) |
| Archive | 126 files in [snapshot.zip](../../work/x33/batch/formal/D10/snapshot.zip), SHA-256 `797564be68aa53950dbbdd857ca0c660c8cd8b74de9f82a845f319196c005200` |
| Independent decision | [F2 reassessment](../../results/revision11/11_8b/mr33_f2/reassessment.json) |

The command in the original launcher was `run_revision11_8b.py D10 N2 42` under the frozen Python environment. Its launcher log identifies the raw directory and the controller log identifies the native root and initial leader. The wrapper recorded an exception from `mr33_formal/batch.py:94` through `mr33_formal/proof.py:151` and `mr33/assess.py:105` to [mr33/models.py:61](../../mr33/models.py#L61). The check `len(entries)==len(rows)==len(stages)` evaluated as `6 == 5 == 5` and raised `ValueError: positions, stages, receipts`. The first discrepancy was the extra physical log position at zero-based index 5. The failure occurred after the native job closed.

| Measure | Expected under the protocol or gate | Observed |
|---|---|---|
| Physical Raft positions | F1 assumed 5 for D10. The protocol requires matching authorization of all 5 rounds. | 6 on all 5 peers, 5 distinct manifest contents |
| SQLite staged records | 5 | 5 |
| Completed-round entries | 5 | 5 |
| Stored current checkpoint | One latest payload at Round 5 | One at Round 5, matched byte for byte |
| Contributions and durable receipts | 5 per completed round | 25 accepted, 25 reconciled, 0 pending |
| Last logical commit | 5 | 5 |
| Native controller and Flower submission | Exit 0 each | Both 0, one submission from 0 to 5 |
| Formal verification | Acceptance after validating the evidence | Exit 1 under F1, retained |
| Empty process job | No owned worker after closure | Empty with exit 0 |

The frozen controller recorded 150.328 s for the native job, 129.391 s for the submission and 112.68 s inside Flower. The latter is the five-round training duration. The ServerApp worker was PID 47804, the study launcher PID 16348. The Flower database and WAL were copied, checked against their original hashes and opened read-only together outside the trial directory. SQLite integrity returned ok. The Flower run ID was 6494101292486701053, with five registered nodes and server task status completed. The application database used immutable read-only access with an empty WAL and passed integrity checks. Only the disposable database copies were removed.

The controller, relay, study, five peer, five SuperNode and SuperLink logs contained no Python tracebacks. The processes file has a null controller error. Peer and service launchers and the relay returned 1, consistent with managed shutdown in the frozen launcher. The relay had no forwarded traffic. Empty final ownership is independently recorded. This does not establish graceful exit for every service.

## 2. Why the C12 amendment did not resolve D10

The F1 dispatch condition at [proof.py](../../mr33_formal/proof.py#L148) selects the physical copy verifier only for C12 with six positions. The deployed release matched its recorded hash. D10 took the normal F1 route by design. The original count assertion, the logical count versus `authorized_positions` comparison and F1's physical count check share the same mistaken one-to-one assumption. The leadership probe path also expects one observed commit per logical round except for its separately qualified C12 path.

There is a second independent defect. [proof.py](../../mr33_formal/proof.py#L46) searches only Round 2 frame records. The wire logger in [contribution_transport.py](../../work/x33/flowerapp/dual_loop_flower/contribution_transport.py#L50) uses the payload's receipt round. A genuine replay of Round 1 therefore logs a Round 1 frame between two Round 2 challenge markers. The old challenge function raised `ValueError: challenge frame` when tested independently on these bytes. Both original failures are reproducible offline.

## 3. Replay and eligibility

| Field | Historical Round 1 | Eligible Round 2 |
|---|---|---|
| Client | node1 | node1 |
| Samples | 90 | 90 |
| Contribution | `fc0778e681f1272eb81d25e6ac79eebc2ca7a4a1ec370bde6735ba7ed63adcde` | `26b1fc2edc6abca30c7cf90042a1287cc07ce613ac1498846c0530d0433983ab` |
| Training base | `e680666cbd349a3a96aab426874adaa945dbe031a8ff799696d689193e827be4` | `2a516474b9363bfab632330906cf39334aaf6216bea016743e6a10b8c31686e9` |
| Payload digest | `92da8f40cf1fed503911d8fe975e2cd0bc866e9fab9fcaf1aab35c298b168acb` | `4fd9ba63419cd06a452d1d01200ab91149962ac8c6d1000c42f48e6cb11ed2ff` |
| Transport token | `5f19619f9740d45d206c768a3d73be884a12f6be4172763ac6c9d10af8b47f50` | `f73f5f90ce975ac460dc09e62548945371424f47803b264316505167926532e8` |

Times below are UTC on 29 December. PID 33124 sent the original at 03:18:07.334861. Round 1 persisted at 03:18:09.931620 and its client receipt reconciled at 03:18:16.216788. ServerApp 47804 dispatched Round 2 at 03:18:20.851034. It validated the eligible node1 update at 03:18:29.847555. Client PID 12572 opened the challenge, sent the historical frame and observed closure at its local journal sequence numbers 5, 6 and 7.

The original and replayed direct requests were identical 975-byte frames with SHA-256 `5858164478d4a5ae66013ad9d34455fff38b87993cf5cb52cf4bf76fd064d024`. F2 rebuilt each message from the retained client tensors and original fit metadata, matched `prior-body.json`, then checked the token, size, sender, boot and sequence. The retransmission at 03:18:29.855722 was rejected by ServerApp 47804 at 03:18:29.856778 with `context mismatch` inside the active Round 2 window. The client observed closure at 03:18:29.858818.

The collector checks session, logical round and base before admitting a contribution. Both the historical round and base differ, so this run alone cannot isolate which field caused rejection. D11 and D12 are the planned isolated controls. The stale frame has no second validation, selection, receipt or model effect. The client reconciled the genuine Round 2 receipt at 03:18:38.950508.

All 101 application frames matched the reconstructed multiset, including 25 valid direct submissions, their 25 provisional replies, 25 receipt requests, 25 durable responses and one rejected replay. The 37,175 application-frame bytes exclude Raft traffic and transport overhead. An earlier durable acknowledgement confirms a historical contribution. Each new model step still requires its own round, base, membership and receipt.

## 4. Independent log and model reconstruction

All five original state files have term 4, boot 1, commit index 5 and the same six entries. I recalculated the chained SHA-256 prefixes for both observed log and observed committed state. All 1,366 status samples matched, with no unavailable-status events. Each checkpoint number below references the digest table that follows. Application counts refer to the first matching position selected by the manifest reader and do not assign a separate update to an inherited copy.

| Index | Term | Leader | Entry | Round | Members | Canonical manifest SHA-256 | Checkpoint | Applications |
|---:|---:|---|---|---:|---|---|---:|---:|
| 0 | 1 | node1 | flower_round | 1 | node1, node2, node3, node4, node5 | `901c248e8b35b924c008dacf65dd1951793c5c17a4416df892d43c5f26326a8a` | 1 | 1 |
| 1 | 1 | node1 | flower_round | 2 | node1, node2, node3, node4, node5 | `5f5400c4fdcdd85f2caf0754839575ad57bf68fd79df75432147a7f9aa42956c` | 2 | 1 |
| 2 | 1 | node1 | flower_round | 3 | node1, node2, node3, node4, node5 | `589cec43799fa619c00705534dc5a5490a2aa63a92532934f73ba140aaa2f9f4` | 3 | 1 |
| 3 | 1 | node1 | flower_round | 4 | node1, node2, node3, node4, node5 | `a79b7058f1c1375b0d82f35ff03b9e5cb9feaae31ccc9de67b62d10d6c3aee2e` | 4 | 1 |
| 4 | 1 | node1 | flower_round | 5 | node1, node2, node3, node4, node5 | `6caa53d763e5081cff570d398125f804fb5d585efb28e7cd317bd3fcf4425c1c` | 5 | 1 |
| 5 | 4 | node2 | flower_round | 5 | node1, node2, node3, node4, node5 | `6caa53d763e5081cff570d398125f804fb5d585efb28e7cd317bd3fcf4425c1c` | 5 | 0 |

Node1 became leader in term 1 at 03:17:31.782994. After the Round 5 stage at 03:19:39.133198, node4 recorded a timeout in term 1 at 03:19:39.326. Other peers subsequently logged timeouts in term 2. Node2 was a candidate in term 3 at 03:19:39.567532 with five entries and commit index 3. Its next timeout preceded its term 4 election at 03:19:39.814109. No term 2 or 3 winner was observed. All five final vote fields identify node2.

Each peer sampled the five-entry prefix with index 3 committed, then the six-entry prefix with index 5 committed. The original Round 5 command at index 4 was inherited. There is no independent evidence of a separate term 1 majority committing that position before the term change. The [manifest ingress](../../work/x33/physical_testbed/flower_manifest.py#L18) permits a higher-term copy of the unchanged inherited command when its predecessor is committed. Node2's term 4 entry advanced the observed prefix. [ManifestCommit](../../work/x33/flowerapp/dual_loop_flower/manifest_commit.py#L103) rejects conflicting commands and returns the earliest matching position. That explains the index 4, term 1 application record at 03:19:39.864824. Checkpoint 5 persisted at 03:19:39.888409. The extra entry was unrelated to the Round 2 replay.

The observed election and prefix evidence supports the original replay control. D10 did not enable the leadership-specific peer probe. Exact vote delivery, individual acknowledgement sets, the cause of the unscheduled timeouts and the exact instant of physical commitment cannot be reconstructed. There is no claim of two independent Round 5 quorum commits.

For each step, the verifier checked five distinct participant identities, regenerated payload digests, checked base continuity, compared stage and receipt contents, and reconstructed both tensors with sample weights 90/450. It checked the command against the inbox, Raft entries and healthy N2 smoke, whose trajectory also matches the first five checkpoints of MR0-N0. The first four payloads were reconstructed against journal hashes. Only the latest checkpoint payload is retained directly. The observed synthetic held-out score was 150/150.

| Round | Aggregate SHA-256 | Checkpoint SHA-256 | Maximum absolute error |
|---:|---|---|---:|
| 1 | `2a516474b9363bfab632330906cf39334aaf6216bea016743e6a10b8c31686e9` | `2a12d20388d2574aa9f40f7cbf9dc3d323255fbef4e5c4e573c5cfd5c54df9f0` | 0.0 |
| 2 | `99e2d84843641b78e255bf31dd35cfd179ce6fdb2ea2236f98539d05744aa453` | `6ad81f5770eb7791de8b75dbc34299cdbe4b40ebf885d825122e01e73fe24791` | 0.0 |
| 3 | `6302f51344f235cac8585e2c4cb7a4065128fc6c6d4f25fabebd95d82a756c6e` | `c3d65cffed7ab90f279de34f7050b2ecb08e1381354163236c9eb5ddda044119` | 0.0 |
| 4 | `b5f8b87bc4c1befe87c49303086ea1d42a1118d9e62c03777c4780ab0288339b` | `31ee126e1368bb3053d231ac1b188a2c8fb78200c7ffc4aad7cf15c0ccc7a20d` | 0.0 |
| 5 | `02c6f6710599739b620b4b13dd55520967bb83b6f90b8cf54eb48869965733e1` | `5d7f688034219a8f709f0febc634a5748c70ff5a3f18edd254c68fc31f339e5e` | 0.0 |

| Assessment | Verdict |
|---|---|
| Application safety | Passed for this trace. One authorized checkpoint per logical round, no contradictory manifest or duplicate application. |
| Training liveness | Passed. Five rounds in one submission. |
| Replay handling | Passed. Historical payload rejected before admission. |
| Evidence completeness | Sufficient under the predeclared D10 protocol. Individual per-voter acknowledgements were outside this control's instrumentation. |
| Original F1 outcome | Unverified, preserved verbatim. |
| Independent F2 decision | Category A. Accepted retrospectively, no replacement trial. |

## 5. What changed and what stays frozen

The correction is separate from the experimental application, F1 and the C12 amendment. No frozen runtime file, deadline, recovery allowance, quorum rule, participant rule, scenario, historical test or original reservation changed.

- [physical.py](../../mr33_f2/physical.py) retains every position. A copy must be adjacent, in a higher term, canonically identical including session, logical round, base, aggregation method and ordered contributions. It requires a recorded leader for the term, corroboration of the inherited prefix with the preceding round committed and later convergence by at least three peers including the successor, matching sampled checksums and matching final states on all five peers. Every logical step still needs a matching stage, authorized manifest, receipt set and exactly one journaled model transition. Compacted, missing, conflicting and unexplained entries stop verification.
- [verify.py](../../mr33_f2/verify.py) separates the wire round from the active collector round. It checks sender lifetime, frame bytes, selection window, receiver rejection, client closure, actual receipt identity, member tensors and aggregate. This applies to D10 through D12. D11 and D12 use Round 2 on the wire. C14 and CF5 retain their own fault checks if a similar physical copy occurs. Leadership interventions retain their explicit election and acknowledgement requirements including the separately verified six-position C12 path. An unsupported extra entry in a leadership case still stops the batch for review. Sampling alone cannot replace direct intervention evidence.
- [history.py](../../mr33_f2/history.py) binds the new decision to the original summary, terminal, snapshot contents, session gates and frozen identifiers. [batch.py](../../mr33_f2/batch.py) starts a separate ledger at the F2 release hash. F2 uses the existing exclusive writer, job ownership, cleanup, source checks, port checks, deadlines and evidence sealing. It cannot reserve a prefix case. A failed, incomplete, unsealed or inconsistent predecessor blocks continuation. Preserve any stopped attempt for independent investigation.

## 6. Qualification results

[Commands, exit codes, size checks and log hashes](../../results/revision11/11_8b/mr33_f2/b8dd70604f-checks.json) use the project virtual environment. All five checks exited 0. No warning filters or prior assertions changed.

| Check | Outcome | Seconds |
|---|---:|---:|
| F2 focused standard | 44 passed | 1.81 |
| F2 focused strict | 44 passed | 1.86 |
| Existing focused strict, including C12 and F1 | 159 passed | 15.98 |
| Full standard collection | 568 collected | 3.82 |
| Full strict collection | 568 collected | 3.13 |

Both collections had identical IDs. The 44 new cases are a separate verifier suite outside default test discovery. They include both reproduced F1 failures, identity, membership and receipt substitutions, multiple term changes, absent physical proof, missing or duplicate application evidence, invalid stages and the continuation guard. D11 and D12 unit fixtures use disposable changes to retained values. They supply no formal outcome.

The existing F1 session recorded 568 standard passes in 88.75 s and 568 strict passes in 72.12 s. This review collected the complete suite and ran the focused tests. Fresh complete standard and strict execution is still mandatory in ordinary Windows PowerShell. Preflight also runs the existing 93 focused tests, C12 (32), F1 (34) and F2 (44) checks. The 65 core modules had maxima of 249 file lines and 44 function lines, and F2 had maxima of 200 and 38. The Windows wrapper repeats the mandatory wc and budget checks. Read-only wrapper review, status and separate summary generation succeeded. No claim of live F2 continuation execution is made.

## 7. Preservation and accounting

The 17 F1 reservations have unique identities and linked terminals. The 2,231 archived file entries and session records were checked against the retained evidence. All 16 earlier assessments reproduced their saved reports exactly. Only D10 has a new interpretation. The development review covers 14 controls, including the original C12 finding and its separate reassessment. The 25 earlier slots retain 24 verified and one seed-43 healthy N2 timeout. The prior 17-configuration study retains the MR3-N2 retrospective decision and MR4-N2's unsuccessful 9/10 outcome.

| View | Five-round completions | Expected safe noncompletion | Unverified | Reserved | Unstarted |
|---|---:|---:|---:|---:|---:|
| Immutable F1 | 15 | 1 | 1 | 17 | 11 |
| With retrospective D10 decision | 16 | 1 | 0 | 17 | 11 |

The second row accounts for 81 logical checkpoints, 82 physical positions and 405 reconciled contributions. C4 stopped after Round 1, leaving five Round 2 contributions pending. Its outcome is still expected safe noncompletion. No restart, replacement trial or new formal reservation was used.

| SHA-256 binding | Value |
|---|---|
| [Development review](../../work/x33/batch/development/qualified-c12-review.json) | `9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657` |
| Frozen runtime identity | `46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175` |
| Original MR33-F1 release | `58f2ba77da11ab329b68e632a518a366d1e71a7307fa1991d87d9f73d6cc18b5` |
| [Original summary](../../work/x33/batch/formal-summary-61c67fb87b9440f18e7c68e2ade370f6.json) | `ed187c4d0ab7edac39e77cf50774e4f7f6627f7beba385e0885bdbf4f3f540ac` |
| Original D10 terminal | `81a5e8467cc8dec874e8192af4d1ce9297e548c0193973c7b926c75041597e4e` |
| Separate reassessment | `afda93bd9349d293c2985dd6af118286472d7761e5feae068c3969eb45314e0a` |
| [MR33-F2 release](../../results/revision11/11_8b/mr33_f2/release.json) | `caa148ab1b88f44158ba63fd57aed2d44f83ef1e28399d211ede26673b158ebc` |
| [Combined pre-continuation summary](../../work/x33/batch/formal-f2-summary-8e6216302dea476b892a7166020d6562.json) | `f75bf3a75f54720f7848d224d503698cbe2a8d0e4b1c4e198bafa770d1b5c236` |

## 8. Ordered continuation

All slots use the existing five-peer, five-round, N2, seed-42 standard configuration. Each requires correct model progression, direct fault evidence, reconciled receipts, process cleanup and a verified snapshot. L3 and CF6 target Round 4 after repeated faults. Other targets are Round 2.

| Slot | Case | Required evidence | Additional dependencies |
|---:|---|---|---|
| 18 | D11 | Foreign session rejected, valid current submission retained | — |
| 19 | D12 | Incorrect base rejected, eligible model unchanged by challenge | — |
| 20 | C14 and D7 | Death after checkpoint and separately proven delayed rejection by replacement before Round 3 dispatch | D6, C10 |
| 21 | L1 | Death before proposal and independently elected successor | — |
| 22 | C11 | Death after append before broadcast, successor and authorization | — |
| 23 | C12 | Death after commit, direct majority proof, single application | — |
| 24 | L2 | Minority cannot advance, quorum restoration enables commit | — |
| 25 | L3 | Forwarded contributions in Rounds 2 and 4, re-election | L1, MR3-N2 |
| 26 | CF3 | Forwarded inclusion before leader death | C11, MR2-N2 |
| 27 | CF5 | Dropped durable reply, duplicate challenge, independent receipt retry | D6, isolated lost |
| 28 | CF6 | Repeated refusals, forwarding, minority and restoration | L2, MR3-N2 |

A shared C14/D7 run consumes one slot and needs both proofs. Previous successful dependencies are retained. Future dependencies must pass in order. No full requalification of native development is needed.

## 9. Ordinary Windows PowerShell handoff

**Conditional GO for the last 11 only.** Use the following block once when authorized to continue. The operator supplies the reviewed qualification and the new release. The first F2 invocation is `execute`, even though F1 already has 17 reservations. It performs mandatory verification before reserving D11.

```powershell
Set-Location -LiteralPath (git rev-parse --show-toplevel)
$review = '9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657'
$revision = 'caa148ab1b88f44158ba63fd57aed2d44f83ef1e28399d211ede26673b158ebc'
.\run_mr33_f2.ps1 execute -Review $review -Revision $revision
Write-Host "Formal continuation exit code: $LASTEXITCODE"
```

For qualification alone, substitute `.\run_mr33_f2.ps1 verify -Review $review -Revision $revision` for the execute line. It does not reserve a trial. A later execute still requires fresh checks. For an evidence-only integrity check use `.\run_mr33_f2.ps1 review -Review $review -Revision $revision`.

From a second ordinary PowerShell window run the monitor.

```powershell
Set-Location -LiteralPath (git rev-parse --show-toplevel)
.\run_mr33_f2.ps1 watch
```

Stop only the monitor with Ctrl+C. Use these individual commands as needed from the same directory. Pause requests take effect between jobs. Allow the active job to finish sealing and the writer to exit before resuming. Use the original shell with the two variables above for resume. Never clear a reservation or use resume to replace a failed case.

```powershell
.\run_mr33_f2.ps1 status
.\run_mr33_f2.ps1 pause
.\run_mr33_f2.ps1 resume -Review $review -Revision $revision
.\run_mr33_f2.ps1 summary
```

The first two commands are independent operator actions. Use summary when the writer is idle. Successful completion also writes a unique `work/x33/batch/formal-f2-summary-<id>.json` with the original results, D10 decision and new slots. The new ledger lives under `work/x33/batch/formal-f2`. Logs are under `work/x33/batch/logs`. Confirm 28 reserved, 11 new sealed completions, no remaining slots and no unresolved evidence errors before reporting completion.

The first 17 native jobs averaged 172.58 s. At that rate 11 more jobs would take 31.6 minutes. Allow approximately 40–55 minutes for jobs, gates, reconstruction and sealing, with extra time for load or investigation stops. This is a planning estimate.

The evidence covers trusted processes on one Windows host with surviving storage and runner-managed resubmission where applicable. It does not establish autonomous recovery, host or disk loss tolerance, Byzantine resilience, statistical reliability or ML superiority. The retained D10 outcome is a retrospective verifier correction. The final 11 outcomes remain unknown.
