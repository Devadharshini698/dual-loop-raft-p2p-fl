# Three-laptop host recovery

Automatic host takeover is not enabled. The three Windows laptops currently have
no fencing mechanism. Failure to ping a host does not prove that its SuperLink
has stopped: a partition can leave two active coordinators. Raft leader election
does not fence the separate Flower service. Local process restart remains available
through `physical_testbed.supervise_flower`.

## Prepare a portable model recovery point

Use the absolute `checkpoint-path` configured for the Flower experiment. In
PowerShell from the repository, with an existing backup directory:

```powershell
python -m physical_testbed.backup_checkpoint --source C:\demo\model.db --destination C:\demo\backups\model-round-backup.db
```

Choose a new destination for each backup. SQLite's online backup API includes
committed WAL records; copying only an active `.db` file can miss those records.
The command verifies SQLite integrity and refuses to overwrite a destination.
Only a successful command indicates a completed backup. Transfer that completed
file securely to a standby laptop and retain an older known-good copy. This is
an explicit backup operation, not continuous replication. Rounds completed after
the backup may be lost if the active laptop fails. Protect the file with Windows
ACLs; it contains model state.

## Recover during the home demo

1. Physically power off the old coordinator laptop and keep it off during recovery.
   Merely disconnecting its Wi-Fi is not sufficient fencing.
2. On the standby, use the same application version, experiment ID, model shape,
   and training configuration. Validate the model checkpoint using the existing
   checkpoint loader; SQLite integrity alone does not validate model contents.
3. Start a fresh SuperLink database on the standby with the existing TLS launcher.
   Use certificates valid for the standby's address. Do not run two servers against
   one SQLite database or treat separately backed-up databases as one atomic snapshot.
4. Repoint/restart the SuperNodes and submission client using the standby address
   and trusted CA. Follow `FLOWER_TLS_WINDOWS.md` and the existing deployment
   guide for the configured ports. No endpoint switching is automated.
5. Explicitly submit a new Flower run with the restored absolute `checkpoint-path`
   and the original `experiment-id`, as described in `FLOWER_CHECKPOINT_RECOVERY.md`.
   Configured rounds are additional rounds. This restores model training state,
   not an in-flight Flower run, client optimizer state, or SuperLink run history.
6. Verify checkpoint round progression and client participation before resuming
   the demo. Disable the old supervisor before bringing the original host back.

## What remains for automatic failover

A tested fencing authority (for example managed power or a supported clustered
service), durable replicated model state, a stable TLS endpoint, automatic client
reconnection, and idempotent run resubmission are still needed. A future controller
must refuse takeover if fencing or checkpoint recovery cannot be confirmed.
Test partitions, stale backups, concurrent promotion, and recovery of the old host
before describing this deployment as highly available.
