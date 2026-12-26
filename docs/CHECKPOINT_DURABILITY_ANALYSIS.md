# Checkpoint durability analysis

Raft persists each node's term, vote, log and committed index locally. The native learning checkpoint is a separate file with the node identity, installed encoder version, personalized head and training state. Installation depends on the local committed prefix. In the validation topology, each peer has a separate inbox and writes its own durable state. The controller reads remote state via SSH and writes per-peer mirrors. The relay forwards requests and reads commitment evidence. It cannot vote, promote a Raft leader or write peer Raft logs.

A Flower round stages contributions in the coordinator's SQLite database. Its manifest carries the session, logical round, base digest, and accepted contribution identities and payload digests. Raft replicates that manifest. The Flower ServerApp reconstructs aggregation from local staged payloads and completes the round journal and model checkpoint transaction after commitment. The audit independently checks the journal sequence, contribution identities, committed evidence, replayed model digest and optional uninterrupted reference digest.

| Failure | Payload availability and recovery | Status |
| --- | --- | --- |
| Raft process loss with local disks intact | Another eligible Raft peer can commit manifests. The same Flower coordinator still owns its payload database. | Raft mechanism verified on loopback; live Flower recovery unexecuted here |
| Flower process loss with coordinator disk intact | Explicitly resubmit the same experiment and checkpoint. A staged or committed but unfinished round can be reconciled from its payloads. | Local transaction and adapter tests; native recoverability not established by this run |
| Coordinator host or disk loss | A separately stored consistent SQLite backup can supply the checkpoint and staged payloads it contains. Verify against committed manifests before resubmission. A stale backup may lack a committed payload, in which case recovery fails closed. | Independent-host recovery unexecuted |
| Partition between voters | A surviving Raft quorum is required. The coordinator still needs validated commitment evidence and local payloads. | Multi-host partition unexecuted |

No shared disk is required between voters. The Flower coordinator remains a separate ownership and storage boundary. It does not automatically move when Raft changes leaders. The existing SQLite backup tool provides an explicit recovery point. It does not replicate all in-flight payloads to independent storage or fence competing ServerApps. Preserve these constraints in any claim about durability.
