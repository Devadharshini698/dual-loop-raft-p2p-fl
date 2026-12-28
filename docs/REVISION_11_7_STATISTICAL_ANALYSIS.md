# Revision 11.7: paired statistical interpretation

The **session** is the paired unit. Each of six independent representative seed blocks contains twelve related scenario cases, so a round or case is not treated as an independent seed. The [analysis](../results/revision11/11_7/representative/analysis_corrected.json) reports individual paired case observations, seed means, 4,000 seeded bootstrap resamples of those six seed means, and leave-one-seed-out means. The intervals describe uncertainty under the predeclared synthetic seed/scenario mixture; they are not physical-network confidence bounds. All 432 sessions completed, so no censoring adjustment changed the primary result. The runner retains failures and uses a restricted horizon if an incomplete pair occurs in later reproduction.

| Paired contrast, candidate minus control benefit | Mean session benefit | Median paired benefit | Seed-block 95% interval | >40 ms improved / neutral / >40 ms degraded | Worst observed degradation |
|---|---:|---:|---:|---:|---:|
| I versus H, primary | +114.54 ms | 0 ms | [97.36, 131.72] ms | 24 / 48 / 0 | 0 ms |
| E versus A | +123.14 ms | 0 ms | [102.15, 142.16] ms | 24 / 48 / 0 | 0 ms |
| J versus I | +0.57 ms | 0 ms | [−5.59, 5.12] ms | 3 / 68 / 1 | 161.78 ms |
| I versus E, different consensus settings | −17.19 ms | 0 ms | [−31.83, 1.62] ms | 8 / 50 / 14 | 359.39 ms |
| D versus I, combined policy change | +14.44 ms | 0 ms | [−4.36, 29.71] ms | 15 / 47 / 10 | 316.14 ms |

I/H seed means were **112.12, 120.14, 126.28, 99.57, 80.38 and 148.75 ms** for seeds 63000–63005. Their leave-one-seed-out means ranged **107.70–121.37 ms**. J/I seed means ranged **−13.48 to +6.93 ms**; its leave-one-seed-out means ranged **−0.71 to +3.38 ms**. The predeclared 100 ms worst-degradation alarm was exceeded by J/I in one case and by D/I in multiple cases; this does not invalidate the experiment and is not hidden by its average.

The observed session P95 was **2,447.92 ms H** and **2,206.59 ms I**, a descriptive quantile difference of 241.33 ms. It is not a paired P95 effect or a confidence interval. Mean round durations were **292.90 ms H** and **269.99 ms I**; round-level observations are descriptive only. The ten-round and targeted studies each used only two seed blocks; their bootstrap intervals are exploratory and are reported separately, without pooling their constructed scenario frequencies into the representative estimate.

Practical interpretation is conditional on the chosen mixture. Half or more of representative scenarios were unaffected by forwarding; the mean is carried by blocked client-to-leader paths. Real deployment frequencies, congestion, CPU and native Flower transport costs remain unknown. A favorable interval under this model cannot establish broad production superiority.
