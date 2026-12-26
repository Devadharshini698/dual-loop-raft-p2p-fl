"""Regression checks for isolated validation evidence and the manifest relay."""
import json
from dataclasses import replace

import pytest

from physical_testbed.config import LabConfig, NodeSpec, node_state_dir
from physical_testbed.multi_host import exchange, pending_requests, publish
from physical_testbed.store import EvidenceLogger


def lab(tmp_path):
    return LabConfig("validation", tuple(NodeSpec(f"node{i}", "127.0.0.1", 9100 + i, i, "lo")
                                         for i in range(3)), state_root=str(tmp_path),
                     isolate_run=True, validation_manifest=True)


def test_manifest_exchange_is_run_scoped_and_retry_safe(tmp_path):
    config = lab(tmp_path)
    peer = config.nodes[0].node_id
    root = node_state_dir(config, "trial", peer)
    state = dict(log=[], commit_index=-1)
    publish(root / f"{peer}.json", state)
    manifest = dict(type="flower_round", session="trial", round=1, contributions=[])
    assert exchange(config, "trial", peer, [manifest, manifest]) == state
    assert len(list((root / "inbox").glob("*.json"))) == 1
    with pytest.raises(ValueError, match="does not belong"):
        exchange(config, "trial", peer, [dict(manifest, session="another-run")])
    with pytest.raises(ValueError, match="conflicting"):
        exchange(config, "trial", peer, [dict(manifest, contributions=["different"])])
    assert exchange(config, "trial", peer, [manifest]) == state
    assert root != node_state_dir(config, "other", peer)
    assert root != node_state_dir(config, "trial", config.nodes[1].node_id)
    with pytest.raises(ValueError, match="run-scoped"):
        replace(config, isolate_run=False).validate()


def test_relay_stops_forwarding_only_after_commit_index_covers_manifest(tmp_path):
    manifest = dict(type="flower_round", session="trial", round=1)
    publish(tmp_path / "flower-inbox" / "request.json", manifest)
    mirror = tmp_path / "raft-mirror" / "node1.json"
    publish(mirror, dict(log=[[1, manifest]], commit_index=-1))
    assert pending_requests(tmp_path) == [manifest]
    publish(mirror, dict(log=[[1, manifest]], commit_index=0))
    assert pending_requests(tmp_path) == []


def test_evidence_labels_sequence_and_restart_incarnation(tmp_path):
    log = tmp_path / "peer.jsonl"
    logger = EvidenceLogger(log, "trial", "node1", boot_id=1)
    logger.write("node_started", 0)
    logger.write("status", 100)
    EvidenceLogger(log, "trial", "node1", boot_id=2).write("node_started", 0)
    events = [json.loads(line) for line in log.read_text().splitlines()]
    assert [r["sequence"] for r in events] == [0, 1, 0]
    assert [r["boot_id"] for r in events] == [1, 1, 2]
    assert events[0]["stream_id"] == events[1]["stream_id"] != events[2]["stream_id"]
