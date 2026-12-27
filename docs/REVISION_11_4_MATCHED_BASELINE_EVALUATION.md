# Revision 11.4 matched simulator evaluation

The primary comparison has ten arms, A–J; K–M are targeted forwarding controls. A–E are the unchanged 11.3 definitions. Every arm uses the same five-peer incremental Raft, client updates, checkpoint code, base link profiles, seed, fault interval and release schedule within a seed–scenario block. Optional consensus variants are enabled at virtual 650 ms **after** the common healthy initial election. Outcomes are measured from fault start at 900 ms to a 2200 ms horizon.

| Arm | Consensus | Timeout policy | Contribution delivery |
|---|---|---|---|
| A | standard | standard | direct |
| B | standard | witness extension | direct |
| C | standard | standard | witness relay |
| D | standard | witness extension | witness relay |
| E | standard | standard | legacy evidence-gated generic relay |
| F | PreVote | standard | direct |
| G | CheckQuorum | standard | direct |
| H | PreVote + CheckQuorum | standard | direct |
| I | PreVote + CheckQuorum | standard | ungated generic relay |
| J | PreVote + CheckQuorum | standard | witness relay |
| K | standard | standard | ungated generic relay |
| L | standard | standard | locally informed relay |
| M | standard | standard | evidence-gate matched relay |

The 24 cases are the unchanged 17 relay scenarios plus slow client preparation, individual follower isolation, temporary 75% directional packet loss, persistent client–leader partial connectivity, one reachable witness, no reachable witness and temporary leader majority loss followed by restoration. They include both early and late releases and genuine leader crashes. `revision11_4_scenarios.py` declares the additions. `manifest.json` records the complete matrix and disjoint seed populations before trial execution. No hidden fault label or future success is read by any policy; only `Trial.truth` and post-run scoring may consult injected faults.

Fault schedules target the **same initial leader selected at 650 ms** in each matched block and remain fixed after a later handover. They do not dynamically retarget whichever node becomes leader. This separates policy effects from fault retargeting, though it also limits conclusions about adaptive attackers or mobile topology.

**Outcome definitions.** A trial is complete only if the checkpoint exists with the exact same model digest as the uninterrupted reference. Incomplete and errored trials remain in the ledger. Completed-only durations, median, P95 and maximum are descriptive; paired time comparisons use a predeclared restricted duration of 2200 ms for an incomplete trial, not an invented completion time. Communication comes from transmitted serialized-message byte accounting. Election and handover counts are protocol events; they are not assumed to equal contribution-delivery success. Quorum and commit safety are checked separately.

## Observed matched development cohort

The completed runner returned exit code 0 for **1560/1560 trials** (120 per arm); all 1560 had an exact reference-model digest, consistent committed prefixes and zero duplicate model applications. No failure was excluded. The synthetic application accuracy was the same **0.9987** mean in every arm, so there is no accuracy advantage to attribute to a recovery policy. Times are virtual simulator milliseconds; traffic is mean transmitted serialized bytes per trial.

| Arm | Mean checkpoint ms | Mean round ms | Mean total bytes | Mean elections | Mean unnecessary handovers |
|---|---:|---:|---:|---:|---:|
| A direct | 557.83 | 523.26 | 243,717 | 1.04 | 0.12 |
| B timeout | 578.11 | 543.54 | 248,830 | 1.07 | 0.06 |
| C witness relay | 429.16 | 394.59 | 251,956 | 1.07 | 0.12 |
| D relay + timeout | 421.22 | 386.65 | 255,816 | 1.09 | 0.06 |
| E legacy generic | 434.45 | 399.88 | 250,557 | 1.07 | 0.12 |
| F PreVote | 582.04 | 547.47 | 249,594 | 0.23 | 0 |
| G CheckQuorum | 559.82 | 525.26 | 240,406 | 1.10 | 0.12 |
| H both conventional | 582.04 | 547.47 | 246,913 | 0.23 | 0 |
| I both + ungated generic | 421.81 | 387.24 | 247,975 | 0.23 | 0 |
| J both + witness relay | 416.55 | 381.99 | 253,370 | 0.23 | 0 |
| K ungated generic | 434.45 | 399.88 | 245,567 | 1.07 | 0.12 |
| L local forwarding | 438.98 | 404.41 | 246,409 | 1.05 | 0.12 |
| M matched evidence gate | 430.64 | 396.07 | 252,229 | 1.07 | 0.12 |

J has the smallest observed mean, but its **5.25 ms** advantage over simpler I is far below the predeclared 40 ms practical margin and costs **5394 more bytes** per trial on average. I is the strongest simpler combined-consensus application baseline in this matrix. K is still simpler and cheaper, with a 17.36 ms higher mean than J. PreVote sharply reduces election activity, yet F and H are **24.21 ms slower** than A in the pooled mean. In persistent partial connectivity, F is worse than A by as much as **993.92 ms**: suppressing a term change can leave a client unable to reach the surviving leader until restoration. This is a measured separation between consensus stability and application delivery, not a correctness failure.

Median / P95 / IQR / maximum checkpoint durations (ms) are **603.30 / 856.65 / 229.82 / 1085.50** for A, **309.01 / 725.75 / 306.10 / 810.79** for I, and **306.89 / 725.75 / 307.11 / 810.79** for J. F's maximum is **1613.83 ms**. Mean contribution-readiness-to-commit is **141.49 ms** in A, **114.00 ms** in C, **132.55 ms** in I and **129.74 ms** in J. Full arm-level tails, training-round durations and relay attempt counts are in `tail_summary.json`.

Scenario means and all per-seed results are in `scenario_summary.json` and `raw_trials.jsonl`. For example, healthy trials average 223 ms in A, H, I and J; client-to-leader disconnection averages 605 ms in A and H but 303 ms in I and 299 ms in J. The `no_witness` condition averages 1008 ms in C but 605 ms in ungated I; positive-evidence dependence can withhold a useful alternate route. These descriptive differences are scenario-dependent and must not be generalized to physical or native Flower execution.
