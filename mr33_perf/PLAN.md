# MR33-F2 microbenchmark diagnostic plan

This investigation has no admission authority. Leave the existing 100 ms wall-clock assertion, process environment, frozen runtime, tests, qualifications and reservation ledgers unchanged. Do not reserve a case.

1. Run once using the project Python. In three successive fresh Python processes measure five batches each under ambient load. Include the first batch, with no warmup. Each has the original 1,000 predict/update pairs, model seed 21, sample seed 22. Use the same input object for each pair. Record setup separately.
2. In a fourth process run three identical batches, each with one other Python thread doing bounded CPU work for up to one second or until the batch ends. This is a sensitivity check for in-process contention. It cannot establish the cause of a historical slow run.
3. In a fifth process profile one batch with cProfile for attribution only. No profiled result counts as a regression pass. No replacement batches, fastest-of selection or deletions.
4. Record all elapsed times, thread and process CPU, Windows thread cycles and aggregate CPU utilization where available, GC events and final parameter digests. CPU readings can be quantized. Do not subtract measured cost from the regression time. Report threshold crossings separately by condition. A timing issue with identical parameters does not by itself demonstrate a computational regression.
5. Check the unchanged fast-loop pytest module once in strict mode, the size limits and the read-only F2 review. Check the full standard suite once if a disposable pytest fixture works here. The formal wrapper must run its own complete standard and strict gates in ordinary PowerShell. No automatic retries.
