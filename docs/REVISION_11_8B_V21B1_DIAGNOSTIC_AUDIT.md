# 11.8B.2B.1 | Seed 43 diagnostic audit

Session 8db2faa7e44c4137842e96f5c3ad2406, attempt ba2099d07f574f2c81d28a5faa5e09fb, smoke-bd8bf00b49 and loopback-39774589. The diagnostic remains failed_verification (wrapper exit 1). Native execution and frozen verification passed. Original sealing failed. Retrospective sealing is separately identified and cannot satisfy a prospective diagnostic gate.

## Evidence

The original ordinary Windows logs show 22 focused, 452 standard and 452 strict tests passing. The experiment used standard Raft and N2, five voters and clients, both seeds 43. The child exited 0. Inspection checked all 106 original raw checksums. The frozen verifier ran on disposable copies with the original database WALs and the same seed's verified N0 reference. All verifier fields except the path-dependent index were identical. All five committed prefixes agreed on positions 0 through 4 in term 1. All rounds had five contributors with 90 examples each. Membership, payloads, bases, arrays and checkpoint digests matched N0. All 25 unique contributions had committed client receipts with one match each. Both final parameter errors were zero.

Final checkpoint SHA-256 54156a938ee4aa0d900989ea3000f922b79d6eef0cb80aa171170dc009d6ea9e.

No WinError 10038 or Flower exit 800 appeared. Each SuperNode logged five training receipts and five sends. The copied Flower database passed integrity_check, had one completed ServerApp task and no outstanding instructions. Empty message queues alone cannot prove delivery. The durable journals and recovered model trajectory provide independent checks.

The observer sampled 208 distinct PIDs including 51 ClientApp launcher PIDs and ServerApp launcher 21368. These are sampled process identities, not counts of training updates. At 2026-12-28T14:52:02.054778Z the job had no active members. At follow-up the only queryable sampled PID, 4364, had changed from python.exe (creation FILETIME 134429430849554464) to conhost.exe (134429433967740944). All 14 loopback bind probes succeeded, including the recorded ephemeral refusal port. No surviving owned process was identified. The CLI exited 0. Five voters, five SuperNodes, SuperLink and relay recorded exit 1 consistent with controller cleanup. The observer establishes group termination, not individual graceful termination or every child exit code. The absence of a recurrence in one diagnostic does not establish a permanent fix.

## Defect and correction

The absolute diagnostic slot supplied absolute event paths while the launcher resolved native and controller directories relative to work/ev21. The old index applied relative_to(Path('.')) directly. The old traceback and independent disposable reproduction are retained. No prior native or verifier exception was found.

Reviewed the index callers in archive.audit, runner.inputs, snapshot and terminal verification. The corrected path checks bind evidence to the intended root, enforce regular file presence and reject traversal, escaped roots, junctions, links and normalized duplicates. Sealing requires the verifier inventory as well as launcher, start and ownership records. Readback checks the ZIP hash, exact member names/count, individual content and live source files. A partial ZIP is validated before exclusive publication by hard link on the same volume. A filesystem without hard-link support fails closed. An original execution exception retains precedence if sealing also fails.

The original amendment and all its source inputs were preserved in parent.zip. The revised runner only permits the exact reviewed attempt-1 exception and requires a new verified attempt 2 for prospective qualification. The diagnostic counter remains at one. Under results/revision11/11_8b/continuation_v21b/v21b1, before.json pins the 164 original files including session logs, native files and original failure. The separate attempt-1-retrospective.zip matches that inventory. retrospective.json identifies the seal-time source. The subsequent nested-working-directory check was corrected and independently rerun against the same archive. The earlier archive module is retained as seal-time-archive.py.txt. Keep raw databases, local paths and worker logs private.

## Qualification

The final focused suite passed 40 tests. Both full configurations collected 470 tests, with execution pending in ordinary PowerShell. There were 65 src modules with maxima of 249 lines and 44 lines per function. All 906 earlier pinned files and the three original prefix reconciliations checked out. The formal denominator remains 25 with six verified, one timeout and 18 unstarted. The diagnostic cannot replace the failed formal reference.

From work/github-publication run .\run_v21b.ps1 verify and inspect the exit code before .\run_v21b.ps1 diagnostic. Do not launch formal work. The new revision manifest has SHA-256 75a822b45152138914e81086dc738e136bfb6c0d999d20af3f0d70270dc2d3f2.
