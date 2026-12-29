# How to verify the 11.8B closure without launching a trial

The ZIP is a portable **derived evidence package**. It contains the measurements, event streams, decoded-evidence inputs, reconstructed trajectories, compact ledger extracts, original input fingerprints, audit scripts and publication tables. It excludes raw worktrees, virtual environments, unredacted path-bearing logs, executable dependencies and working SQLite databases. Preserve those archives separately for an original-source audit.

## 1. Verify the export

Extract the ZIP into a fresh directory. From the directory containing this guide, use an environment with Python 3.12.10 and NumPy 2.5.4 for the byte-identical NumPy archive comparison. The supplied script uses only Python and NumPy. Do not pass Python optimization flags.

```powershell
python -B .\verify.py
Write-Host "Verification exit $LASTEXITCODE"
```

On Linux the equivalent command is `python3 -B verify.py`. To check the files without loading NumPy, use `sha256sum -c SHA256SUMS` on a system with GNU coreutils. The manifest covers every exported file except itself. The outer ZIP digest is supplied separately. Check it before extraction.

The verifier checks file digests, attempt uniqueness, event hashes, all final prefix hashes, logical membership and payload hashes, model trajectories, ordered authorization, final receipt claims, observed worker exits, quorum evidence and frame counts. It compares the sixteen forwarded deliveries to the same logical direct contributions in MR1-N1. It does not train a model or start processes on a network.

Expected last lines on the pinned installation

```text
R 25 slots, 121 checkpoints, 480 reconciled
M 17 slots, 110 checkpoints, 500 reconciled
X 28 slots, 136 checkpoints, 680 reconciled
Exported evidence checks passed. No native experiment executed.
```

## 2. Original evidence and provenance

The repository branch is `revision11/prompt-11-8b`. The observed Git HEAD is `deba541f72bccbc3130f5942c16fa45a6e8afd5c`. The working directory contains later uncommitted research artifacts. A checkout of the Git commit alone cannot reproduce the work. Frozen file lists and per-run seals identify the study version. Nothing was committed or pushed by this review.

| Input | SHA-256 |
|---|---|
| Combined original JSON | `de2f97dbae5db17328ccc7ddb47ce7b270451b91b0a308cf717dbf42815faf7b` |
| Extended frozen source | `46c8370b9331070bf16ed0a58b56d9d173ad69c867e3f1bf4091ad2ddd784175` |
| Amended development qualification | `9bbaa0075d2f1af8f7d3fec81aa00a6a607499dbb142c0178ccc9e591cc10657` |
| F1 summary | `ed187c4d0ab7edac39e77cf50774e4f7f6627f7beba385e0885bdbf4f3f540ac` |
| MR33-F2 release | `caa148ab1b88f44158ba63fd57aed2d44f83ef1e28399d211ede26673b158ebc` |

Run the following read-only file check at the original repository root. The path-redacted copy in the package intentionally has a different file hash.

```powershell
$p = 'work/x33/batch/formal-f2-summary-fae9e24df45a42219c849fae9b8d2454.json'
$h = (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLowerInvariant()
if ($h -ne 'de2f97dbae5db17328ccc7ddb47ce7b270451b91b0a308cf717dbf42815faf7b') { throw 'Combined evidence mismatch' }
```

| Cohort | Original locations within the research checkout | Original verification scope |
|---|---|---|
| R | `work/ev21`, `results/revision11/11_8b/closure_v21c` | First seven V2.1 records under the prior archive and progress seals. Next 18 B.1 snapshot archives, 2,108 file entries. |
| M | `work/mr3`, `results/revision11/11_8b/mr33` | Three linked ledgers and 17 snapshots, 2,905 entries. Original tables regenerated and compared. |
| X | `work/x33/batch`, `results/revision11/11_8b/mr33_f2` | Original 17, D10 reassessment and 11 later outcomes. 28 snapshots, 3,660 entries. C14 and D7 have distinct checks for one attempt. |

Three original V2.1 SuperNode logs carry a later normal SuperExec shutdown line. The earlier bytes matched the frozen hash through the original length. The suffix was checked independently for 42-smoke-N2, 42-C9-N2 and 42-C10-N2. See `data/historical_seals.json`. This exception does not authorize ignoring other differences. For later submissions, snapshot checks cover the files selected by the original freeze. Extracted application directories and transient SQLite shared memory are outside some archive scopes.

The archived F2 gate session `386176925c98418ca1999a888fb00052` recorded 93 focused tests, 568 standard tests in 67.06 s and 568 strict tests in 69.16 s, all with exit 0. C12, formal and F2 supplements recorded 32, 34 and 44 tests each in both modes. The recorded logs show no warnings. `data/regression_log_index.json` retains their file hashes and result lines. Core limits were rechecked over 65 source modules with maxima of 249 module lines and 44 function lines. This closure did not rerun regression suites or alter the prior benchmark gate.

## 3. Optional original-archive audit

This requires access to the original timestamped worktrees, historical ledgers, per-run files and pinned environment, including the original evidence-verifier modules. The export-only verifier above is sufficient to reconstruct the distributed model from the supplied tensors. Raw database, operating-system process and archive custody checks still require the originals.

Copy the included `tools` directory to a fresh scratch location outside the research tree. Run the following from the original research checkout in its authorized environment, substituting the fresh scratch path. The source-based replay creates exclusive index files and disposable evidence copies under scratch. Reusing a scratch directory fails closed. The three modes only verify saved records.

```powershell
$py = (Get-Command python).Source
$scratch = 'D:\fresh-audit-copy\tools'
foreach ($group in 'x','m','r') {
    & $py -B "$scratch\seals.py" $group
    if ($LASTEXITCODE -ne 0) { throw "Evidence failed for $group" }
}
& $py -B "$scratch\extract.py" "$scratch\new-export"
if ($LASTEXITCODE -ne 0) { throw 'Independent reconstruction failed' }
& $py -B "$scratch\addenda.py" "$scratch\new-export"
if ($LASTEXITCODE -ne 0) { throw 'Tables failed' }
```

The separate original audit used two paths. It replayed the archived verifiers against actual retained files, then computed membership, hashes, numerical aggregates, acknowledgement joins and counters independently. It reused the existing read-only SQLite, voter-state and receipt readers. The portable verifier implements an additional reconstruction using only the exported records. This is an independent evidence check in the same project, with some shared parsers and instrumentation. It is not an independent laboratory replication.

## 4. Data dictionary and reconstruction

* `FINAL_RESULTS.csv` and `FINAL_RESULTS.json` have one row per unique formal reservation. Use `id` to join files. Original state, assessed outcome, controller exit and training completion are separate. Empty fields and JSON null denote unmeasured or inapplicable values. R means five-round recovery, M ten-round delivery and X extended testing. All 28 X trials use N2 at seed 42.
* `data/sources.json` fingerprints the original summary, prior audit inputs and 70 result files. `provenance.csv` links run evidence to result, controller, database, source map, event and available archive digests. `sessions.json` retains original reasons with the machine root removed and observed termination records. `release.json` and `combined_redacted.json.gz` retain the final release identities and a canonical, path-redacted summary.
* `data/events.json.gz` contains 21,772 native application events grouped by trial. Per-boot sequence orders ties. Nanoseconds are recorded clock units, not a promise of nanosecond resolution. `proofs.json` contains the boundary observations and rechecks. `extended_plan.json` contains the original extended requirements. `control_crosscheck.json` identifies the extra, excluded development comparison.
* `data/prefix.json.gz` stores one verified common committed prefix per trial. `prefixes.csv` lists all five peer-state file hashes and canonical prefix hashes for every trial. `rounds.csv` gives one completed row per checkpoint. Each index@term pair is physical, with multiple identical positions separated by a vertical bar.
* `data/members.csv` includes committed and pending identities. Filter on state before counting memberships. `client_records.json.gz` and `receipts.csv` preserve the retained client facts, normalized hashes and source byte digests. `tensors.json` stores synthetic payloads once per distinct payload digest, including pending data. Byte identity is reused across matched trials.
* `data/frames.csv` covers 4,926 completed frame sends with size and role. `delivery_cost.csv` contains M's per-attempt components. `refusals.csv` retains successes and failures. `leadership.csv` uses supervisor-observed termination followed by the election and target checkpoint events. `tables` contains seven quantitative extracts. `figures` contains the five scalable originals also in `FINAL_FIGURES.pdf`.

Start with zero parameters of shapes (6,3) and (3,). Use the healthy session, logical round, preceding model hash and client to bind identity. Verify the little-endian sample count and parameter hash before averaging the five ordered updates. Serialize weights and bias in the original NumPy format. Match the stored SHA-256, aggregate digest, ordered confirmation and predecessor chain. The reference is the same-seed N0 run in R, MR0-N0 in M and the seed-42 N0 prefix in X. JSON digest comparisons use sorted keys and compact separators. A recovered journal requires each corresponding client receipt. A pending entry must have none.

## 5. Historical review trail

Retain the original research directories and the following documentation alongside any later repository release.

* `docs/REVISION_11_8B_EXPERIMENTAL_PROTOCOL.md`, `docs/REVISION_11_8B_FORMAL_FINAL_AUDIT.md` and `docs/REVISION_11_8B_FORMAL_STATISTICAL_RESULTS.md`
* `docs/REVISION_11_8B_MR_PROTOCOL.md`, `docs/mr33/REVISION_11_8B_MR_FINAL_AUDIT.md` and `docs/mr33/REVISION_11_8B_MR_HYPOTHESIS_VERDICTS.md`
* `docs/mr33/REVISION_11_8B_C12_REASSESSMENT.md`, `docs/mr33/D10_FORMAL_FAILURE_AND_CONTINUATION.md` and `docs/mr33/FORMAL_EXECUTION_REVIEW.md`

The earlier handoffs describe their own cutoffs. Use this closure for current counts. No benchmark, native execution, regression run, source modification, commit or push was part of the closure.
