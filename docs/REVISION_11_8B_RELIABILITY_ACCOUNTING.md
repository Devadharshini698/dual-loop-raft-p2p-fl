# V2.1 reliability accounting before continuation

| Category | Count | Interpretation |
|---|---:|---|
| Original formal plan | 25 | Fixed, including every unsuccessful outcome |
| Attempted | 7 | Six verified and one timeout |
| Verified | 6 | Three healthy controls and three seed-42 recoveries |
| Runtime infrastructure incidents | 1 | Same event as the timeout |
| Timeouts | 1 | 43-smoke-N2, incomplete after round one |
| Safe rejections | 0 | No independently established rejection in this cohort |
| Confirmed incorrect model applications | 0 | Available evidence only |
| Verified recovery cases | 3 | Of three attempted crash slots and 15 planned |
| Confirmed recovery failures | 0 | No injected recovery in the timeout |
| Missing attempted healthy N2 references | 1 | Seed 43 affects three prospective pairs |
| Unstarted | 18 | Six controls and twelve crashes |

The observed completion fraction is 6/7 attempted. Six of the 25 planned slots currently have a verified result. No final reliability or superiority inference follows. Summaries include individual states, missing final results, matched references, and unavailable values as null. Limit paired total elapsed differences to verified cases with verified healthy N2 of the same seed. There are three such differences now, all sharing the seed-42 control. Even if all remaining trials verify, at most 12 of 15 crash slots can have this paired comparison. Model comparisons instead require verified matched N0. Whole-run elapsed differences include process overhead and are not isolated recovery latency. The new observer can change whole-run timing. Keep execution periods identifiable.

A timeout describes the deadline outcome. Infrastructure failure concerns the execution substrate. A recovery failure requires an observed fault and an unsuccessful recovery attributable to the protocol. A safe rejection requires positive invariant checks on the completed prefix, not simply a nonzero exit. The frozen verifier's rejection classification is provisional for review. Missing proof or a missing trigger is inconclusive. A failed check requires review before assigning a confirmed safety violation. Do not treat unknown outcome flags as evidence of safety. New unsuccessful entries halt the runner. Report confirmed application errors separately following review.

## Cost and current gate

Extrapolating the five seed-42 arm durations to the 18 remaining cases yields about 53.4 minutes before extra checks, observer cost and variability. The submission limits alone sum to 14,400 s (four hours). Process setup, auditing and teardown are additional. Stop at the first new failure.

The initial focused run passed 21 tests. A further reservation-interruption regression brought the focused total to 22 passing in 1.20 seconds. Both complete managed configurations on the preceding 451-test collection exited 1 in pytest_sessionfinish with WinError 5 reading their separate basetemp directories. Each showed 56 E indicators and no F indicators. Neither produced a final summary. No clean warning count can be certified. The final 452-test gate is pending ordinary PowerShell execution. The managed Git wc executable also failed to create a signal pipe. Python inspected 65 src files, maximum 249 lines and maximum function length 44 lines. The wrapper repeats wc and budget checks in ordinary PowerShell. Earlier 430-test qualification does not cover the new tooling.

Machine-readable original status, frozen verification, diagnostic preflight, timeout, reconciliation, plan, provenance and per-command records are under results/revision11/11_8b/continuation_v21b. No formal or diagnostic Flower run was launched in this pass.
