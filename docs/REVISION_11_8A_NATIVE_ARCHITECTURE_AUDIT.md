# Native Flower contribution lifecycle

The Flower ServerApp owns aggregation. Independent UDP Raft processes authorize the manifest. A leadership change can change which peer proposes it. ServerApp execution and checkpoint resubmission have separate lifecycles.

1. RaftGatedFedAvg.configure_fit attaches session, logical round and digest of the distributed base parameters.
2. PhysicalFlowerClient.fit trains on its own partition, computes the base digest from the received parameters, reads its local Raft status and returns its two trained tensors, example count and contributor metadata.
3. Flower collects the fit responses. RaftGatedFedAvg.aggregate_fit first checks round order and looks for an already staged manifest. For a fresh round it deduplicates results and validates shapes, payloads, contributor and context. It checks distinct voter views, accepted term, leader and minimum participation.
4. ManifestCommit.stage persists the selected records and tensors. _complete_manifest reconstructs the weighted aggregate **before** requesting authorization. ManifestCommit.authorize waits for the matching entry in a committed Raft prefix. RoundCheckpoint.save then atomically records the checkpoint and completed round with receipts in SQLite.
5. A staged record is insufficient for a durable ACK. An ACK lookup must match the original contributor, contribution identity and payload digest in the completed-round journal. Waiting inside fit for checkpoint completion would deadlock collection.

The integration point for relayed tensors is before fresh-round deduplication inside aggregate_fit. Once a manifest has been staged, that manifest fixes membership. Adapter-enabled clients must return only a control response through ordinary Flower so the original tensors can arrive exclusively through the selected application channel. Transported observations of a voter still count once per distinct voter.

Inspected client_app.py, server_app.py, receipts.py, manifest_commit.py and checkpoint.py in flowerapp/dual_loop_flower, physical_testbed/flower_manifest.py, and the 11.7 handoff. The SQLite staging and checkpoint database lives on the coordinator host.
