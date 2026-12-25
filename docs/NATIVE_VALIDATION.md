# Native Raft–Flower validation

## Research scope and frozen reference

The original RQ1–RQ5 tests cover classification and label quality, adaptation, rare crashes and cold starts, FL convergence and overhead, and provisional handover costs. The manuscript's primary endpoint is time from interruption to a valid model. None requires an autonomous Flower process supervisor. Raft elects a log writer. The Flower ServerApp owns aggregation and the runner explicitly resubmits interrupted work. The time spent waiting for the failed job and starting the replacement belongs in the measured interruption cost.

The pre-validation 167-test source snapshot is in work/frozen-167.zip with SHA-256 255533b6006f952d7e43e4f8ba5cec7dea0c09623f63874e2632dad3c23e3637. The validation harness and Observatory reporting are outside the frozen core. The adaptive simulator policy, native voting and incremental replication rules, encoders, and SQLite durability path are unchanged.

## Matched procedure

Each trial uses five native UDP Raft peers and five Flower SuperNodes with a local SuperLink. The runner submits a healthy two-round control followed by a separate experiment with the same workload and seed. Both use the same manifest-gated FedAvg and SQLite checkpoint mechanism. The interrupted trial runs one round, stages round two, interrupts the leader-to-first-follower link, removes three followers, and kills the proposing leader before quorum commitment. It restores the followers, waits for commitment, kills the successor before checkpoint completion, and explicitly starts a new Flower job. The controller also terminates the interrupted ServerApp at the checkpoint boundary.

The native runtime ordinarily publishes no shared failure-classifier encoder during this workload. The validation fixture submits one fixed seed-42 encoder through the existing Raft proposal interface at startup. The three formats are raw float64, byte-shuffled lossless compression, and scaled signed 16-bit integers. Each is stored in a base64 JSON entry. The verifier decodes the committed fixture and compares it with the source arrays. This tests real transport and recovery of that entry. It does not establish the effect of quantization on online classifier predictions or on the application model's training trajectory.

The audit independently checks equality of the five committed prefixes, five distinct client identities per round, contribution digests, the committed manifests, the second-round base, and the recomputed model. It compares the final serialized checkpoint and distributed evaluation accuracy with the healthy reference. The two experiments use different session IDs. The comparison therefore checks normalized receipts and model bytes rather than identical session-bound IDs.

## AI authoring and execution boundary

The chat assistant translated the four descriptions in validation/descriptions.json into the corresponding JSON files using LOOPBACK_SCENARIO_PROMPT.md. The runner accepts only the declared endpoints, trigger, recovery sequence and integer duration of 100–3000 ms. The factory and roadside edge descriptions represent the same 1,200 ms block. Retail and unreliable uplink descriptions represent the same 800 ms block. The descriptions are illustrative settings, not data collected at those sites. No AI model participates in fault application, elections, training, measurement or result reporting.

Unsupported inputs include random packet loss, two-way partitions, arbitrary process commands, traffic shaping, storage destruction, and attempts to provide expected accuracy or recovery times. The validator rejects extra fields and unsupported selectors. The fault acts at the Raft UDP sender only. Flower uses real loopback sockets but its traffic is not filtered by this scenario.

## Interpretation

All processes share one Windows host and one local storage system. The accepted tensors remain on disk in the existing SQLite database. Raft replicates their identities and hashes. Losing the disk or laptop could remove all payloads. A different host cannot take over using a manifest alone. The experiments establish process recovery within this arrangement and leave physical-machine and storage failover unverified.

The healthy interval starts at job submission. The interrupted interval includes the first job, the second job, controlled disruptions, the wait for the failed process, and explicit resubmission. Therefore the wall-time difference includes orchestration and multiple starts. Election, commitment and resubmission intervals are reported separately. The healthy and interrupted runs share a cluster within each trial, so later catch-up may retransmit the earlier committed entries.

UDP counts cover successful unencrypted sends by Raft message type. The profile records sampled Python socket payload estimates, summed process CPU and sampled peak summed RSS, including shared pages. The TCP estimate includes Flower control and application traffic. Neither the TCP samples nor the UDP counts include link headers. The startup encoder transfer precedes the training measurements. File sizes are end-of-run sizes and exclude temporary WAL writes. Sampling and measurement add overhead. Two paired schedules support descriptive ranges only.

## Reproduction

Run `python run_matched_native_validation.py` in the existing Flower environment. The controller writes results/matched/native_validation.json after each attempt. A failed attempt remains in the report. The retained directories under work contain the original per-peer logs and databases. Run `python verify_loopback_recovery.py work/loopback-<id>` to recheck one completed trial. The Observatory displays the latest peer observations and a compact study summary.

## Final evidence

All six interrupted executions recovered the exact reference checkpoint. The five persistent peers agreed on the committed prefix within every trial. Each run completed two logical rounds with five distinct clients in each. The final Flower accuracy was 99.7778% in every healthy and interrupted run. The digest was `135f53fdc586faf0df884309b9959ed2f2efd28c6c1ea49fd0091aeadb0c7da6`.

| Outage ms | Format | Healthy s | Interrupted s | Second successor s | Resubmission s | Healthy UDP MB | Interrupted UDP MB | Blocked sends |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1200 | original | 65.81 | 161.74 | 7.45 | 30.11 | 1.36 | 12.01 | 11 |
| 1200 | lossless | 65.99 | 141.85 | 1.48 | 31.48 | 1.24 | 9.34 | 11 |
| 1200 | int16 | 62.19 | 156.54 | 1.56 | 47.75 | 1.20 | 8.06 | 11 |
| 800 | original | 89.91 | 191.28 | 7.72 | 42.48 | 1.67 | 11.59 | 7 |
| 800 | lossless | 80.91 | 171.04 | 1.48 | 44.41 | 1.52 | 9.13 | 7 |
| 800 | int16 | 65.80 | 142.59 | 1.05 | 31.45 | 1.25 | 7.11 | 8 |

The original encoder occupied 2,496 bytes. Lossless used 2,240 bytes with exact reconstruction. The 16-bit representation used 746 bytes with maximum absolute weight error 0.0000198452. These are payload sizes before framing. The observed interrupted traffic decreased in both matched blocks, but election counts and catch-up transmissions varied. The experiment does not isolate the contribution of the encoder to total network savings.

The six completed attempts had no recovery verification failures. All four authored plans passed validation. The validator also rejected eight deliberately unsupported inputs, including invented accuracy and prediction fields. The production frontend build passed and the Observatory endpoint returned all six verified results. The initial browser connection timed out on port 8516. Restarting the local server on port 8517 restored access. The evidence panel occupied a single grid column. After correcting its span and rebuilding, visual inspection confirmed five peer reports, witness messages, both round digests and all six matched rows. The six-page paper compiled using the workspace Tectonic cache and all pages rendered successfully.

The final regression suite passed 167 tests with zero warnings. All 110 frozen Python files in the core, runtime, Flower application and tests matched the checkpoint. The maximum source module length was 249 lines and the longest function spanned 42 lines. Development is frozen at this validation checkpoint.

## Native decision audit

PhysicalLearningLoop trains a local classifier from resolved protocol labels. Its silence check uses the elapsed time since last contact, a two-heartbeat threshold and a witness query. It does not use a prediction to decide suspicion. The validation encoder enters the replicated log and is decoded by the offline verifier. The runtime never applies that entry to the local classifier. No peer status reported readiness in the six trials. The observed suspicions are protocol events, not classifier outputs. The native runs therefore cannot establish classifier decision agreement, false-positive rates, classifier detection latency or classifier-specific overhead across encodings. The simulator comparisons remain separate.

## UDP accounting

The raw encoder gap was 1,750 bytes. Base64 expands it to 2,332 bytes per copy. The initial proposal generated eight large datagrams for the original encoder and four for each compressed format in the 1,200 ms block. On leader acquisition the incremental runtime resets each follower cursor to zero. The same encoder and earlier manifests can recur in batches until acknowledgements advance the cursor. Rejected requests can also move the cursor back. Thus byte differences can accumulate over hundreds of transmissions.

| Outage ms | Format | Heartbeats ≥1,000 B | Large heartbeat bytes | All heartbeat bytes | ACK bytes | Vote bytes | Witness bytes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1200 | original | 1018 | 9423299 | 10635038 | 1226980 | 106950 | 37905 |
| 1200 | lossless | 802 | 7088977 | 8224201 | 1060453 | 17057 | 33347 |
| 1200 | int16 | 804 | 5569809 | 6831665 | 1179266 | 18989 | 34825 |
| 800 | int16 | 814 | 4766912 | 5949776 | 1083999 | 17016 | 57532 |
| 800 | lossless | 714 | 6347530 | 7769188 | 1312376 | 14841 | 30886 |
| 800 | original | 928 | 8561322 | 10057640 | 1387351 | 103678 | 38157 |

Large heartbeats are a subset of all heartbeats. The 1,000-byte threshold is a size diagnostic. It does not identify the contents of an individual datagram. Successful sends are counted separately from blocked attempts. The logs lack per-message entry ranges and retry identities, so exact retransmission and encoder-only byte allocations cannot be recovered. The observed differences reflect both packet size and the number of packets. They cannot be attributed entirely to compression.
