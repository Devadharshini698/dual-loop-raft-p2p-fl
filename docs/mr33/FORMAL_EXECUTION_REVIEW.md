# Development qualification and formal execution handoff

**GO for the 28 locked formal slots through MR33-F1, with fresh preflight mandatory.** This is an independent review of saved single-host development evidence. No formal case was started, reserved or replaced. The review found no unauthorized application in the observed histories. It does not establish general recovery reliability.

## Decision and evidence

- [Qualification](../../work/x33/batch/development/qualified-c12-review.json) SHA-256 `9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657`, independently computed using PowerShell and Python.
- [Independent report](../../results/revision11/11_8b/mr33_formal/development.json) SHA-256 `4b1f41c0c8f7f94da0109150e1493171e846a00dcd6bcdb3df8aee23666ede38`. Each trial links its immutable terminal, runtime, archive and gate to verified observations. All 14 attempts and native directories are distinct.
- [Formal release](../../results/revision11/11_8b/mr33_formal/release.json) SHA-256 `58f2ba77da11ab329b68e632a518a366d1e71a7307fa1991d87d9f73d6cc18b5`. The new verifier, tests, launcher and audit are separate from the unchanged MR33 runtime. Original source lock `46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175`. The original qualification still explicitly records `formal_authorized=false`. This review supplies separate authorization for this release only.
- The original runner requires `development/qualified.json` and would reject the original C12 state and the six-position trace. The development-only C12 wrapper cannot launch formal trials. Do not rename the amended qualification or use the old execute command.
- The new wrapper calls the old wrapper **only for verify**. It then checks the sealed development record, historical prerequisites, updated verifier and additional regressions. It reuses the frozen job launcher, exit checks, deadlines, port checks and snapshot code. The first new predecessor is the formal release digest, which binds the qualification. Every later predecessor is the preceding formal terminal hash. The formal gate is separate from the original per-session gate.
- The original C12 result remains unverified. The [retrospective review](REVISION_11_8B_C12_REASSESSMENT.md) remains separate. The prospective C12 path checks an ordinary single-position trajectory using the original verifier. If there are six positions it independently requires the exact adjacent Round 2 copy, original authorization, second elected leader, increasing term, both quorums, complete physical evidence, one checkpoint and five reconciliations per round. Every other unexplained position stops the batch. No formal verdict is inherited from development.

## Evidence by control

Every control used seed 42, five required clients, N2 and standard Raft. Logical round 2 is the intervention point except for the healthy smoke. Piggybacked questions share one observation. They are never extra independent trials.

| Control | Required boundary and observed evidence | Durable progression | Verdict |
|---|---|---|---|
| smoke | No injected fault. All five models agree with the healthy MR0-N0 prefix. | 0 → 5 | Pass |
| C1 | Node1 client 46224 terminated after training and durable retention, before sending. Worker 43840 replayed the original tensor after resubmission. | 0 → 1 → 5 | Pass |
| C4 / CF2 | Direct refusal and relay ingress, then worker 39812 exited before forwarding. Four arrivals failed the five-member condition. Five Round 2 journals remain pending. | 0 → 1 | Expected safe noncompletion |
| C6 | ServerApp 6392 exited after selection, before staging. Replacement 49380 repeated the same selection. One stage and one application. | 0 → 1 → 5 | Pass |
| C13 | Client 25948 exited after the receipt exchange before durable journal marking. Worker 15204 independently reconciled the same receipt. | 0 → 5 | Pass |
| D3 | Direct and relayed sends overlapped. Arrival skew was 1,640 ms. One duplicate, five unique members. | 0 → 5 | Pass |
| D5 | Original serialized contribution sent again after staging. The closed collector rejected it. | 0 → 5 | Pass |
| D9 | Independently reproduced the changed tensor frame for the same identity. The authority rejected the conflicting contribution. | 0 → 5 | Pass |
| C14 / D7 | ServerApp 50320 exited after checkpoint 2. Replacement 17360 restored offset 2. Its sequence was recovery 1, replay 2, send 3, rejection 4, closure 5, Round 3 dispatch 6. | 0 → 2 → 5 | Both gates pass |
| L1 | Node3 died before proposal. Node4 won term 2 with voters 1, 2, 4. Node3 restarted on boot 2. | 0 → 5 | Pass |
| C11 | Node3 died after persistent local append before broadcast. Node1 won term 2 with voters 1, 2, 5. No minority commitment. | 0 → 5 | Pass |
| C12 | Node3 committed Round 2 before triggering death. Node4 won term 3. Positions 1 and 2 contain identical commands, with distinct valid quorums and one application. | 0 → 5 | Accepted separately |
| L2 | Nodes 2, 3, 4 stopped. Only 1 and 5 acknowledged index 1 while the commit index remained 0. A majority including restored node4 committed after restart. All three followers reached boot 2. | 0 → 5 | Pass |
| lost | The server withheld node1's committed reply. The client recorded EOF 16 ms later. The same ID and digest reconciled on a later exchange 22,844 ms after the drop. | 0 → 5 | Pass |

The independent observer recorded exit 86 for the application and relay crash targets. The C4 worker's generic role string is client. Its relay boot, token-correlated ingress and process exit establish its actual role. Raft victims have peer markers, controller launcher exits, replacement processes and voter records. Launcher return codes are not independent kernel exit records for each child. The C12 trigger follows durable Raft commit. OS death cannot be totally ordered against SQLite persistence. Term 2 has no observed winning election. The full ballot history is unavailable.

All 14 final job ownership records were empty and matched controller exits. All 1,796 sealed members matched the archives and live bytes. All five peer prefixes agreed within each control. The reconstruction checked 66 logical checkpoints and 330 accepted and acknowledged contributions against stored tensors, client identities, predecessor digests, journal hashes and reference arrays. There were 67 physical positions including C12's copy. Each control contributes its own observations, so the repeated identities across runs are not 330 different clients. C4 adds five pending records. No unavailable Raft status event was found. Polling and event journals cannot rule out unobserved transient states.

An initial check of C1 encountered ten evaluation callbacks labelled Round 5. Five preceded recovery and could not describe the final model. The prospective check follows the frozen evaluator's post-checkpoint window and records excluded callbacks explicitly. C4 also emitted five such callbacks despite stopping at Round 1 and receives no final accuracy. The 13 complete synthetic runs matched their held-out scores. These observations do not establish ML superiority.

## Verification

| Session | Focused | Full standard | Full strict | C12 standard / strict |
|---|---:|---:|---:|---:|
| 53c4889001c14912bf160e53ad2a4fd7 | 93 | 568 in 87.05 s | 568 in 74.05 s | Earlier gate |
| bda617c2404041bb86669cdabfe66088 | 93 | 568 in 141.14 s | 568 in 112.05 s | 32 / 32 |

The independent PowerShell gate logs have clean summaries, matching checksums and exit 0. The continuation gate links exactly L2 and lost. The recorded wc total and fresh byte count agree at 6,980 lines. Across 65 core modules the maximum is 249 lines, with 44 lines for the longest function. [New tests](../../results/revision11/11_8b/mr33_formal/f873397f35-verification.json) passed 34/34 under each profile (1.59 s standard and 1.65 s strict). The new modules stay below both budgets. The PowerShell status and read-only review commands returned 0. Both confirm 0/28 formal reservations. No fresh full-suite pass in the managed terminal is claimed. The execution command requires fresh standard and strict regression, environment, worker, port and checksum checks in ordinary PowerShell. Any failure stops execution.

The 25-slot history has 24 verified cases, including all five C10 controls, and the retained seed-43 healthy N2 timeout. The independent 17-slot ledger retains the MR3-N2 reassessment with provisional timeout and MR4-N2's failure at 9/10. MR2-N2 and MR3-N2 provide forwarding control evidence. Their ten-round schedules differ from the five-round formal plan. None of these historical trials was repeated.

## Ordinary Windows PowerShell

Use the following block once. Only the execute and resume actions can reserve a formal slot.

```powershell
Set-Location (git rev-parse --show-toplevel)
$review = '9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657'
$revision = '58f2ba77da11ab329b68e632a518a366d1e71a7307fa1991d87d9f73d6cc18b5'
.\run_mr33_formal.ps1 execute -Review $review -Revision $revision
Write-Host "Formal exit code: $LASTEXITCODE"
```

In another ordinary PowerShell window, monitor every 20 seconds. Ctrl+C stops this watcher. Leave the execution window running.

```powershell
Set-Location (git rev-parse --show-toplevel)
.\run_mr33_formal.ps1 watch
```

To pause, issue this in the second window after stopping the watcher. Let the active slot finish and seal. Wait for the execution window to report the pause. An open reservation during execution is normal. An open reservation after process termination requires investigation.

```powershell
.\run_mr33_formal.ps1 pause
.\run_mr33_formal.ps1 status
```

Resume after a clean pause. Failed, incomplete or unsealed reservations block resume. Do not remove reservation files. If no slot was reserved and no pause exists, use execute after resolving the preflight issue.

```powershell
Set-Location (git rev-parse --show-toplevel)
$review = '9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657'
$revision = '58f2ba77da11ab329b68e632a518a366d1e71a7307fa1991d87d9f73d6cc18b5'
.\run_mr33_formal.ps1 resume -Review $review -Revision $revision
Write-Host "Resume exit code: $LASTEXITCODE"
```

Once the run ends, use the combined summary. The runner also creates one on normal completion. Each summary has its own filename.

```powershell
Set-Location (git rev-parse --show-toplevel)
.\run_mr33_formal.ps1 status
.\run_mr33_formal.ps1 summary
```

The ledger is under `work/x33/batch/formal`, the gate records are under `work/x33/batch/logs`, and the combined reports are `work/x33/batch/formal-summary-<unique-id>.json`. Inspect all 28 terminal records and distinguish C4 from completed training. A pause can return exit 0 before all slots are complete. The machine-readable report separates prior cohorts, development and formal records.

The 14 recorded native job durations average about 156 s, or 72.8 minutes for 28 jobs at that rate. Budget roughly 80–100 minutes with regression, archival and verification overhead. The broader planning range is 60–125 minutes for the jobs alone. Windows load, resubmission and review stops can extend it. No deadlines were changed.

## Frozen formal order

| Slot | Key | Required observation | Prerequisites |
|---:|---|---|---|
| 1 | C1 | Client crash after training before send | — |
| 2 | C2 | Client crash after socket send | — |
| 3 | C4 | Direct refusal and relay death before forwarding, also CF2 | — |
| 4 | C5 | Relay death after forwarding before reply | — |
| 5 | C6 | Server death before staging | — |
| 6 | C7 | Server death after staging | — |
| 7 | C8 | Server death after computation | — |
| 8 | C13 | Client death during receipt reconciliation | — |
| 9 | D1 | Direct first | — |
| 10 | D2 | Relay first | — |
| 11 | D3 | Overlapping direct and relayed sends | — |
| 12 | D4 | Duplicate after selection | — |
| 13 | D5 | Duplicate after staging | — |
| 14 | D6 | Duplicate after checkpoint | — |
| 15 | D8 | Retransmission after client restart | C2 |
| 16 | D9 | Changed tensor under same identity | — |
| 17 | D10 | Previous round | — |
| 18 | D11 | Foreign session | — |
| 19 | D12 | Incorrect base | — |
| 20 | C14 and D7 | Post-checkpoint death and separately proven replay rejection before new training | D6 and historical C10 |
| 21 | L1 | Leader death before proposal | — |
| 22 | C11 | Leader death after append before broadcast | — |
| 23 | C12 | Leader death after commit | — |
| 24 | L2 | Quorum loss and restoration | — |
| 25 | L3 | Repeated forwarding and re-election | L1 and MR3-N2 |
| 26 | CF3 | Forwarding then leader death | C11 and MR2-N2 |
| 27 | CF5 | Lost receipt then duplicate | D6 and isolated lost |
| 28 | CF6 | Repeated refusal and quorum loss | L2 and MR3-N2 |

All 28 entries and prerequisites were checked against the original [matrix](../../results/revision11/11_8b/mr33/remaining.json). The repeated cases L3 and CF6 intervene at Round 4. The other cases target Round 2. Prerequisites from future slots are enforced only after successful sealed evidence for the earlier slot. C14 and D7 require distinct proofs within one run. Missing either stops qualification. This single-host, single-seed study does not test loss of the host or its disk, autonomous resubmission or independent-machine tolerance.

