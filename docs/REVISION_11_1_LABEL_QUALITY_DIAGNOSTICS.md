# Revision 11.1 protocol label diagnostics

The existing training seeds 8100–8124 and unchanged labeler generated 304 observations. All 304 resolved; none were unresolved in **this training set**. Ground truth is used only after observation for scoring, never as a deployable feature, labeler input or recovery decision. The three classes are link failure (0), crash (1), healthy/slow (2); matrix rows are independent truth and columns are protocol labels 0, 1, 2, unresolved.

| True class | Label link | Label crash | Label healthy/slow | Unresolved | Support | Recall |
|---|---:|---:|---:|---:|---:|---:|
| Link | 62 | 0 | 0 | 0 | 62 | 1.000 |
| Crash | 0 | 20 | 0 | 0 | 20 | 1.000 |
| Healthy/slow | 135 | 0 | 87 | 0 | 222 | 0.392 |

Label precision is 0.315 for link, 1.000 for crash and 1.000 for healthy/slow. Agreement is **169/304 = 55.59%**; 135/304 = 44.41% disagree with the project's declared scoring taxonomy. The label-confidence median is 0.712 (minimum 0.712, 95th percentile 1.0). This confidence is a heuristic training weight, not an empirically calibrated probability of label correctness. Of the 135 disagreements, 131 came from the jitter scenario and four from latency.

## Code-level cause and taxonomy caveat

`ProtocolSelfLabeler.resolve_witnesses()` maps sufficiently fresh, same-boot positive witness evidence to `LINK_FAILURE` without considering whether the direct path was merely delayed by benign jitter. `observe_direct()` also defaults to link when a same-boot heartbeat returns later than the narrow healthy/slow condition. In contrast, `gap_diagnostics.independent_state()` maps `LINK_DELAY` and no active hard link-drop to `HEALTHY_SLOW`. The mismatch is thus reproducible from the declared taxonomy and rule, not proven evidence that the simulation secretly leaked labels. A positive witness establishes that the target was reachable to a witness; it does not identify the observer-to-target cause uniquely.

Representative preserved rows in `label_quality.json` include seed 8101 jitter gaps at 4490, 4790, 5190 and 5590 ms: 3/3 witnesses reported the leader alive, the observer had no direct heartbeat, the labeler emitted link with weight 0.712, and independent truth was healthy/slow. One gap lay under a `LINK_DELAY` interval and another had no active fault at the scoring pulse. The full raw 304 observations, including features and protocol evidence, are retained in `training_observations.json`.

Do not interpret the 100% crash recall in this **resolved training set** as reliable held-out crash detection. Other frozen diagnostics contain unresolved/abstained crashes, and this prompt did not retrain or tune the classifier. Temporary delay versus link-failure taxonomy needs explicit review in Prompt 11.2 before proposing a label-rule change.
