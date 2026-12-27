# Revision 11.5: statistical analysis

The independent resampling unit is the seed block: each of five seeds contributes a mean across its 17 representative scenarios. The paired bootstrap resamples these five seed means 2,000 times using a fixed analysis RNG. Intervals are exploratory 95% percentile intervals with only **five independent seed blocks**; scenario observations within a block are not 85 independent random draws. They do not account for uncertainty in scenario prevalence, simulated network fidelity or hardware. The targeted nine-case stress cohort uses the same five development seeds and is never added to representative intervals.

| Representative paired contrast | Development mean benefit [95% CI], ms | Validation mean benefit [95% CI], ms | Validation median paired benefit | Validation worst candidate degradation |
|---|---:|---:|---:|---:|
| I generic vs H direct | 131.32 [125.08, 142.18] | 131.08 [118.47, 146.89] | 7.59 ms | 0 ms |
| J witness vs I generic | −0.84 [−2.21, 0.18] | 1.71 [0.13, 3.46] | 0 ms | 3.40 ms |
| D combined vs C witness relay | 75.40 [22.97, 127.84] | 12.71 [0, 32.65] | 0 ms | 0 ms |

All completion rates were 85/85 per arm in both representative populations. No censored trial entered these means. The runner nonetheless predefines restricted time for incomplete trials and records incomplete status explicitly for future runs. Group P95 and maximum are in `summary.json`; `p95_difference_ms` in `comparisons.json` is the 95th percentile of **paired benefits**, not the difference of group P95s. Do not interchange them.

At the predeclared 40 ms practical margin, validation J versus I had 0 beneficial, 59 neutral, 0 harmful and 26 not-activated blocks; all 59 acted-neutral blocks added bytes. I versus H had 39 beneficial, 30 neutral, 0 harmful and 16 not-activated. Across the targeted stress cohort J versus I had 5 beneficial, 25 neutral and 15 not-activated cases. Sensitivity to 20 or 80 ms still leaves the representative average J advantage far below the respective practical threshold, whereas I's approximately 131 ms benefit versus H exceeds them. A stricter topology-specific worst-case limit can favor J despite representative overhead. These are engineering margins, not equivalence or non-inferiority proofs.
