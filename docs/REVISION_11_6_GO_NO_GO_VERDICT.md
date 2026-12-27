# Revision 11.6: AI go/no-go verdict

## Verdict: NO-GO for a new recovery AI mechanism now

This is a **research development** decision, not a claim that AI is impossible or that the existing dual-loop implementation does not execute. The best supported application improvement in the frozen studies is the simple, bounded generic contribution relay (Arm I). Witness-specific routing has a real but deliberately targeted success case; its representative incremental checkpoint benefit is small relative to extra modeled traffic. Current records cannot train or validate a causal action selector, and native Flower does not implement the simulator relay path. No new model, alarm rule, native forwarding or experiment was added in this revision. Existing AI remains an experimental baseline.

| Essential condition for AI development | Assessment |
|---|---|
| 1. A remaining meaningful recovery decision | **Partially supported:** multiple alternate routes exist, but Arm I already addresses the major relay/direct gap. No representative >40 ms J/I checkpoint difference was observed. |
| 2. Frequent enough to justify complexity | **Not established:** 69 same-owner matched relay attempts across only five validation seeds; different choices in 36, with no >40 ms checkpoint effect. |
| 3. Causally available predictive observations | **Unproven:** local peer-heard and witness histories are available; no pre-action decision feature/outcome analysis shows they discriminate useful from harmful routes. Future connectivity is unavailable. |
| 4. Valid learning objective | **Conceptually specified, not identifiable here:** incremental checkpoint benefit and action cost relative to Arm I; unchosen-route outcome and hidden acceptance are missing. |
| 5. Independent data for training/evaluation | **No:** five seed blocks, repeated scenario families, targeted selection and no unbiased counterfactual route labels. |
| 6. Fair simple comparator | **Yes:** Arm I, bounded direct retry, fixed alternate K, recent-contact L and same-probe first-positive M. |
| 7. Application gain outweighs cost | **Not established:** J/I validation +1.71 ms mean for +7,346 modeled bytes/trial; targeted gain is not prevalence evidence. |
| 8. Native technical plausibility | **Partial:** Raft telemetry/witnesses exist, but Flower contribution relay, per-route ACK and category traffic measurements do not. |
| 9. Correctness invariants preserved | **Feasible in principle:** any future action must remain outside voting, quorum, term and log matching, and retain duplicate-safe committed receipts. No new action was implemented here. |

## H21–H25

| Hypothesis | Verdict | Evidence boundary |
|---|---|---|
| H21 — meaningful remaining decision | **Inconclusive** | Route choice matters in five constructed `witness_failure` blocks, yet representative I/J had no >40 ms checkpoint difference and Arm I captures the main gain. |
| H22 — causal observability | **Inconclusive** | Existing local witness and peer contact observations could be features, but they do not record unchosen path success or future restoration. |
| H23 — practical opportunity | **Inconclusive** | Constructed stress saved 62.85–129.99 ms; representative validation saved 1.71 ms on average at added traffic. Real prevalence and critical-path cost are unknown. |
| H24 — learning feasibility | **Contradicted for current data** | A possible objective and fair comparator exist, but only five independent validation seed blocks, selected outcomes and no native route labels prevent a valid learning study now. |
| H25 — native feasibility | **Inconclusive** | Native Raft has observations and safe receipt mechanisms; native Flower lacks the action/output boundary needed for route choice. No native forwarding was attempted. |

The stronger simple controls do not rescue an AI case. The passive most-recently-heard selection L was not better than fixed alternate K over 11.4 matched cases (−4.53 ms mean, five-seed interval crossing zero). Freshest positive witness C had +1.48 ms versus first positive M under the same probe gate, again with an interval crossing zero. The conventional I/H validation contrast (+131.08 ms generic relay benefit for +2,002 modeled bytes/trial) supports **generic forwarding**, not an incremental learner. B's timeout extension slowed validation checkpoint completion by 9.30 ms on average and was harmful in nine acted blocks; thus timeout classification is not a proven application-level target.

## Scientific limits and next revision

The best-of-I/J hindsight gains (0.24 ms development, 1.75 ms validation, 12.41 ms targeted) use completed treatment outcomes. They are neither a deployable policy nor a true per-decision upper bound. Different treatments can create different trajectories, and these are modeled bytes/times rather than native Flower payload costs. Five seed blocks do not support broad generalization. No native ML recovery superiority is established, despite demonstrated native learning and encoder installation.

Proceed with **Prompt 11.7: multi-round Flower workload and native recovery validation** using the existing correctness boundaries, rather than training another AI recovery model. First measure genuinely interrupted, duplicated and resumed contributions, committed checkpoints, accuracy and resource costs in the native path. Prompt 11.8 can collect the minimal per-contribution/route observations described in [native feasibility](REVISION_11_6_NATIVE_FEASIBILITY.md) if a route-choice study remains justified. Preserve the reserved final seeds and do not infer a need for native forwarding from this audit alone.
