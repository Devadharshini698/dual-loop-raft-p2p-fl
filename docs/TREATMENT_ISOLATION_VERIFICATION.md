# Native treatment isolation verification (Prompt 9.8D)

## Why this correction was necessary

The preserved 9.8C development pilot reported two trained healthy/slow labels in its `standard` fault arm. Its learner was scheduled and its telemetry callbacks remained active even though no ML timer was applied. That run remains valid evidence of Raft–Flower recovery, but its CPU and traffic cannot represent a pure standard-Raft deployment cost. The 9.8C raw traces and numbers were not changed.

## Minimal changes and checks

`PhysicalLearningLoop.start()` now does not schedule learning ticks for `recovery_policy=standard`; `PhysicalNodeRuntime` does not attach network telemetry callbacks or a protocol-learning observer for that policy. A protocol label trains the local classifier only for `recovery_policy=ml`. The witness policy uses the existing positive-witness 375 ms bound through a rule-only branch, without running classifier inference or training. Local ML disables encoder exchange; full dual-loop retains committed encoder exchange. Election, vote, term, quorum and log code were not altered.

Four focused tests in `tests/unit/test_native_policy_isolation.py` cover standard scheduling and callbacks, witness-only inference exclusion, and local versus shared encoder controls. The standalone UDP pilot used the same development peer seed 42 and a predeclared 300 ms directional full drop; `run_native_udp_intervention_pilot.py` rejected a trial without observed `emulated_drop` events and verified final committed-prefix equality.

| Arm | Scheduled learning warm-up | Trained labels in new UDP trial | Native ML inference during directed window | Committed encoder installs | Isolation result |
| --- | ---: | ---: | --- | ---: | --- |
| Standard | 0 cycles | 0 | No learning prediction logged | 0 | Observed as intended |
| Witness | 0 cycles | 0 | Rule-only `prediction=null` | 0 | Observed as intended |
| Local ML | 60 cycles | 142 | Yes, locally trained model | 0 | Observed as intended |
| Full dual-loop | 60 cycles | 123 | Yes, learned shared encoder with local head | 100 | Observed as intended |

The local and dual arms had equal **scheduled** warm-up budgets, but different actual event populations and resolved-label counts. Standard and witness retained the same fault-control adapter for the directed-loss trial. Standard still constructs a learning object and writes learning/status metadata, and the runtime still logs election events through that object. Therefore this is a verified absence of avoidable training and encoder exchange, **not** a CPU comparison against an implementation with all learning code removed. Sampled CPU and UDP totals cover unequal wall-clock run lengths and cannot isolate per-decision overhead. A shadow-learning intervention-only comparison was not implemented; its costs must not be conflated with deployment costs.

The older 9.8C standard run remains contaminated for deployment-cost comparison. The new isolated UDP trial did not run Flower, so it does not retroactively repair 9.8C's combined-trial resource comparison. New matched Flower measurements would need to pass their healthy gate before a deployment-cost claim.

**Verdict:** treatment configuration and passive-training isolation **VERIFIED in focused tests and the 9.8D UDP pilot**; end-to-end Flower resource comparison **NOT VERIFIED**.
