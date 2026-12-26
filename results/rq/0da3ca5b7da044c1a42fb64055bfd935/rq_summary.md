# RQ Evaluation Summary

Seed 42 | Git 167c1bf9a510ff5797fa7a9542520751be12d92c

RQ1 resolved-gap labels vs injected state. RQ2 binary alarms vs node state. RQ3 paired peer predictions. RQ4 validation curve, final test accuracy, wall clock and parameter sizes. RQ5 verified committed round minus work-ready time and distinct link leader terms.

Synthetic seeded benchmarks for implementation validation. Results are not deployment measurements. Wall timing is machine-dependent and can vary between runs.

## RQ1

| Variant | Metric | Value | Unit |
|---|---|---:|---|
| ProtocolMLP | macro_f1 | 0.115226 | ratio |
| OracleUpperBoundReference | macro_f1 | 0.573024 | ratio |
| ProtocolMLP | label_noise_rate | 0.358209 | ratio |
| ProtocolMLP | resolved_gaps | 67.0 | count |
| ProtocolMLP | label_errors | 24.0 | count |

## RQ2

| Variant | Metric | Value | Unit |
|---|---|---:|---|
| Fixed | recovery_samples | 44.8 | samples |
| Fixed | recovered_cases | 10.0 | count |
| Fixed | unrecovered_cases | 2.0 | count |
| Fixed | false_suspicions_per_healthy_hour | 764.150943 | events/hour |
| Fixed | missed_crashes | 0.0 | count |
| Phi | recovery_samples | 29.9 | samples |
| Phi | recovered_cases | 10.0 | count |
| Phi | unrecovered_cases | 2.0 | count |
| Phi | false_suspicions_per_healthy_hour | 764.150943 | events/hour |
| Phi | missed_crashes | 0.0 | count |
| SWIM | recovery_samples | 38.4 | samples |
| SWIM | recovered_cases | 10.0 | count |
| SWIM | unrecovered_cases | 2.0 | count |
| SWIM | false_suspicions_per_healthy_hour | 452.830189 | events/hour |
| SWIM | missed_crashes | 0.0 | count |
| Bandit | recovery_samples | 60.0 | samples |
| Bandit | recovered_cases | 10.0 | count |
| Bandit | unrecovered_cases | 2.0 | count |
| Bandit | false_suspicions_per_healthy_hour | 764.150943 | events/hour |
| Bandit | missed_crashes | 0.0 | count |
| Frozen | recovery_samples | 40.555556 | samples |
| Frozen | recovered_cases | 9.0 | count |
| Frozen | unrecovered_cases | 3.0 | count |
| Frozen | false_suspicions_per_healthy_hour | 452.830189 | events/hour |
| Frozen | missed_crashes | 1.0 | count |
| Online | recovery_samples | 37.111111 | samples |
| Online | recovered_cases | 9.0 | count |
| Online | unrecovered_cases | 3.0 | count |
| Online | false_suspicions_per_healthy_hour | 452.830189 | events/hour |
| Online | missed_crashes | 1.0 | count |

## RQ3

| Variant | Metric | Value | Unit |
|---|---|---:|---|
| FastLoopOnly | rare_crash_recall | 1.0 | ratio |
| FastLoopOnly | cold_start_macro_f1 | 0.124864 | ratio |
| FastLoopOnly | update_count | 500.0 | count |
| FastLoopOnly | crash_support_count | 55.0 | count |
| FastLoopOnly | crash_hit_count | 55.0 | count |
| FastLoopOnly | test_crash_count | 11.0 | count |
| FastLoopOnly | false_crash_count | 0.0 | count |
| SlowLoopOnly | rare_crash_recall | 1.0 | ratio |
| SlowLoopOnly | cold_start_macro_f1 | 0.0 | ratio |
| SlowLoopOnly | update_count | 500.0 | count |
| SlowLoopOnly | crash_support_count | 55.0 | count |
| SlowLoopOnly | crash_hit_count | 55.0 | count |
| SlowLoopOnly | test_crash_count | 11.0 | count |
| SlowLoopOnly | false_crash_count | 0.0 | count |
| DualLoop_NoDriftWeighting | rare_crash_recall | 1.0 | ratio |
| DualLoop_NoDriftWeighting | cold_start_macro_f1 | 0.085048 | ratio |
| DualLoop_NoDriftWeighting | update_count | 500.0 | count |
| DualLoop_NoDriftWeighting | crash_support_count | 55.0 | count |
| DualLoop_NoDriftWeighting | crash_hit_count | 55.0 | count |
| DualLoop_NoDriftWeighting | test_crash_count | 11.0 | count |
| DualLoop_NoDriftWeighting | false_crash_count | 0.0 | count |
| FullDualLoop | rare_crash_recall | 1.0 | ratio |
| FullDualLoop | cold_start_macro_f1 | 0.085048 | ratio |
| FullDualLoop | update_count | 500.0 | count |
| FullDualLoop | crash_support_count | 55.0 | count |
| FullDualLoop | crash_hit_count | 55.0 | count |
| FullDualLoop | test_crash_count | 11.0 | count |
| FullDualLoop | false_crash_count | 0.0 | count |

## RQ4

| Variant | Metric | Value | Unit |
|---|---|---:|---|
| P2PFL | wall_time_per_round | 3.638725 | ms |
| P2PFL | model_parameter_bytes | 168.0 | bytes |
| P2PFL | client_parameter_bytes | 7560.0 | bytes |
| P2PFL | stalled_rounds | 1.0 | rounds |
| P2PFL | time_to_target_accuracy | 2000.0 | virtual_ms |
| P2PFL | final_accuracy | 1.0 | ratio |

## RQ5

| Variant | Metric | Value | Unit |
|---|---|---:|---|
| FixedTimeout + ProvisionalLeader | stall_duration | 146.375 | ms |
| FixedTimeout + ProvisionalLeader | spurious_handovers | 6.0 | count |
| FixedTimeout + ProvisionalLeader | link_election_starts | 6.0 | count |
| FixedTimeout + ProvisionalLeader | completed | 16.0 | count |
| FixedTimeout + ProvisionalLeader | incomplete | 0.0 | count |
| FixedTimeout + ProvisionalLeader | completed_crashes | 8.0 | count |
| FixedTimeout + ProvisionalLeader | provisional_transfers | 8.0 | count |
| Classifier + GatedProvisionalLeader | stall_duration | 110.375 | ms |
| Classifier + GatedProvisionalLeader | spurious_handovers | 0.0 | count |
| Classifier + GatedProvisionalLeader | link_election_starts | 0.0 | count |
| Classifier + GatedProvisionalLeader | completed | 16.0 | count |
| Classifier + GatedProvisionalLeader | incomplete | 0.0 | count |
| Classifier + GatedProvisionalLeader | completed_crashes | 8.0 | count |
| Classifier + GatedProvisionalLeader | provisional_transfers | 0.0 | count |
