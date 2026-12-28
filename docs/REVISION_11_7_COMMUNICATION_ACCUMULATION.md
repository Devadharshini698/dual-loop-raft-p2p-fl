# Revision 11.7: modeled communication across rounds

`benchmark_wire.Network` counts serialized **transmitted simulated messages**, including the existing 28-byte datagram allowance. The new direct-retry counter is a subset of direct application bytes, not additional traffic. Per-round records subtract cumulative category counters at consecutive checkpoint boundaries; the 100 ms gap before a new round is charged to the next round. There is no model traffic in these A/E/H/I/J/D treatments. None of these values measures physical socket congestion or native Flower gRPC payloads.

| Five-round representative arm | Mean total bytes/session | Protocol bytes | Application bytes | Direct retry bytes, subset of application | Witness bytes by message category |
|---|---:|---:|---:|---:|---:|
| H direct | 433,147 | 378,606 | 54,541 | 21,167 | 0 |
| I generic relay | 434,032 | 376,783 | 57,248 | 18,958 | 0 |
| J witness relay | 444,537 | 388,533 | 56,004 | 19,515 | 3,845 |
| D relay plus timeout | 445,101 | 394,526 | 50,574 | 14,233 | 6,361 |

I/H added **2,707 application bytes/session** on average, while approximately **1,823 fewer protocol bytes** were transmitted because the I sessions ended sooner; the net observed total difference was **+884 bytes/session**, or about **177 bytes per completed round** and **35 bytes per accepted contribution** under this all-five-client workload. This net difference must not be described as the relay payload's standalone cost. The modeled direct category includes all direct submissions; the `relay_first` and `relay_second` categories add approximately **2,239 and 2,251 bytes/session** for I. Application ACKs remain separate categories. I sent fewer direct retry bytes than H in these matched sessions, but that is an outcome of shorter recovery, not a fixed policy parameter.

J/I added **10,505 total bytes/session** on average. J incurred fresh witness request/response traffic and different retry/election trajectories while gaining only 0.57 ms mean checkpoint time in the representative matrix. D added still more witness/protocol traffic. The selected ten-round stability subset had mean total bytes/session of **792,249 H**, **794,556 I** and **805,292 J**; I/H net difference was **+2,306 bytes/session**, J/I **+10,736 bytes/session**. These totals accumulate over one retained session. The targeted client-loss study had different total-byte differences because shorter execution suppressed background Raft traffic; its constructed scenario prevalence cannot be generalized.

Exact categories and per-round deltas are in [representative analysis](../results/revision11/11_7/representative/analysis_corrected.json), [round records](../results/revision11/11_7/representative/round_records.jsonl) and [stability analysis](../results/revision11/11_7/stability/analysis.json). Retransmission bytes for incremental Raft entries are reported only as the existing repeated-entry candidate category; they are not asserted to equal actual network retry cost.
