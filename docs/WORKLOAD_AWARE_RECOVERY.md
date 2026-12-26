# Workload-aware recovery

The workload-aware arm modifies the evidence-backed timeout using the
local client's remaining fit time. The buffer arm uses the existing
provisional queue to defer sends while leadership or direct contact
is uncertain. Each held update retains its original round and identity.
Every arm can retry already prepared contributions. The simulator measures
exact committed FedAvg model digests and duplicate application.

On partial outages the fixed evidence guard completed in 587.0 ms on
average at three voters. Adding workload-aware timing increased that
to 986.2 ms. At five voters the corresponding times were 469.3 and
728.0 ms. Adding provisional buffering alone to the fixed guard yielded
606.1 and 486.7 ms. Crash and checkpoint averages tied across those arms.
The pilot does not show independent workload or buffering benefit.

The checkpoint scenario stops the coordinator while an 80 ms virtual
checkpoint may be pending. The raw event ledger shows whether a write
actually started, was cancelled, and later completed on a coordinator.
The aggregation case in the larger configuration schedules a crash
after client submissions begin. Randomized release times and retries
create interruptions during local training and model transmission.
The workload does not emulate worker death, durable native storage,
or an isolated commit-acknowledgment failure. Its zero repeated fits
reflect retained client updates. It cannot estimate work lost by
an actual Flower process.

[Trial records and reproduction](ABLATION_STUDY.md)
