# Post-study engineering maintenance

The published study used versioned copies and overlays recorded in the [frozen research snapshot](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/c145dc28340fb423028d78210137e98c27458565). This maintenance starts from [the later dashboard integration](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/commit/f33b240b836279bae2dfc59cfab1d22e8eee7fe5). None of the 70 historical configurations used these corrections. No training runs or new fault schedules were started for this review.

## What changed

| Concern | Previous behavior | Maintained behavior |
|---|---|---|
| Independent client receipts | The first failed lookup ended the callback. Directory enumeration determined which record went first. | Numeric logical-round order, one lookup per eligible record, explicit unresolved outcomes and a final callback failure if any remain. |
| Contribution identity | Six dictionary permutations yielded six different IDs for the same operation. | Explicit field order yields one ID across all six. |
| Generic Flower setup | A training minimum of zero inherited the three-report minimum. | This default remains. Opting into the five-client settings activates separate checks before opening the database. |
| Published evidence | The publication checker verified a file and then reopened it for accounting. The historical numerical verifier prefers loose JSON. | Accounting and identity checks read the same bytes they hash. The maintained entry point rejects ambiguous archives before use. |

### Reconciling retained updates

The active [client callback](../flowerapp/dual_loop_flower/client_app.py) calls [reconcile](../flowerapp/dual_loop_flower/recovery_study.py) in study mode. Committed and future records receive no lookup. Before asking about a pending record the client checks the owner, session, filename, round, state, original tensors, sample count, contribution ID and digest. The durable transition requires the exact committed response containing that ID and digest. A provisional transport reply cannot authorize it.

- A transport error, short frame or timeout leaves the record pending. An unknown or rejected reply also leaves it pending.
- A mismatched identity, digest or malformed response is an integrity error for that entry. No acknowledgement is written. The client reports the affected round and still checks independent entries. A malformed local journal, identity conflict in local storage, interruption hook or persistence failure stops processing immediately.
- The existing C13 hook stays between response receipt and the durable transition. Successful changes use the existing flushed, synced temporary file and atomic replacement. A later failure cannot undo an earlier successful transition. No retry loop was added.
- After lookup failures the callback raises `ValueError` with the affected rounds and failure categories. Callers must not depend on a raw socket exception escaping unchanged. Another eligible callback is required to revisit pending entries.

In a two-journal fixture the first lookup independently timed out, returned unknown, returned rejected, returned the wrong digest or returned the wrong ID. Before maintenance each of the five cases attempted one lookup and left both pending. After maintenance each attempted two, retained the first as pending and durably confirmed the second. The all-success control confirmed both before and after. These isolated checks do not explain the historical 49 pending records.

### Identity and historical compatibility

[contribution_identity](../flowerapp/dual_loop_flower/receipts.py) uses SHA-256 of the UTF-8 encoding of `repr((receipt_session, receipt_round, receipt_base, client))`. Both the order and tuple serialization match the original canonical caller. A context must contain precisely those three receipt keys. Session and client must be nonblank strings, the client is limited to 128 characters, the logical round is a positive integer, and the base is a lowercase 64-digit hexadecimal SHA-256 digest. Unrelated fit metrics remain allowed outside that context. The payload digest still binds the tensor data and sample count separately. No ID was rewritten.

[The compatibility checker](../tools/verify_contribution_ids.py) joins by run, logical round and client. Repeated model identities across matched runs are legitimate. It separately compares the historical formula and the maintained record builder, with reversed input order and archived tensors. Identical recommitments are checked before counting a round once. The first draft of the checker incorrectly treated all 1,884 membership-file rows as applied. The additional 49 are pending rows. Each was checked against the next logical round and the preceding aggregate or initial zero model, never added to the applied denominator.

| Archived population | Verified | Interpretation |
|---|---:|---|
| Applied memberships | 1,835 / 1,835 | Five contributions at each of 367 logical checkpoints |
| Retained client journals | 1,709 / 1,709 | Independently checked against receipts, payloads and canonical journal hashes |
| Committed journals | 1,660 / 1,660 | Applied entries in the adapter modes |
| Pending journals | 49 / 49 | Unapplied entries, no acknowledgement inferred |

### Configuration boundary

[Flower defaults](../flowerapp/pyproject.toml) keep `five-client-study = false`. Generic training uses the explicit minimum, or the report minimum when zero. With the supplied defaults that means three, and checkpoint persistence is disabled.

[training_requirements](../flowerapp/dual_loop_flower/server_app.py) validates an explicit opt-in. This example describes settings only. It does not launch workers.

```toml
five-client-study = true
min-training-clients = 5
min-agreeing-peers = 3
num-partitions = 5
samples-per-peer = 90
feature-count = 6
```

Also supply a nonblank `experiment-id` and three distinct absolute paths. `checkpoint-path` names a database file, `manifest-inbox` a directory and `raft-state-directory` an existing directory. The validator checks path types and incompatible locations before opening SQLite. It cannot predict future permissions, guarantee durability, count actual registered workers or certify a complete reproduction from settings alone.

In a five-voter Raft cluster a majority is three voters. Separately the application requires three distinct agreeing leadership reports in the newest eligible term. Those observations confer no votes. The formal workload used five clients and required five eligible matching updates. Flower's minimum is a lower bound. A larger registered population is a different deployment. No Raft voting, quorum, log or checkpoint rules changed.

## Read-only verification

Use a clean, trusted checkout with no concurrent writers. Run the publication checker first and stop on any nonzero exit. It pins `SHA256SUMS`, requires all 47 listed paths, checks their bytes and rejects loose JSON siblings of compressed inputs. The identity check repeats the gate. The ordinary publication check needs only Python 3.11+. Identity checks use the Flower adapter dependencies. For exact historical numerical verification use the qualified Windows environment with Python 3.12.10 and NumPy 2.5.4.

```powershell
python -B tools/verify_publication.py
if ($LASTEXITCODE) { throw 'Publication verification failed' }
python -B -m tools.verify_contribution_ids
if ($LASTEXITCODE) { throw 'Identity verification failed' }
python -B results/revision11/11_8b/final/verify.py
if ($LASTEXITCODE) { throw 'Frozen numerical check failed' }
python -B tools/verify_publication.py
if ($LASTEXITCODE) { throw 'Post-check failed' }
```

The frozen verifier opens its own files. A direct invocation can still select an unlisted loose JSON file. Before and after checks cannot exclude concurrent replacement, so use an immutable or exclusively controlled checkout. Windows and Linux may serialize different ZIP creator metadata in NumPy archives. A byte-hash mismatch remains a failure even if arrays compare equal. Report discrepancies separately and preserve originals.

The dashboard verifies its pinned native manifest and consumed files, including compressed traces. Its archived simulator views use the reviewed study IDs. Three historical CSV sidecars require Windows line endings for hashing, which are reconstructed only in memory for the specified studies. This is separate from native checks. Supplemental simulator sidecars provide consistency with local metadata, not independent authentication.

## Validation record

| Check | Result |
|---|---|
| Focused adapter, configuration, publication and archive tests | 129 passed in 17.53 s with the temporary-workspace adaptation below |
| Dashboard Python checks | 47 passed in 6.78 s, including the 143 original fingerprints, timestamp reversal, missing selection, shadow input and tamper checks |
| JavaScript groups | Four passed, covering the ten-step tour, 20 replay sequences, controls and 32 lifecycle frames |
| Build and serving | Windows x64 documented build completed. Batch launcher check, 13 API endpoints, assets, WebSocket playback and legacy startup passed |
| Offline publication and historical numerical checks | 47/47 hashes, 70/70 configurations, 60 full completions, 367 checkpoints and 332 reference comparisons. Original numerical verifier passed across 25, 17 and 28 slots |

The managed Windows session denied access to pytest's default temporary directory. The combined run used the dashboard's existing `FixtureDirectory` plugin. One existing checkpoint audit test also failed to create its temporary backup with the standard-library directory helper. A process-local test harness supplied a fresh disposable workspace for that helper only. The database backup, validation logic and assertions ran unchanged. This is not confirmation that the default temporary-directory path works on that runner. The workaround was not added to runtime code. Two socket cases initially failed because a fixture used the placeholder `base`. The updated fixture computes a real initial digest. All original delivery and duplicate assertions remain. The full research suite was outside this verification scope.

Reproduce the focused checks in an environment with ordinary temporary-directory access, from the repository root with the [dashboard dependencies](../dashboard/README.md) and check requirements installed. The following shell command uses line continuations for readability.

```sh
python -B -m pytest -q -p no:cacheprovider --tb=short \
  tests/unit/test_contribution_identity.py tests/unit/test_flower_durable_receipts.py \
  tests/unit/test_native_flower_manifest.py tests/unit/test_flower_checkpoint.py \
  tests/unit/test_flower_configuration.py tests/integration/test_data_leakage.py::test_native_server_reserves_test_for_final_round \
  tests/unit/test_receipt_reconciliation.py tests/integration/test_revision11_8b.py \
  tests/integration/test_c3_predecessor.py tests/integration/test_revision11_8a_delivery.py \
  tests/unit/test_publication_inputs.py
```

The [dashboard checks](../dashboard/README.md#independent-checks) require the production build. Recharts 2.15.4 remains locked. npm warns that branches 1.x and 2.x are inactive. Evaluate a supported 3.x migration separately with chart, tooltip, accessibility and layout regression checks. No dependency migration or UI redesign was necessary.

## Fingerprints and research limits

The active files `flowerapp/dual_loop_flower/receipts.py`, `recovery_study.py` and `server_app.py`, plus `flowerapp/pyproject.toml` and `tests/integration/test_revision11_8a_delivery.py` are represented in historical source manifests. Their maintained versions intentionally diverge. Use the frozen publication commit and the corresponding study snapshots for historical checks. No historical hash was regenerated. The maintained publication tool, documentation and dashboard checks are outside the frozen research input set.

The seed-43 healthy N2 timeout, MR3 provisional timeout and reassessment, MR4 nine-round stop, C4 prescribed stop and D10 original rejection and reassessment remain recorded. H42 remains partial. The native runs were single-host, with surviving local storage and explicit runner resubmission. Standard and shared-classifier simulator policies each produced six unnecessary handovers in 140 trials per policy. This work establishes no new performance claim, autonomous failover or independent-host durability.
