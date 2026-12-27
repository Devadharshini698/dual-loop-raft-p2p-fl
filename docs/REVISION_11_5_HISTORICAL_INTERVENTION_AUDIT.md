# Revision 11.5: historical intervention audit

The authoritative inputs are the preserved 11.3 and 11.4 `matched_verified/raw_trials.jsonl` ledgers. Their SHA-256 hashes and the derived case classifications are in `results/revision11/11_5/historical/`. The 11.3 and 11.4 cohorts differ in scenario composition and number of arms; their means must not be pooled. The earlier interrupted 11.4 ledger is excluded. This is simulator evidence.

Fault-onset-to-checkpoint duration is the elapsed virtual time from scheduled fault onset to the completed application checkpoint. Election recovery measures leadership separately and is not a substitute for application recovery. Contribution readiness is the local `fit` event; acceptance is the leader's pending receipt event. A relay attempt is an actual first-hop forwarding attempt; a timeout extension is an installed witness planner decision. An unnecessary handover is an election outcome under a fault that did not require leader replacement. Communication bytes are serialized simulated messages plus transport accounting, not measured link occupancy. See `run_revision11_3.py`, `run_revision11_4.py`, and `src/baselines/benchmark.py` for event definitions.

We predeclared a **40 ms practical tolerance** for case classification: after a candidate action, >40 ms improvement is beneficial, <−40 ms is harmful, and the rest is neutral. A case without the candidate action is marked not activated. This threshold is an engineering assumption, not a significance test. Extra traffic in a neutral case is recorded separately; it is not proof that every duplicate send was unnecessary because acknowledgements can be uncertain.

| Historical paired contrast | Beneficial | Neutral | Harmful | Not activated | Interpretation |
|---|---:|---:|---:|---:|---|
| 11.3 B timeout vs A direct | 8 | 5 | 5 | 84 | Mixed; bidirectional delays can be harmful |
| 11.3 C witness relay vs A | 41 | 36 | 0 | 25 | Forwarding often helps application delivery |
| 11.3 C witness vs E generic relay | 6 | 71 | 0 | 25 | Small incremental witness-selection effect |
| 11.3 D combined vs C | 11 | 7 | 0 | 84 | Extension affects a narrower subset |
| 11.4 B timeout vs A | 2 | 10 | 13 | 95 | More harmful than beneficial cases |
| 11.4 F PreVote vs A | 14 | 23 | 18 | 65 | Election suppression can delay delivery |
| 11.4 G CheckQuorum vs A | 0 | 15 | 1 | 104 | Little application gain in this cohort |
| 11.4 I generic forwarding vs H direct | 51 | 58 | 0 | 11 | Clear application delivery benefit |
| 11.4 J witness forwarding vs I generic | 5 | 89 | 0 | 26 | Limited incremental gain at extra traffic |

Counts are case-level paired observations within each historical ledger. Historical treatment letters retain their original definitions; F and G are mechanism-isolation controls not rerun as primary arms in 11.5. Exact case rows and other contrasts are in the machine-readable classification files. These classifications describe measured intervention effects, not universal treatment effects.
