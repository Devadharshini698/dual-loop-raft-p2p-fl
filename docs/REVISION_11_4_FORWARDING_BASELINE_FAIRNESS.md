# Forwarding opportunity and selection controls

The frozen 11.3 arm E (`relay_mode="generic"`) was **not** an ungated generic alternative: it required a direct-delivery timeout, a correlated witness query and at least one fresh, boot-matched positive reply, just as C did. It then selected the lexicographically first alternate peer, which could be outside the fresh respondent set. Thus C–E mixes evidence ranking with candidate-population differences; it is retained as a historical reference, not treated as a clean selection-only contrast.

New experimental controls in `benchmark_relay.py`:

| Mode | Direct timeout | Probe gate | Selection | Extra probe traffic |
|---|---|---|---|---|
| `generic_ungated` (K, I) | 80 ms | None | first alternate peer | none |
| `local` (L) | 80 ms | None | most recently heard alternate peer from existing local metadata | none |
| `evidence_matched` (M) | 80 ms | same fresh positive gate as C | first peer **among fresh eligible respondents** | same as C |
| `witness` (C, J) | 80 ms | fresh correlated positive reply | freshest eligible respondent | same as M |
| legacy `generic` (E) | 80 ms | fresh correlated positive reply | first alternate peer, even if not respondent | same as C |

All modes use one first hop at most per contribution, the same 40 ms post-trigger wait, identical payload, two-hop transport, existing direct retries, receipt acknowledgement and duplicate-safe Raft acceptance. Ungated and local modes may act when no witness is reachable; this deliberately changes **eligibility** and saves probe traffic. C versus M is the narrower selection-only comparison. The local control uses existing `peer_heard_map`; it never reads the fault injector or future delivery. A fresh witness reply is an observed report of leader contact, not proof the second hop will succeed. The raw selection ledger records candidates and eligible witness counts; one eligible witness means selection cannot differ.

The 11.4 runner reserves independent seeds 58000–58049 and uses 57000–57004 only. It does not retune any timeout or relay rule after viewing outcomes. All arms use identical incremental replication and receipt code. The scenarios and model releases are keyed by seed and verified through schedule IDs and reference digests.
