# Revision 11.4 statistical protocol

The independent unit is a seed; the 24 fault scenarios within one seed share deterministic stream construction and are **not** treated as 24 independent replicates. Five development seeds (57000–57004) are predeclared. Fifty seeds (58000–58049) are reserved untouched for later confirmation. The 11.3 seed population (56000–56005) is not reused. Initial leader and event schedule matching is enforced by the runner for each block.

The practical effect margin was set in the pre-run manifest to **40 ms** mean checkpoint time, with **5000 bytes** as a communication-cost reference. These margins were fixed before observing the new matched output. They are engineering thresholds, not formal noninferiority bounds. A positive paired difference means the candidate's restricted completion duration is shorter. For each comparison, `comparisons.json` reports mean and median difference, improved/tied/degraded counts, P95 difference, worst observed degradation, relative difference, mean byte delta and all raw paired observations.

The 95% interval resamples **seed-block means** 2000 times with NumPy seed 114. With only five independent development blocks, intervals are exploratory and cannot support broad equivalence or a general superiority claim. A confidence interval crossing zero is inconclusive; a small observed mean inside the 40 ms practical margin does not prove equivalence. A failure is retained at the horizon rather than silently excluded. Completion rates and completed-only tail summaries are reported alongside restricted means so censoring remains visible.

Primary contrasts are F–A, G–A, H–A, H–B, K–A, C–A, I–H, J–H, C–E, C–K, C–L, C–M, J–I, D–C and D–I. The relay × timeout interaction, where examined, is `(D − B) − (C − A)` using restricted outcome means within matched blocks; one lowest group mean alone is not interaction evidence. Scenario-conditioned and candidate-diversity analyses are explanatory and do not replace the full predeclared population.

The simulator does not establish native Flower or physical-network effect sizes. Subseed packet streams reduce message-volume coupling but do not remove simulator-model dependence. Follow-up independent seeds remain necessary before publication-strength claims.

## Observed paired differences

The following are mean **improvements** in virtual milliseconds (positive favors the candidate), with five-seed block-bootstrap 95% intervals. All 120 matched blocks completed in every arm.

| Candidate vs control | Mean ms | 95% interval ms | Improved / tied / degraded | Mean byte delta |
|---|---:|---:|---:|---:|
| F PreVote vs A | -24.21 | [-39.78, -6.55] | 23 / 71 / 26 | +5,877 |
| G CheckQuorum vs A | -1.99 | [-5.97, 0.00] | 0 / 119 / 1 | -3,312 |
| H both vs A | -24.21 | [-39.78, -6.55] | 23 / 71 / 26 | +3,196 |
| K ungated generic vs A | +123.38 | [111.03, 135.12] | 55 / 65 / 0 | +1,849 |
| C witness vs A | +128.67 | [116.85, 141.14] | 60 / 60 / 0 | +8,239 |
| I conventional + generic vs H | +160.23 | [156.91, 163.64] | 59 / 61 / 0 | +1,062 |
| J conventional + witness vs H | +165.48 | [164.20, 166.84] | 64 / 56 / 0 | +6,457 |
| C witness vs M matched gate | +1.48 | [-1.08, 4.04] | 19 / 91 / 10 | -273 |
| J witness vs I generic | +5.25 | [2.56, 7.94] | 24 / 84 / 12 | +5,394 |
| D relay + timeout vs I | +0.59 | [-6.70, 8.68] | 42 / 55 / 23 | +7,841 |

The relay × timeout interaction `(B−D)−(A−C)` was **+28.22 ms**, exploratory seed-block interval **[12.45, 40.64] ms**. The timeout-only arm B is slower than A, while D improves on C by 7.94 ms; this interaction does not establish a practical benefit over I. The worst observed F–A degradation was 993.92 ms in persistent partial connectivity, and the worst D–I degradation was 482.55 ms in a no-witness case. The intervals here quantify variation across five development seeds, not across independent network topologies or hardware systems.
