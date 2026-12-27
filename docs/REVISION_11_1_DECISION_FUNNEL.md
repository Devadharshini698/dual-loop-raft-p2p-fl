# Revision 11.1 decision funnel

Each `Trial.funnel` row starts at heartbeat suspicion and records a correlated witness query, reply count, fresh-positive count, minimum and agreement gates, model readiness, prediction, class-specific threshold, entropy, planner result, requested timer, actual Raft timer installation, supersession by direct contact and final workload status. `decisions` and the historical cumulative `online_updates` fields remain available. An ML prediction alone is **not** counted as an intervention.

The stage counts are **non-nested**: for example, a high crash score on an evidence-ineligible gap can pass a threshold but cannot authorize a link extension. `summary.json` supplies denominators (`suspicions`, `queried`, `predicted`) and rejection-reason histograms. Simulation has no native model-freshness clock; the new native status reports freshness separately. `expired_decision` means the correlated term/leader/contact/probe context changed before the scheduled decision.

For backward compatibility, `decisions.abstention_rate` retains its old arithmetic meaning, **one minus installed actions divided by decision observations**. It is a non-intervention rate, not calibrated selective-model abstention. The current code emits an explicit `non_intervention_rate` alias on rerun; the frozen development `summary.json` predates that naming-only alias. Use the explicit funnel rejection reasons and prediction denominator for ML abstention analysis.

| Gate or outcome, across 70 trials per treatment | Witness-2 agreement | Matched local ML | Matched dual ML |
|---|---:|---:|---:|
| Suspicion rows | 160 | 157 | 157 |
| Queries initiated | 160 | 157 | 157 |
| Minimum + agreement passed | 32 | 31 | 31 |
| Predictions generated | N/A | 151 | 151 |
| Model ready among suspicion rows | N/A | 151 | 151 |
| Link action threshold passed | N/A | 0 | 0 |
| Planner approved link extension | N/A | 0 | 0 |
| Timer requested and installed | 32 | 0 | 0 |
| Installed timer later superseded by contact | 32 | 0 | 0 |

Among the 31 ML evidence-eligible decisions, local link probabilities ranged 0.367–0.528 (median 0.415); dual ranged 0.428–0.543 (median 0.448). Thus none met the predeclared 0.60 link threshold. The dual eligible-decision entropy ranged 0.779–0.968, above the 0.75 limit. The local eligible predictions produced 28 below-threshold and three high-entropy fallbacks; the dual produced 31 high-entropy fallbacks. Another 120 ML suspicion rows had ambiguous silence, and six scheduled decisions expired, per treatment. High crash scores on some evidence-ineligible rows did not install an intervention.

Election attempts are separate from completed leader handovers and from checkpoint completion. Standard/local/dual each had 121 attempts before and seven after workload completion; witness policies had 71 before and ten after. An attempt after completion cannot have caused that round's checkpoint delay. The new per-trial timeline includes fault onset, first suspicion, first evidence-eligible decision, first planner approval, first installed timer, fit/submit/receipt/commit/aggregation/checkpoint events, completed-before-intervention flags and simulation horizon. A missing checkpoint or inapplicable interval is `null`, not zero or a negative latency.

All 420 development rows completed exactly with no duplicate application. The simulation cannot establish native Flower worker recovery, process durability or physical deployment behavior.
