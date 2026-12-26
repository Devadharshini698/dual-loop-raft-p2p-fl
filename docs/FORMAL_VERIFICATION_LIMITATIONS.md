# Formal verification limits

## Executed Python checker

`python formal/check_raft_safety.py` uses breadth-first exploration. Its unique state counts by depth are **1, 16, 132, 772, 3,367, 11,202, 28,158 and 59,352**. The bound is three fixed voters, two positive terms, two entries per log, one retransmittable captured append message, one logical FL receipt, one pending application per replica, and an abstract encoder version encoded by the entry term. The action counts include **20,922** deliveries, **2,892** commit transitions and **48** application completions. No failing edge was found.

Elections collapse the granting of votes by two live replicas into one action. Appends ship a prefix from an empty anchor; a delayed snapshot of the sender's log may be delivered again. Compatibility preserves a matching suffix. Commit uses atomic knowledge that a matching majority stored a current-term entry; this abstracts acknowledgement transport. A crash discards transient role and half-finished application while retaining term, vote, log, committed position and the applied image. The longer scripted trace exercises a replacement leader, stale delivery, replay after crash during application, repeated receipt and an applied encoder version. Advice checks non-interference with consensus state; the concrete timing boundary is tested in the simulator.

The abstraction excludes independent vote RPC delays, ACK races, multiple retained in-flight messages, ordinary batching/backtracking, storage corruption, compaction, joint consensus, Byzantine failures, multiple FL rounds or clients, and real-time liveness. The implementation tests cover some of those omitted behaviors separately. This is bounded exploration, without a refinement proof linking every runtime transition to the abstraction.

## TLA+ specification

`formal/DualLoopRaft.tla` and `formal/DualLoopRaft.cfg` specify initialization, elections, appends, delayed replay, majority commitment, crash/restart, advisory isolation and interrupted application. Configuration bounds are three voters, terms 0–2 and two log entries. It uses all majority subsets, a single message slot, and full finite-state exploration under TLC rather than the Python checker's depth limit.

```powershell
java -cp formal/tla2tools.jar tlc2.TLC -config formal/DualLoopRaft.cfg formal/DualLoopRaft.tla
```

TLC status is **NOT EXECUTED**. Java is available; the TLC tool JAR is absent and is optional. No TLC state count or parsing validation is claimed. Runtime Python dependencies are unchanged.
