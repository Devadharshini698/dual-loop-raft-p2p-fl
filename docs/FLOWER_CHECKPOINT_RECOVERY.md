# Explicit recovery from a completed Flower aggregation round

The packaged Flower ServerApp accepts checkpoint-path and experiment-id. The path
must be absolute and writable on the SuperLink machine, outside ephemeral Flower
app extraction directories. Leave it empty to retain the previous no-checkpoint
behaviour. SQLite WAL with FULL synchronization stores the latest accepted model,
round offset, Raft term and leader in one transaction, before aggregate_fit returns.
Invalid models, wrong experiment identities, and regressing rounds are rejected.

Example PowerShell submission after starting TLS services:

```powershell
flwr run flowerapp home-tls --run-config 'num-partitions=3 min-agreeing-peers=2 checkpoint-path="C:/DualLoopState/training.db" experiment-id="home-trial-01" num-rounds=10' --stream
```

If the server process stops, restart it and explicitly resubmit with the same
checkpoint-path and experiment-id to train from the latest saved parameters.
num-rounds means ADDITIONAL rounds in the new submission. Flower's displayed
round number restarts at one; checkpoint round numbers continue from the saved
offset. Preserve the same data, model and hyperparameter configuration when
resuming. A different trial should use a new path and experiment ID.

The saved term/leader gate prevents accepting older or conflicting same-term
evidence after resume. The model schema is fixed to this app's (feature_count, 3)
weights plus three biases. Loaded arrays never use pickle. The checksum detects
accidental corruption; it is not protection against malicious local file edits.

## Scope and remaining work

- This saves the latest accepted aggregation, not the complete evaluation history,
  client optimizer state, or a transaction replicated through Raft.
- One ServerApp writer per checkpoint. Concurrent experiments sharing a path
  are unsupported; monotonic round checks reject obvious conflicting writes.
- Stop the writer before copying a checkpoint, or use SQLite's online backup API.
  Copying only a live .db while ignoring its WAL can lose recent transactions.
- Host failover needs replicated checkpoint storage, fencing of the old writer,
  endpoint takeover, and recovery testing. None is supplied by this checkpoint.
- No automatic run resubmission is implemented. Service restart supervision and
  application round recovery remain distinct operations.
- A real SQLite reopen smoke check passed locally. Actual Flower crash/re-submit
  and three-laptop recovery trials remain to be executed.
