# Flower TLS on three Windows laptops

This optional launcher uses Flower 1.40's server-authenticated TLS flags for
SuperLink and each SuperNode Runtime API. It never adds --insecure. It is not
SuperNode authorization or mutual TLS; admission control remains pending.
Certificate loading validates PEM files and key pairing locally. Actual chain,
expiry and hostname verification happens when TLS connections are established.

## Generate a private test certificate set

Finish home.three-node.json with the actual LAN addresses first. On Laptop 1:

```powershell
python -m physical_testbed.generate_tls --config physical_testbed/configs/home.three-node.json --output C:/DualLoopTLS
```

The destination must be new. The generator makes distinct keys for superlink,
node1, node2 and node3. Certificates contain the configured LAN address plus
localhost and 127.0.0.1 for local runtime connections. They expire in 30 days.
No real deployment certificates have been created by the implementation work.

Keep superlink/ and node1/ on Laptop 1. Securely transfer only node2/ to Laptop 2
and node3/ to Laptop 3. Restrict private-key Windows ACLs to the service account.
Do not commit keys or put them in evidence archives. All folders contain the same
public ca.pem. Use an institutional PKI and managed rotation for production.

## Laptop 1: stop the old SuperLink, then launch TLS

```powershell
python -m physical_testbed.flower_tls superlink --certificates C:/DualLoopTLS/superlink --database state/flower.db
```

This uses the bounded restart supervisor. A database does not restore interrupted
training rounds or provide host failover. TCP 8000 must be reachable from the
other laptops on the private network.

## Each laptop: start Raft, then its SuperNode

Example for Laptop 1 (replace 192.168.1.10 with the controller address):

```powershell
python -m physical_testbed.flower_tls supernode --certificates C:/DualLoopTLS/node1 --superlink 192.168.1.10:8000 --partition 0 --node-id node1 --status runs/home-demo-01/status-node1.json
```

Laptop 2 uses node2, partition 1 and status-node2.json. Laptop 3 uses node3,
partition 2 and status-node3.json. Runtime APIs bind only to local loopback.
Use the same Python environment containing Flower 1.40 and cryptography.

## Submit from Laptop 1

Find the Flower config path with `flwr config list`. Add this new profile:

```toml
[superlink.home-tls]
address = "127.0.0.1:8000"
root-certificates = "C:/DualLoopTLS/superlink/ca.pem"
```

Do not add insecure=true. Then:

```powershell
flwr run flowerapp home-tls --run-config "num-partitions=3 min-agreeing-peers=2 num-rounds=10" --stream
```

Accept only successful connections and completed rounds without certificate
errors. Never bypass verification to fix an address mismatch: regenerate the
test certificates with the actual address instead. This three-laptop TLS run
has not yet been executed here.

Reference: https://flower.ai/docs/framework/how-to-enable-tls-connections.html
