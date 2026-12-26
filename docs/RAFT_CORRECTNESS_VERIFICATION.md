# Raft correctness verification

The recommended research configuration uses standard incremental Raft, one bounded timeout extension on fresh positive witness evidence, and retry-safe committed workload receipts. The validated witness policy is the matched simulator's `witness` arm. The UDP runtime's ML path remains a separate experimental treatment.

## Corrections

- The old checker reused votes across terms and collapsed append, replication and commitment into a single transition. The replacement scopes stored votes by term, checks candidate freshness, represents a leader's append and a separately delivered message, and requires a matching majority prefix before a current-term commit.
- In the UDP runtime an unsolicited future-term witness response could step down the recipient before correlation rejected the message. Correlation now happens first. A witness request cannot raise a receiving Raft node's term either. Actual Raft RPC term processing is preserved.
- The simulator now checks both the age of the correlated request and the age of the reported contact, including when a subsequent query examines the prior reply cache. Native prediction and benchmark timeout application stop at the absolute timer boundary, including the runtime's 1 ms minimum delay.

| Property | Evidence and implementation | Status |
| --- | --- | --- |
| Election safety, majority and candidate freshness | Python checker, extreme-advice and deterministic-chaos properties, consecutive incremental leader replacement | PASS within tested bounds |
| Term monotonicity and one vote per term | Transition comparisons in the checker, delayed old-term append replay and witness request/reply regressions | PASS within tested bounds |
| Leader append-only, log matching, committed-prefix and state machine safety | Python checker, conflicting batch and delayed ACK properties, snapshot checks and matched pilot | PASS within tested bounds |
| Leader completeness | Later winners checked against certified earlier-term prefixes, stale candidate rejected in targeted trace | PASS in model, PARTIAL for arbitrary runtime executions |
| Crash/restart persistence | Checker durability comparisons and snapshot restart properties | PASS for modeled and tested cases |
| Delayed and duplicated messages | Replayable captured append, real Raft handler exercised twice with a stale append, witness correlation tests | PARTIAL for unbounded queues and arbitrary reordering |
| Advisory-only decisions | Checker compares consensus state before and after advice, runtime tests for vote and leadership isolation | PASS within tested bounds |
| Encoder consistency | Applied encoder version corresponds to committed applied prefix in model, implementation tests for committed installation, warm start and snapshot restart | PARTIAL for concurrent native execution and codec equivalence |
| At-most-once FL and interrupted application | Abstract receipt model, committed receipt replay, SQLite and manifest tests, exact simulated digest in pilot | PARTIAL for native distributed Flower recovery |
| TLA+ model checking | Configuration supplied, TLC classes unavailable in the current environment | NOT EXECUTED |

## Reproduction

```powershell
.venv/Scripts/python.exe formal/check_raft_safety.py
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe run_baseline_benchmark.py --methods standard witness --cases crash isolation asymmetric overlap checkpoint --start-seed 10940 --seeds 2
```

The full suite passed **233 tests in 42.17 s** with no warnings. The Python model reached **103,000 unique states** through depth seven with no invariant violation. All **55** Python files under `src/` are below 250 lines. The targeted fault pilot completed all **20** matched simulation trials. The previous result directories were preserved.

[Recovery bounds and pilot](BOUNDED_RECOVERY_ANALYSIS.md) · [FL recovery](FL_RECOVERY_INVARIANTS.md) · [Formal model limits](FORMAL_VERIFICATION_LIMITATIONS.md)
