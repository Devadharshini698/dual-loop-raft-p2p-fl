# Prospective measurement correction for the 1,000-step regression

**Proposal only.** This is not an amendment to MR33-F2. Neither historical failure is reclassified. Only a fresh, successful run of the original wrapper can qualify the current release.

## Measurand and controls

The Phase 4 acceptance target measures the wall time of a single serial batch on CPU. A pass requires less than 100 ms for 1,000 consecutive predict/update pairs. The batch does not measure a Raft deadline, a tail percentile of individual decisions or an FL round. Report sample preparation, imports and process startup separately. Avoid converting the target into a claim about distributed latency.

For the next approved regression version, isolate the timed work from prior tests and their long-lived resources. Keep the benchmark at its current node ID in both suites. Have the test use the configured interpreter in a fresh serial worker that executes the original timed body. Keep the original seeds, dtype, input object identity, order, class sequence, weight, wall clock and strict inequality. Keep GC enabled. Include the first measured batch. Check that the worker actually executed 1,000 predictions and 1,000 updates, returned finite values, and reached the expected state on the pinned build. A missing, malformed, crashed or timed-out worker fails the test.

Use a plugged-in, otherwise idle machine and log OS, Python and NumPy versions, CPU model, power source, process/thread CPU, wall time, GC callbacks and thread count at both ends. Record a fixed number of observations. A conservative initial rule is three independent workers per profile, one batch each, all three below 100 ms. Record the median and maximum as diagnostics. No fastest-of choice, censored attempts, substituted CPU clock, time deductions, disabled checks or automatic retries. This stricter rule may still fail under OS preemption. A change to a typical-throughput statistic would require a separate decision about the requirement and a prospective threshold validation.

## Evidence and version boundary

1. Validate the timing protocol on a separate development copy before approval. Exercise injected timing values at 99.999, 100.000 and 100.001 ms, an incomplete worker, a corrupt result and a numerical mismatch. Only the first timing value satisfies the comparison.
2. Run a fixed comparison of old and proposed measurement on the same build. Publish all samples, including failures. Check model trajectories outside the timed region. Never use this pilot to retroactively qualify F2.
3. A changed benchmark file changes the input manifest checked by `mr33.prepare.frozen()`. Pin a new test manifest and separately reviewed continuation binding the original freeze and all earlier trial seals. Verify identical runtime files, trial order, intervention logic, clocks, deadlines and endpoint definitions. Keep every older SHA and failed attempt. If runtime changes, separately assess comparability before proceeding.
4. Apply any approved policy only to future gates. For the current 11 cases keep the original full standard and strict suites, fresh session, supplementary checks and unmodified wrapper.
