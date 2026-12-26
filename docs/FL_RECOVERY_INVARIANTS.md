# FL recovery invariants

The simulator's committed-update path and the native Flower path have different persistence boundaries. The simulator replicates updates in the Raft log and reconstructs applied state with `src/fl/update_receipts.py`. The native path stages contribution payloads in shared local storage, commits the manifest in Raft, and validates the staged records and checkpoint before resuming.

| Invariant | Implementation and executed evidence | Status |
| --- | --- | --- |
| Retries keep their identity and conflicting inputs never count twice | `flowerapp/dual_loop_flower/receipts.py`, durable receipt and native manifest tests, simulated lost-ack replacement replay | PASS in tested cases |
| Committed-only application and missing or invalid payload rejection | `manifest_commit.py` checks committed entries and payload digests before aggregation; native manifest tests exercise missing payload and conflicting retries | PASS at adapter boundary |
| Checkpoint cannot advance without a consistent round, model or manifest | Native manifest restart and Flower checkpoint suites; staged contributions and array digests checked before checkpoint acceptance | PASS in tested cases |
| Atomic checkpoint and receipt persistence | `checkpoint.py`, transaction rollback and reopen tests; process-death test remains subject to its local platform branch | PASS for executed local paths |
| Crash between commitment and acknowledgement | Simulated successor reconstructs the receipt and treats a retry as duplicate; manifest replay uses committed state without new fit results | PARTIAL for native process sequences |
| Repeated leader replacement and interrupted application | Abstract delayed/replayed append trace, incremental multi-term replacement property, interrupted simulated checkpoint pilot | PARTIAL, native Flower end-to-end recovery was not executed |
| Committed encoder version consistency | Abstract committed-prefix replay plus implementation tests for durable installation and restart; encoder state is separate from the Flower workload model | PARTIAL for end-to-end native verification |
| Independent-host payload availability | Raft replicates manifest metadata. A hash cannot reconstruct an unavailable model update. Current Flower recovery requires the shared local payloads to survive and remain readable. | NOT EXECUTED for independent hosts |

```powershell
.venv/Scripts/python.exe -m pytest -q tests/unit/test_flower_checkpoint.py tests/unit/test_flower_durable_receipts.py tests/unit/test_native_flower_manifest.py tests/integration/test_recovery_replay.py tests/integration/test_native_dual_loop.py tests/property/test_snapshot_compaction.py
```

These files were included in the 233-test full run. All 20 pilot simulations recovered the exact same-seed uninterrupted reference digest with no duplicate model applications. SQLite preserves local atomicity under the tested failure modes. The run does not establish storage-device fault tolerance or automatic transfer of Flower ServerApp ownership on election.
