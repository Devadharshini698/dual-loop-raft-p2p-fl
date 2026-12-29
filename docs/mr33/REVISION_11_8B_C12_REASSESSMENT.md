# C12 development failure investigation and separate reassessment

**Decision — accept C12 on independent review for development only.** This is a verifier defect. The fault ran, the successor committed the unchanged Round 2 command at a second position, and the application advanced once. No retry of C12 is justified. No formal result or new execution is claimed.

## Record and contract

- Frozen MR33 source SHA-256 `46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175`. The audit checked the parent, frozen inputs, overlaid execution files, all twelve development links and snapshots, and original session gates. It also reran the original read-only assessments of the other eleven records and compared their saved reports.
- Session `53c4889001c14912bf160e53ad2a4fd7`, attempt `1ec4d553f38a4e418c597e89f172b07a`. Relative to `work/x33`, see `batch/development/C12`, `results/revision11/11_8b/C12-e107392362`, `work/loopback-073ff0ad`. The 130-member archive SHA-256 is `4b75be014d7f7468dccdfeb5209ad4a6ab7045836cbfc9afcc4eb07860c3bb3d`. The terminal SHA-256 is `bd8dc513a0d61a862f4627afc7feea205f569a7cd895a3364e10ef40ba215020`.
- Original status remains `unverified`. The launcher exited 0 and the outer development gate stopped. The original C12 definition and frozen [matrix](../../results/revision11/11_8b/mr33/remaining.json) require a Raft leader crash after Round 2 commitment and preservation of the original manifest. N2, seed 42, five peers, five rounds, standard Raft policy. This control does not require killing the Flower ServerApp before its checkpoint.
- The original traceback is `mr33/batch.py:108 → mr33/assess.py:105 → mr33/models.py:61`. The assertion `len(entries)==len(rows)==len(stages)` raised `ValueError: positions, stages, receipts` for 6, 5, 5. A second equality at `mr33/assess.py:107` counts positions as completed rounds. The singleton unpack in `mr33/boundaries.py:128` also assumes one commit observation per round. Fixing just the first equality would leave two invalid assumptions.

## From leadership to application

The frozen runtime files below are under `work/x33`. The log uses zero-based indices. Every final durable state has exactly this complete committed prefix, commit index 5 and term 3. There is no unexplained entry, suffix or snapshot gap.

| Index | Term | Logical round | Leader | Observed commit quorum | Application action |
|---:|---:|---:|---|---|---|
| 0 | 1 | 1 | node3 | 1, 2, 3 | Checkpoint 1 |
| 1 | 1 | 2 | node3 | 1, 2, 3 | Checkpoint 2, crash trigger |
| 2 | 3 | 2 | node4 | 1, 2, 4 | Identical command, no second application |
| 3 | 3 | 3 | node4 | 1, 2, 4 | Checkpoint 3 |
| 4 | 3 | 4 | node4 | 1, 2, 4 | Checkpoint 4 |
| 5 | 3 | 5 | node4 | 1, 2, 4 | Checkpoint 5 |

1. Node3 won term 1 with votes from nodes 1, 2 and 3. The correlation check in `physical_testbed/replication.py:120–134` and current-term majority rule in `src/core/raft_node.py:202–223` precede the persistent commit observation in `physical_testbed/runtime.py:112–117`. The C12 hook in `peer_probe.py:9–47` writes and syncs the commit event and exclusive death marker, then calls `os._exit(86)`. The marker matches the original Round 2 commit exactly.
2. Worker 36356, boot 1, was the original node3 leader. The process table records node3 launcher 50692 exiting 86. The controller saw the exit 47 ms after the commit marker. The ownership samples show the old pair at 21:04:14.117684 UTC and the replacement pair without the original at 21:04:24.128460 UTC on 28 December 2026. The rebooted node3 launcher was 46184, worker 26628, boot 2. Its first observed status had term 1, two entries and commit index 1. It then caught up. The final ownership sample was empty. Exit 86 belongs to the observed launcher. There is no separate OS exit record for the worker.
3. The Round 2 commit marker and ServerApp confirmation share monotonic timestamp 1355008078000000 ns. The checkpoint event followed by 31 ms on that clock. The exact instant of OS death relative to SQLite persistence cannot be resolved from this sampling. The ordered hook and exit evidence establish the required post-commit crash.
4. At 21:04:17.357–451 UTC, followers 1, 2, 4 and 5 had two entries but local commit index 0. Nodes 1 and 2 timed out at 21:04:17.478767, node5 at .488773, all reporting term 1 before increment. The native timeout method logs before incrementing and self-voting (`physical_testbed/runtime.py:79–92`). These are competing term 2 candidates. No term 2 winner was recorded. The complete ballot history and packet order are unavailable, so a split vote is consistent with the evidence but its exact allocation is unknown.
5. Node4 timed out in term 2 at .725756. Worker 3348 won term 3 with nodes 1, 4 and 5, 484 ms after the marker and before node3 restart. The successor's before-proposal record has last index 1 and commit index 0. The final vote fields are node4 on four nodes and null on the restored follower. These fields cannot recover earlier ballots.
6. `physical_testbed/flower_manifest.py:19–36` permits the current leader to propose a matching inherited command from an older term when locally uncommitted and the predecessor is committed. A conflicting, already locally committed or same-term copy is rejected. The pending inbox still held the exact Round 2 manifest. Node4 committed its current-term copy 609 ms after the original marker. This is a second physical authorization of the identical command. Its canonical SHA-256 at both indices is `5f5400c4fdcdd85f2caf0754839575ad57bf68fd79df75432147a7f9aa42956c`. It is neither an empty barrier nor a different contribution set.
7. `flowerapp/dual_loop_flower/manifest_commit.py:91–110` rejects conflicting commands and returns the first matching position. `verify_revision11_8b.py:25–44` checks every matching position against staging. Flower recorded only index 1 in term 1 for Round 2. There was one ServerApp worker (51152) and one submission from 0 to 5. There was no Flower restart. Training took 112.16 s in study0.log, the submission took 126.079 s, and the enclosing native job took 138.641 s. The 484 and 609 ms offsets are leadership and replication observations, not end-to-end training recovery times.

## Independent reconstruction

The [reassessment](../../results/revision11/11_8b/mr33c12/reassessment.json) records all contribution IDs, sample counts, payload and checkpoint digests, predecessor and aggregate hashes, votes, quorum events, timing and process evidence. It links to the original C12 result without modifying any original file.

- SQLite opened read-only with an empty or absent WAL. Integrity, five staged manifests, five completed rows, five inbox commands and the single latest checkpoint all agreed. The check re-derived every identity and tensor digest from retained payloads, matched the original voter and term, rechecked the 25 direct submission paths and all 25 client journals, and required one durable reconciliation after persistence per identity. The 100 checked application frames total 36,200 bytes. These exclude Raft and lower-layer traffic.
- Each round has five distinct members with 90 training examples each. The independent sum of sample-weighted tensors divided by 450 started from the zero model and used the previous reconstructed model digest at every step. The separate five-round healthy N2 smoke (`loopback-5da615fb`) matched the first five rounds of the ten-round MR0-N0 healthy control (`loopback-709d7098`). C12 matched both on every member, sample count, base, aggregate and serialized checkpoint. Earlier checkpoints are reconstructed against stored journal hashes. Only the final checkpoint byte array is retained directly.
- There is one selection, stage, aggregate event, authorized application and checkpoint per round and no duplicate logical identity. The held-out synthetic test split independently reproduced 30/30 per client, 150/150 overall. Accuracy by itself cannot demonstrate recovery.

| Round | Application position (index, term) | Members | Maximum absolute tensor error | Reconstructed checkpoint SHA-256 |
|---:|---|---:|---:|---|
| 1 | (0, 1) | 5 | 0.0 | `2a12d20388d2574aa9f40f7cbf9dc3d323255fbef4e5c4e573c5cfd5c54df9f0` |
| 2 | (1, 1) | 5 | 0.0 | `6ad81f5770eb7791de8b75dbc34299cdbe4b40ebf885d825122e01e73fe24791` |
| 3 | (3, 3) | 5 | 0.0 | `c3d65cffed7ab90f279de34f7050b2ecb08e1381354163236c9eb5ddda044119` |
| 4 | (4, 3) | 5 | 0.0 | `31ee126e1368bb3053d231ac1b188a2c8fb78200c7ffc4aad7cf15c0ccc7a20d` |
| 5 | (5, 3) | 5 | 0.0 | `5d7f688034219a8f709f0febc634a5748c70ff5a3f18edd254c68fc31f339e5e` |

## Correction and validation

The [versioned amendment](../../results/revision11/11_8b/mr33c12/revision.json) is isolated in `c12_review/` and `run_c12_development.ps1`. The original verifier, tests, deadlines, source overlay, ledger and protocol remain untouched. The exception to the physical/logical count equality is bound to the exact sealed C12 development terminal, identical adjacent Round 2 commands, two distinct elected leaders, increasing terms, full before/append/commit evidence, and independent majorities. Every physical slot must be accounted for. No general duplicate filtering is used. The correction is retrospective and cannot automatically approve a future formal result.

- The original gate logs from session 53c4889001c14912bf160e53ad2a4fd7 passed 93 focused tests, 568 standard in 87.05 s and 568 strict in 74.05 s, all exit 0. The original wc record covered 6,980 lines. Its log hashes for the three pytest runs match the sealed gate.
- A preliminary supplemental run had 31 passes and one harness failure because the direct trace helper omitted the derived manifest hash. Moving the hash calculation into the trace helper corrected that inconsistency. The final [managed check record](../../results/revision11/11_8b/mr33c12/c6825dbf2d-checks.json) includes command vectors and hashes. The separate tests passed 32 standard and 32 strict, including counterexamples for changed digests, counts, memberships, unknown entries, minority/duplicate votes, forged boundaries, repeated application and failed predecessor records. All 93 frozen focused checks passed. Both full profiles collected the same 568 IDs.
- Size checks via byte counts and AST passed for 65 core modules, maximum file 249 lines and function 44 lines. The new review files have at most 166 lines and 26 lines per function. The managed wc invocation failed creating its signal pipe (Win32 error 5, exit 3221225794). The disposable pytest fixture probe encountered WinError 5 listing its temp directory during session cleanup and exited 1 without a complete test summary. No fresh complete suite is claimed in this environment. Ordinary PowerShell must repeat the full gates. The read-only PowerShell status command checked the revision, recomputed the audit and exited 0.

## Development continuation only

The original ledger still shows 10 completed, C4 expected safe noncompletion, and C12 unverified. The separate review supports 11 completed including C12 and one expected safe stop, 12/14 reserved. Only L2 and isolated receipt loss (`lost`) remain. Formal reservations are 0/28. This is a single-host development observation under a trusted process and surviving local storage assumption. No independent-host durability or statistical claim follows.

Run from ordinary PowerShell. The script runs the original fresh verification and both supplemental suites before the next reservation. The hash below identifies this amendment only. It is not a formal review token.

```powershell
Set-Location (git rev-parse --show-toplevel)
$review = '01637a630942acb871efc2ba7e434fd4f77022beef1412699f1791a9b41da5d6'
.\run_c12_development.ps1 development -Review $review
Write-Host "Development exit code: $LASTEXITCODE"
```

Use `status` instead of `development` for a read-only check or `verify` for preflight alone. The script uses the same batch lock and original trial function, refuses failed or open slots, retains the C12 terminal as L2's predecessor and will never replace completed records. L2 still requires observed minority noncommitment and restored quorum. The receipt-loss case requires the actual dropped committed reply, client EOF and matching later reconciliation. A failed control requires review. After both pass, inspect `work/x33/batch/development/qualified-c12-review.json` independently. This supplemental record does not enable the original formal launcher. No formal gate or formal verifier was changed.

