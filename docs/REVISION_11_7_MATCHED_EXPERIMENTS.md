# Revision 11.7: matched treatments and complete outcomes

The [predefined manifest](../results/revision11/11_7/representative/manifest.json) freezes six fresh seeds (63000–63005), twelve cases, five logical rounds, five peers, all arm configurations, primary/secondary pairs and the 40 ms practical margin. Reserved final seed ranges 58000–58049 and 61000–61049 were not used. The same deterministic shard generator, initial model, application release stream, round-relative fault rule, direct retry logic and Raft initialization apply to each arm. Leader-targeted faults choose the leader at the affected round's start, so absolute time and target identity may differ after policies cause different previous trajectories.

| Arm | Complete / attempted sessions | Mean session time | P95 observed session time | Mean modeled bytes/session |
|---|---:|---:|---:|---:|
| A, standard Raft direct | 72/72 | 1,855.92 ms | 2,447.92 ms | 428,157 |
| E, standard Raft generic relay | 72/72 | 1,732.78 ms | 2,007.82 ms | 435,961 |
| H, PreVote+CheckQuorum direct | 72/72 | 1,864.51 ms | 2,447.92 ms | 433,147 |
| I, PreVote+CheckQuorum generic relay | 72/72 | 1,749.97 ms | 2,206.59 ms | 434,032 |
| J, PreVote+CheckQuorum witness relay | 72/72 | 1,749.40 ms | 2,206.59 ms | 444,537 |
| D, witness relay with timeout extension | 72/72 | 1,735.54 ms | 2,011.65 ms | 445,101 |

The primary I/H pair isolates generic forwarding under the same consensus. E/A provides the corresponding standard-Raft comparison: **123.14 ms** mean benefit [102.15, 142.16] for **7,804 extra modeled bytes/session**, with 24 practically improved, 48 neutral and none practically degraded. J/I isolates the witness-specific relay behavior within conventional consensus: **0.57 ms** mean benefit [−5.59, 5.12] for **10,505 extra bytes/session**, with three improved, 68 neutral and one degraded by up to **161.78 ms**. I/E changes consensus safeguards as well as forwarding context; its −17.19 ms mean difference is not a pure relay contrast. D/I changes both witness selection and timeout behavior; its +14.44 ms mean [−4.36, 29.71] came with 11,069 extra bytes/session, 15 improvements and ten degradations beyond 40 ms, with a **316.14 ms** worst degradation.

Every arm completed all attempted sessions, so the paired latency table has no censored cases in this run. The runner would retain execution errors and partial sessions in the raw denominator rather than dropping them. All cases had five committed application contributions per completed round, exact deterministic model trajectories and consistent committed prefixes. The initial recorder's repeated-log-entry counting error and corrected post-run analysis are documented separately; raw results were never overwritten. No native Flower measurement is included in this table.

H and I each averaged **0.361 recorded election events and 0.083 counted unnecessary handovers per session** in this mixture. Generic forwarding therefore changed application delivery without a measured election-rate improvement in the primary pair. A and E each averaged 0.083 unnecessary handovers; their mean election counts were 0.889 and 0.847. These are observed finite-scenario counts, not projected elections per hour.
