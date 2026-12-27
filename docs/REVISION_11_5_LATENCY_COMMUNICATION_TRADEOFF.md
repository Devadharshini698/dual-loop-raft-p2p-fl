# Revision 11.5: latency and communication

The primary paired comparison is J (dedicated witness selection) versus I (generic bounded forwarding) on the same 85 representative blocks per population. Positive improvement means the candidate finished sooner. Witness selection costs additional traffic even in many blocks where checkpoint time is practically unchanged.

| Population | J−I mean checkpoint benefit | Seed-block 95% bootstrap interval | Extra total bytes/trial | Benefit >40 ms | Neutral acted cases | Worst observed J regression |
|---|---:|---:|---:|---:|---:|---:|
| Development | −0.84 ms | [−2.21, 0.18] ms | 6,414 | 0 | 59 | 18.59 ms |
| Validation | 1.71 ms | [0.13, 3.46] ms | 7,346 | 0 | 59 | 3.40 ms |
| Targeted stress | 12.21 ms | [9.61, 14.02] ms | 2,563 | 5 | 25 | 8.82 ms |

The targeted benefit is concentrated in the purpose-built `witness_failure` scenario. Selecting I instead of J there caused up to 129.99 ms observed delay, exceeding the assumed 100 ms maximum tolerated case degradation. This is a meaningful conditional weakness of I, but the targeted sample cannot estimate how often such connectivity occurs. In representative validation, I has a lower total byte count and a 1.71 ms slower mean; with the 40 ms practical threshold, it offers the simpler trade-off. No formal universal Pareto dominance is claimed because completion tails and topology-specific effects differ.

Generic forwarding I versus direct H improved mean checkpoint time by 131.08 ms [118.47, 146.89] in validation, at 2,002 more bytes/trial. It was beneficial in 39 acted blocks, neutral in 30 and harmful in none at the 40 ms threshold. This supports retaining forwarding. D had a slightly lower validation mean than I (365.79 versus 372.81 ms) and a lower P95, but it used about 14,935 more bytes/trial and its timeout component was unstable across cohorts. It is not a simple low-cost replacement.

Traffic categories and per-accepted-relay quantities are in `diagnostics.json`. In validation I attempted 114 relays with 44 accepted, while J attempted 69 with 44 accepted. J's witness traffic averaged roughly 2,043 bytes/trial, but total extra bytes were larger because changed event paths alter consensus, retry and ACK traffic. The repeated-entry byte counter is a **candidate attribution**, not a definitive retransmission classification, and categories should not be summed if they overlap. The simulator does not delay packets according to byte volume; lower bytes are an overhead measurement, not a causal explanation of lower latency.
