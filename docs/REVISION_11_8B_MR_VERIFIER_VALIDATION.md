# Verifier validation · prequalification only

The base commit is deba541f72bccbc3130f5942c16fa45a6e8afd5c on revision11/prompt-11-8b. The commit alone cannot reproduce the uncommitted research tree. Retain the manifests and source ZIPs. Paths below are relative to the publication checkout.

## Source boundary

The V2.1 archive SHA-256 is 127182f3474fd357d8c64cc70fa9854ca8d7e1f37a12439d2cd71a6b27a4ff86. Its manifest SHA-256 is b7b7541fc0b3088ec7427a8b50c97c166862489b3a9aea9b030a54c66ba1c4e8. The MR execution copy in work/mr3 selects 227 runtime and configuration files. The guarded overlay is reproducible from these inputs. The exact unified difference is results/revision11/11_8b/mr3a/overlay.diff. Only these optional application files differ from the selected parent bytes.

| File | Change |
|---|---|
| client_app.py | Observe fit entry, training partition and trained model hashes, status, replay, route configuration and evaluated split/count/accuracy. |
| server_app.py | Record actual dispatch after the predecessor guard. Move the existing rejection return into a helper recording the reason, selected count and failure count. |
| native_delivery.py | Bind direct and alternate attempts and socket exception types to the token. |
| contribution_transport.py | Journal relay ingress and successful sends. Pass the original request to reply instrumentation for correlation. |

No recovery decision, Raft rule, frame content, deadline or model parameter was changed. Synchronous evidence writes may affect timing. The new mr3a package runs outside src. It reuses V2.1B job control, normalized archive validation and the independent SQLite and Raft reconstruction utilities. The PowerShell entry point uses the existing strict configuration unchanged.

## Independent acceptance

1. Check source, CLI and cluster identity, expected progression, process records, submission PIDs and exits, worker errors, journal sequence/provenance, unavailable status reads and job drain. The observer for injected exit 86 remains present. No such exit is expected here. Process totals and job emptiness cannot certify every short-lived subprocess exit individually.
2. Require five fit beginnings and views for each actual dispatch. Bind voter, client, session, round, base, dataset hash, 90 samples and recomputed tensor digest. Compare the real refusal configuration against the plan at every reached round. Reject extra fits, wrong restored offsets, conflicting status or absent observations.
3. Rebuild the full body and transport token. Verify exact framed bytes and sender PID for each leg, separate contribution IDs on receipt traffic, and ordered receiver validation and collection. Retain the launcher PID separately. In the existing 42-C3-N2 record the launcher was 38216 and relay console PID 33944. MR requires matching relay worker ingress, egress frame, console acknowledgement and authority receipt distinct from the producer and authority. A launcher PID alone is insufficient.
4. Independently verify all five final committed prefixes, one matching log position per manifest, staged payload equality, ordered membership, distinct IDs, numerical FedAvg, zero-base continuity, SQLite integrity, digest of every reconstructed checkpoint and exact latest arrays. Require equality to MR0 through every completed round. A prefix agreement check is weaker than observing a live quorum certificate.
5. Reconcile the actual per-client retained tensors to durable completed receipts and committed events after checkpoint. MR8 must distinguish the rejected round-three fit from the second submission replay and exclude any evaluation of the stopped first submission from final accuracy. Only the true final test after checkpoint ten qualifies.
6. A noncompletion requires the declared first refusal, exact missing clients, partial collection, insufficient_consistent_clients, no fit failure, no unauthorized stage, authorization or checkpoint, all five pending rows at the rejected round, no subsequent fit and preserved prefix. The generic study controller raises “RuntimeError: incomplete durable trajectory” and the launcher records “RuntimeError('incomplete execution')”. Both exits must be 1 with successful submission exit. These messages alone are insufficient. Timeout, malformed evidence, failed seal and unmatched outcomes stop further slots.

## Tests and outstanding gates

Managed check managed-dcd5856d.json records commands, selected sources, outputs and hashes. New strict controls passed 33/33 in 0.44 s. Related delivery, multi-round, status, archive and orchestration controls passed 119/119 in 17.05 s. No warning was reported. A real local TCP receipt exchange was tested without launching native training. Negative controls cover route substitution, missing evidence, stale context, wrong client/session/base/round, duplicate delivery/application, unauthorized progression, refusal versus timeout, incompatible restart, missing exit, orphan, byte tampering, snapshot changes and interrupted slot reuse. A deferred-evaluation test separates early test observations from the true final checkpoint.

Both standard and strict collection exited 0 with the same ordered 503 test IDs (1.96 s and 1.87 s). These are collection checks only. Python counted 65 core modules in each tree, maximum 249 lines and maximum function length 44. The seven mr3a files have maxima 246 and 33. Optional Flower functions peak at 44. The inherited optional server module is outside the src module limit.

Git wc failed to create its signal pipe with Win32 error 5 in the managed session. The previously observed managed Windows temporary-directory permission denial prevents qualifying the worker environment here. Ordinary Windows PowerShell must complete literal wc, both full suites and the native preflight. No global warnings were suppressed and no earlier test assertion changed. No MR development or formal result is implied. See [reproduction](REVISION_11_8B_MR_REPRODUCTION.md).
