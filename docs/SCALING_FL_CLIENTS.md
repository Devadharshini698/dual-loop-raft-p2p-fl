# Scale training clients without increasing Raft voters

The packaged Flower app now distinguishes a training client's node_id from its
raft_voter_id, read from the node_id field of its local Raft status JSON.
Several clients may read the same status file. The aggregation gate counts that
voter once; conflicting views attributed to one voter exclude that voter from
the agreement count. Missing voter identity does not count.

## Six clients on the three Windows laptops

Keep exactly one Raft node per laptop. Run two Flower SuperNodes per laptop,
using two terminals and distinct local Runtime API ports:

- Laptop 1: clients client0/client1, partitions 0/1, ports 9094/9095,
  both reading runs/home-demo-01/status-node1.json.
- Laptop 2: clients client2/client3, partitions 2/3, ports 9094/9095,
  both reading runs/home-demo-01/status-node2.json.
- Laptop 3: clients client4/client5, partitions 4/5, ports 9094/9095,
  both reading runs/home-demo-01/status-node3.json.

Example second client on Laptop 1 (substitute the actual controller address):

```powershell
python -m physical_testbed.flower_tls supernode --certificates C:/DualLoopTLS/node1 --superlink 192.168.1.10:8000 --partition 1 --node-id client1 --status runs/home-demo-01/status-node1.json --port 9095
```

Submit on Laptop 1:

```powershell
flwr run flowerapp home-tls --run-config "num-partitions=6 min-training-clients=6 min-agreeing-peers=2 num-rounds=10" --stream
```

min-training-clients controls Flower participation; min-agreeing-peers controls
the number of distinct Raft status sources. The example waits for six clients,
so it is a healthy-load trial, not a client-failure availability configuration.
Set the agreement threshold to the majority of the fixed Raft membership.
Raft membership and voting rules are not changed by Flower client counts.

## Limits

Status sources are client-reported, not signed quorum certificates. This protects
against accidental duplicate counting, not malicious client identity claims.
The strategy does not validate an authoritative voter allowlist, freshness of
status files, or client admission. Use trusted private test networks until these
are implemented. Random client sampling may fail to cover enough distinct voters;
placement-aware sampling is not implemented. Remote standalone clients still need
a trustworthy way to obtain Raft evidence; this procedure uses colocated clients.
Training/evaluation still uses synthetic shards. A real six-client run has not
been executed here. Upgrade the packaged ClientApp and ServerApp together.
