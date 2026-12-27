# Revision 11.5: matched experiments

`run_revision11_5.py` predeclares eight unchanged 11.4 arms: A direct standard Raft, B witness timeout extension, C witness relay, D witness relay plus extension, E generic relay, H PreVote/CheckQuorum direct, I PreVote/CheckQuorum generic relay, and J PreVote/CheckQuorum witness relay. No new K/L policy was justified. The same seed, scenario schedule ID, workload reference digest, topology and observation opportunity are used within each eight-arm block. `manifest.json` is written before any trial; the runner refuses to overwrite evidence and flushes every trial.

The representative development population is five seeds 59000–59004 × 17 cases × eight arms = **680 trials**. The independent validation population is five seeds 60000–60004 with the same 17 cases and **680 trials**. The nine deliberately constructed targeted cases use the development seeds and add **360 trials**. A two-case pilot added **16 trials**. All 1,736 new trials completed. Seeds 61000–61049 and the earlier 11.4 holdout seeds 58000–58049 remain unused. Targeted cases are never pooled into representative estimates.

The representative schedule covers healthy behavior, latency variation, heartbeat delay, directional and bidirectional connectivity, asymmetric loss, early/late restoration, contribution timing, leader crash/isolation, slow client, follower isolation, temporary loss and majority loss. Targeted controls cover persistent partial connectivity, one/no witness, witness failure, positive witness after a failure, leader replacement, combined failure, no outstanding work at fault onset, and already delivered work. The last two are timing controls, not prevalence samples.

There is no separately parameterized lost-ACK scenario or explicit scheduler-forced concurrent direct/relay race in this 11.5 matrix. Existing retry and duplicate-safety tests cover those paths, but the matched recovery estimates cannot be generalized to their frequency or tail cost. Stale witness behavior is represented only by the `witness_after_positive` timing case, not by an exhaustive freshness sweep.

| Arm | Development mean checkpoint ms | Validation mean checkpoint ms | Validation median ms | Validation P95 ms | Validation total bytes/trial |
|---|---:|---:|---:|---:|---:|
| A direct | 538.27 | 502.91 | 574.38 | 834.37 | 240,358 |
| B timeout | 502.11 | 512.21 | 599.61 | 842.70 | 248,566 |
| C witness relay | 434.12 | 378.50 | 301.63 | 784.12 | 251,964 |
| D combined | 358.72 | 365.79 | 301.00 | 767.98 | 256,697 |
| E generic relay | 433.24 | 379.97 | 309.10 | 784.12 | 249,193 |
| H conventional direct | 494.23 | 503.89 | 599.61 | 834.53 | 239,760 |
| I conventional generic | 362.92 | 372.81 | 307.46 | 796.80 | 241,763 |
| J conventional witness | 363.75 | 371.10 | 301.00 | 796.80 | 249,108 |

All eight validation arms completed **85/85** trials, with exact reference-model digest and consistent committed prefix in every trial and zero duplicate applications. These are simulated virtual-time outcomes and modeled bytes. The raw ledgers, paired comparisons, manifests, checksum files and category-level diagnostics are under `results/revision11/11_5/`. The pilot is a correctness smoke check, not an independent effect estimate.
