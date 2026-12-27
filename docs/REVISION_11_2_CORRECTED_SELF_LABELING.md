# Revision 11.2: conservative delayed-evidence self-labeler

The original `ProtocolSelfLabeler` remains the default and is reproducible as `label_policy="legacy"`. `ProtocolSelfLabelerV2` is an optional, explicitly named development policy (`delayed-evidence-v2`), selectable in simulator methods and validated `LabConfig`. It uses the existing frozen suspicion vector and label horizon. Neither policy reads the scoring ledger, injected fault type or future events while making a label. Native V2 effectiveness has not been measured by this phase.

## Rule order

1. A direct return with a strictly higher boot ID labels **crash**. This is direct crash-recovery evidence. Its training weight is 1.0, reflecting the protocol's observed incarnation change, not a calibrated probability for every possible crash.
2. Same-boot direct return within 2.5 heartbeat intervals labels **healthy/slow** only when the measured heartbeat delay is between one and 1.5 intervals and local scheduler lag or jitter exceeds the existing mild-slow criteria. Otherwise it is **unresolved**.
3. Same-boot direct return later than 2.5 intervals labels **link** only after at least two temporally distinct witness rounds, each with at least two fresh, matching same-boot positives, no conflicting recorded reply and low local scheduler lag. Otherwise it is **unresolved**. A witness reply alone never commits a link label.
4. No direct return by the horizon remains **unresolved** under the existing confirmation setting, including silence with no reachable witness. A missing heartbeat does not prove crash.

Freshness uses the witness's reported evidence age plus elapsed local time, bounded by two heartbeat intervals. Repeated messages at the same timestamp do not count as multiple rounds. A conflicting reply blocks a confirmation round. The 0.5 weight for both non-boot resolved classes is deliberately equal and conservative; it is an optimization weight, **not** an empirically calibrated probability of correctness. Unresolved records receive no gradient update. The code never modifies Raft voting, majority or log rules.

The online path continues to predict on the suspicion snapshot before delayed labels are released for training (`calibration_training.online`). V2 does not add future measurements to historical features. Regression tests exercise one/two/three witnesses, contradictory/stale evidence, boot change, mild lag, unresolved exclusion, prediction-before-training and legacy compatibility.

## Measured development tradeoff

On identical held-out 2,623 candidates, legacy resolved 2,593, V2 only 1,297. V2's resolved-label agreement rose from 65.14% to 81.88%, while correct labels per candidate fell from 64.39% to 40.49%. V2 abstained on 684/889 link candidates and 612/1,464 healthy/slow candidates. All 30 long-crash candidates in this classification corpus remain unresolved in both policies. The short crash-recovery cases supply the 240 resolved crash labels; these should not be read as evidence of permanent-crash detection.

V2 still made 235 false link labels on healthy/slow test candidates, including 120/120 in the latency scenario. Repeated positive witness evidence plus delayed direct return is therefore insufficient to prove an injected direct-link outage under the current ontology. The rule is safer about initial witness evidence but does not solve causal identification. It is **not** promoted to default.

In the matched recovery cohort, V2 generated zero new online training labels under local and dual treatments. The operational monitor normally conducts one witness round per suspicion, while V2 requires two. Adding another probe would change traffic and timing and was deliberately outside this matched comparison. Pretrained V2 models did make predictions, but this is not evidence of active V2 online adaptation in the recovery trials.
