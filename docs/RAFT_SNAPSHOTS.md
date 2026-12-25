# Physical Raft snapshots and log compaction

Physical peers now support opt-in application snapshots and InstallSnapshot.
The original simulator RaftNode remains unchanged. Upgrade every physical peer
together and use a NEW evidence run ID: status checksums now use a SHA-256 chain
that remains identical across compaction boundaries. Do not compare these hashes
with older full-log JSON hashes. Old uncompacted state files remain readable;
older software must not read new compacted state files.

## Enable automatic compaction

Add this to the physical cluster JSON on every laptop:

```json
"snapshot_threshold": 100
```

Default 0 disables automatic compaction. A scheduler callback checks once per
second and compacts when at least this many committed entries remain beyond the
last snapshot. Uncommitted entries are retained. A failed or unsupported
compaction logs compaction_rejected and retains the original log.

Supported application commands:

- `{"type":"put","key":"name","value":...}` replaces a key's value.
- `{"type":"delete","key":"name"}` removes a key.
- Existing `encoder_version` commands retain the latest encoder, its absolute
  index, and a version count for subsequent encoder publication and warm start.

Arbitrary strings, benchmark payloads, and unspecified command types cannot be
compacted. This prevents silent loss of application semantics. Existing demo/load
commands continue to run with automatic compaction disabled. A typed application
can call `node.compact()` on its scheduler thread for explicit compaction.

## Safety and recovery

The snapshot includes last included index/term, application state, a prefix hash,
and a content checksum. Durable peers atomically replace a single state file
containing both snapshot and retained suffix. Persistence failure rolls back the
in-memory transition; installation is acknowledged only after persistence.
An offline follower receives a snapshot before incremental entries when it is
behind the leader's retained prefix. Matching suffixes are retained; incompatible
uncommitted suffixes are discarded. Older snapshots cannot roll back committed
state. Voting compares absolute last-log indices and terms across compaction.

Logical log indices do not reset. Status exposes snapshot_index and
retained_log_entries separately from logical log_length. Raw historical commands
before snapshot_index are no longer available; the snapshot retains their defined
application effects, not an audit history. Keep separate evidence archives when
historical commands are needed.

## Deliberate initial limits

Snapshots must fit within 32000 serialized bytes, allowing one bounded UDP
message. Large snapshots are rejected without deleting log entries; chunked
snapshot streaming is not implemented. This bounds snapshot transfer size, not
all possible application state growth. Storage still rewrites the snapshot plus
suffix, and evidence logs still require operational rotation. A checksum detects
corruption, not malicious peers; use the optional authenticated transport.

Power-loss durability, concurrent administrative commands, large-state snapshots,
and multi-machine soak tests still require validation. Do not enable compaction
for unknown command semantics or claim production certification from unit tests.

## Verify in normal PowerShell

```powershell
python -m pytest -q
python -m physical_testbed.snapshot_smoke
```

The second command creates an isolated local UDP cluster, stops a follower,
commits 25 typed updates, compacts the leader, restarts the follower, and checks
snapshot catch-up plus a subsequent commit. Evidence is retained in results.
The development sandbox blocked this real-UDP check on Windows file replacement;
it must pass outside that sandbox before claiming the live check succeeded.
The deterministic snapshot tests and a separate durable-file restart check passed.
