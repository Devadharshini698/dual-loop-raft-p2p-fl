# Revision 11.2: label root cause and taxonomy

## Historical 135 disagreements, independently checked

The frozen Prompt 11.1 training artifact contains 304 candidates, 169 agreements and 135 disagreements. Every disagreement has true class 2 (healthy/slow), protocol class 0 (link), three fresh positive witness replies, no direct heartbeat at the suspicion pulse and resolution at the **same timestamp** as suspicion. The precise rule is `ProtocolSelfLabeler.resolve_witnesses`: positive same-boot witness evidence immediately yields `LINK_FAILURE`. The full record of all 135 is [historical_mismatch_timeline.jsonl](../results/revision11/11_2/development-52000-55019-v2/historical_mismatch_timeline.jsonl).

Of those 135, 131 arose under the jitter schedule and four under latency. At the scoring pulse, 33 had an active `LINK_DELAY` injection and 102 had no active fault. Every one later received a direct heartbeat with the **same boot ID**, 100–700 ms after suspicion (82 after 100 ms, 31 after 200 ms, 8 after 300 ms, 7 after 400 ms, 5 after 500 ms, one after 600 ms and one after 700 ms). A delayed earlier packet can still explain a gap when no fault is active at the scoring pulse. The scoring ontology is explicitly based on the fault active at heartbeat send time, not a retrospective causal attribution of every queued packet.

The legacy rule cannot distinguish a slow or delayed direct path from a broken direct path simply because a witness saw the leader. This is a rule–ontology mismatch and an observability limit, not evidence of secret ground-truth access. The full historical rows include fault schedules only in the offline scoring ledger. The deployable labeler never receives those fields.

## Three-class ontology and limitations

Class 0 represents direct link interruption or asymmetric loss in the declared scoring function; class 1 represents injected leader crash; class 2 groups healthy transient gaps, delay, jitter and processing slowdown. Full leader isolation can be observationally equivalent to a crash until recovery or boot change. A positive witness supports leader liveness, but does not prove the observer's direct path failed. An absent witness answer can result from witness disconnection. Reboot with a higher boot ID is direct crash-recovery evidence; a missing heartbeat alone is not.

The declared ground truth remains unchanged for historical compatibility. V2 is explicitly versioned, scored alongside legacy on identical candidates and uses `UNRESOLVED` rather than forcing ambiguous observations into one of the three training classes. The latency scenario remains a known counterexample: both policies label its 120 test gaps as links while the declared truth is healthy/slow. This disagreement is reported, not removed or relabeled.

## Independent development check

The predeclared held-out classification seeds 54000–54029 generated 2,623 identical candidate observations under each policy. Legacy resolved 2,593 (98.86%), with 1,689 correct (65.14% of resolved; 64.39% of all candidates). V2 resolved 1,297 (49.45%), with 1,062 correct (81.88% of resolved; **40.49% of all candidates**). V2 improves conditional label agreement by abstaining heavily, but delivers fewer correct labels per candidate and covers only 23.06% of true link observations. This is not an overall supervision improvement.

Matrix rows are independent truth (link, crash, healthy/slow); columns are protocol label (link, crash, healthy/slow, unresolved):

| Policy | Link truth | Crash truth | Healthy/slow truth |
|---|---|---|---|
| Legacy | [889, 0, 0, 0] | [0, 240, 0, 30] | [904, 0, 560, 0] |
| V2 | [205, 0, 0, 684] | [0, 240, 0, 30] | [235, 0, 617, 612] |

All exact scenario and class counts, resolution delays, confidence reliability bins and the seed population are in `test_label_quality.json` and `test_label_by_seed.json` in the same run directory. Confidence weights are training weights, not calibrated correctness probabilities. The unresolved population must remain in denominators.
