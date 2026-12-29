# 11.8B.2 | Pre-execution results

Managed Windows preflight exited 1 before any formal launch. No recovery probability or timing estimate exists. Consult the latest timestamped summary after execution.

| Arm | Planned | Attempted | Verified |
|---|---:|---:|---:|
| Healthy N0 |5|0|0|
| Healthy N2 |5|0|0|
| C3 N2 |5|0|0|
| C9 N2 |5|0|0|
| C10 N2 |5|0|0|

Eleven focused batch tests passed. The verifier rechecked C3-4329118b71, C9-71f4eeaa47 and C10-f7b602d64e against smoke-587309f015. These seed-42 development examples each matched all five rounds. Original C3-c3ad3979c8, interrupted C9 and prior smoke failures remain separate.

| Hypothesis | Evidence boundary pending formal execution |
|---|---|
| H36 | Repeated forwarding requires MR schedules. |
| H37 | Retained C3 identity supported in development only. |
| H38 | Relay containment needs independent negative controls. |
| H39 | Prefix agreement alone cannot establish election safety. |
| H40 | C9 and C10 interruption boundaries supported in development. |
| H41 | No duplicate logical application observed in those development audits. |
| H42 | Five C10 delayed confirmations in development. Pending, unknown, rejected and committed outcomes still require separate tests. |
| H43 | Exact seed-42 trajectories in development only. |
| H44 | Combined safety requires CF trials. |

All formal verdicts remain inconclusive. Remaining MR, C, D and CF schedules are separate requirements. No independent-host storage loss or autonomous restart claim.

Report Wilson 95% intervals for verified recoveries divided by attempted fault slots, including incomplete attempts. Report individual failure categories alongside this conservative fraction. Stopping early can censor later seeds. Fixed ordering, shared hardware, paired seeds and at most five runs per arm limit independence and generalization. No superiority inference. Duration summaries use available observations with n, mean, median, range and sample SD for n greater than one. Total includes verification. Resubmission includes training. Failure-to-recovery latency is unavailable without aligned events. Null safety counts indicate unavailable adjudication. Confirmed receipt and matched round counts cover verified trials only.
