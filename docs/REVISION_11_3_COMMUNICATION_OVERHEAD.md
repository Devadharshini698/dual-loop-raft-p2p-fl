# Revision 11.3: communication accounting

`benchmark_wire.packet_size` serializes each transmitted simulator message and adds a fixed 28-byte envelope allowance. `Network.send` records bytes by `study_kind` and protocol, ML and application categories. These are not NIC measurements or Flower RPC frame sizes. The workload contains no encoder updates, so mean ML bytes are zero. Values are mean bytes per trial rounded to integers; `matched_verified/analysis.json` and raw ledgers retain exact values.

| Treatment | Protocol | Witness | Application | Total | Change from A |
|---|---:|---:|---:|---:|---:|
| A | 222,886 | 0 | 15,673 | 238,559 | — |
| B | 225,187 | 1,988 | 16,191 | 243,366 | +4,807 (+2.0%) |
| C | 228,713 | 1,776 | 15,086 | 245,575 | +7,016 (+2.9%) |
| D | 229,920 | 4,034 | 15,432 | 249,386 | +10,827 (+4.5%) |
| E | 228,092 | 1,776 | 15,229 | 245,097 | +6,538 (+2.7%) |

For C, first-hop and second-hop relay payloads average **767** and **682** bytes/trial; relay ACK legs average **272** and **244** bytes. Direct-client bytes fall from 11,497 in A to 9,299 in C because earlier indirect completion stops retries. Protocol bytes rise because intervention timing changes Raft replication, elections and heartbeat traffic. The net +7,016 bytes cannot be attributed only to relay payloads. `traffic_detail.repeated_entry_candidate_bytes` is an approximate retransmission indicator, not a byte-exact causal decomposition; it rises from 18,101 (A) to 18,569 (C).

C made 124 relay opportunities, 77 attempts, 71 first-hop deliveries, 59 second-hop deliveries and **44 committed relayed contributions**. E made 124 opportunities and 77 attempts, with 55 first-hop, 49 second-hop and 38 committed relayed contributions. ACK counts include repeated valid ACKs after retries; unique confirmations are tracked separately. No traffic-saving claim is made for relaying.
