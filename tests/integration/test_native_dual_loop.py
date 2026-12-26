"""Unit boundaries for the native adapter. The process trial uses real UDP separately."""
from types import SimpleNamespace

import numpy as np
import pytest

from physical_testbed.learning import PhysicalLearningLoop
from physical_testbed.native_encoder import INITIAL, make_report, parse_report, version
from physical_testbed.runtime import DurableRaftNode
from physical_testbed.store import StableStateStore
from src.core.clock_network import VirtualClock
from src.core.types import LogEntry, Message, MessageType, Role
from src.ml.features import TelemetryExtractor


def local_peer(tmp_path):
    clock = VirtualClock()
    sent, events = [], []
    network = SimpleNamespace(boot_ids={"a": 1}, crashed=set(),
                              register=lambda *args: None, send=sent.append)
    store = StableStateStore(tmp_path / "node1.json")
    node = DurableRaftNode("a", ["b", "c", "d", "e"], clock, network, state_store=store)
    logger = SimpleNamespace(write=lambda name, now, **data: events.append((name, data)))
    loop = PhysicalLearningLoop(node, clock, logger, 100)
    node.learning, node.protocol_observer = loop, loop.observe_message
    return node, loop, sent, events


def heartbeat(node, request, boot=1):
    body = dict(protocol=2, request=request, prev_index=-1, prev_term=0, leader_commit=-1, entries=[])
    node.receive(Message("b", "a", 1, MessageType.HEARTBEAT, boot_id=boot, payload=body))


def test_missing_measurement_and_measured_zero_are_distinct():
    features = TelemetryExtractor()
    missing = features.observe("a", 10, rtt_ms=None, local_health_lag_ms=None, track_missing=True)
    zero = features.observe("b", 10, rtt_ms=0, local_health_lag_ms=0, track_missing=True)
    assert np.array_equal(missing, zero)
    assert not features.availability("a")[2] and features.availability("b")[2]
    assert not features.availability("a")[9] and features.availability("b")[9]
    features.observe("a", 30, rtt_ms=20, track_missing=True)
    assert features.vector("a")[2] == pytest.approx(.2)
    assert not features.availability("a")[3]


def test_old_contact_and_wrong_round_cannot_authorize_advice(tmp_path):
    node, loop, sent, events = local_peer(tmp_path)
    heartbeat(node, 1)
    node.clock.advance_to(100)
    heartbeat(node, 2)
    node.clock.advance_to(300)
    loop._observe_silence(300)
    probe = sent[-1].payload["probe_id"]
    sender = sent[-1].receiver_id
    epoch = node._election_epoch
    body = dict(target="b", observer_boot=node.boot_id, target_boot_id=1, target_alive=True,
                age_ms=200, probe_id=probe + 1)
    node.receive(Message(sender, "a", 1, MessageType.WITNESS_RESP, boot_id=1, payload=body))
    assert not loop.labeler.pending_suspicions["b"].witnesses
    body["probe_id"] = probe
    node.receive(Message(sender, "a", 1, MessageType.WITNESS_RESP, boot_id=1, payload=body))
    assert not loop.fast_engine.trained_labels and epoch == node._election_epoch
    heartbeat(node, 3, boot=2)
    assert loop.fast_engine.class_counts.tolist() == [0, 1, 0]
    assert not loop.fast_engine.is_ready
    assert [e[0] for e in events].index("suspicion_started") < [e[0] for e in events].index("label_resolved")


def test_non_heartbeat_packets_do_not_reset_heartbeat_window(tmp_path):
    node, loop, _, _ = local_peer(tmp_path)
    heartbeat(node, 1)
    node.clock.advance_to(100)
    node.receive(Message("b", "a", 1, MessageType.VOTE_RESP, boot_id=1))
    heartbeat(node, 1)
    assert loop.telemetry.last["b"] == 0
    assert len(loop.features._events["b"]) == 1
    assert not loop.features.availability("b")[2]


def test_unsolicited_future_term_witness_reply_cannot_change_raft_state(tmp_path):
    node, _, _, _ = local_peer(tmp_path)
    heartbeat(node, 1)
    node.query_witnesses("b")
    number, term, boot, _, expected = node.probes.requests["b"]
    sender = next(iter(expected))
    body = dict(target="b", observer_boot=boot, target_boot_id=1, target_alive=True,
                age_ms=10, probe_id=number)
    before = node.current_term, node.role, node.leader_id, node._election_epoch
    node.receive(Message(sender, "a", term + 1, MessageType.WITNESS_RESP, boot_id=1, payload=body))
    assert (node.current_term, node.role, node.leader_id, node._election_epoch) == before
    assert sender in expected
    node.receive(Message(sender, "a", term, MessageType.WITNESS_RESP, boot_id=1, payload=body))
    assert sender not in expected


def test_report_and_checkpoint_obey_committed_version(tmp_path):
    node, loop, _, _ = local_peer(tmp_path)
    heartbeat(node, 1)
    node.clock.advance_to(100)
    heartbeat(node, 2)
    node.clock.advance_to(300)
    loop._observe_silence(300)
    heartbeat(node, 3, boot=2)
    report = make_report(loop.fast_engine, node, INITIAL, loop.samples, loop.confidence)
    for bad in (dict(base="wrong"), dict(samples=0), dict(total=2), dict(drift=float("nan")),
                dict(checksum="bad"), dict(encoder_weights={"W1": []})):
        with pytest.raises(ValueError):
            parse_report({**report, **bad}, "a", node.boot_id, node.current_term, INITIAL)
    # Exercise the local commit boundary with a test log entry, not a network experiment.
    sources = [dict(report, node_id=k) for k in ("a", "b", "c")]
    weights = loop.fast_engine.classifier.get_encoder_weights()
    entry = version(weights, INITIAL, sources)
    node.log.append(LogEntry(1, entry))
    node._persist()
    assert loop.version == INITIAL
    node.commit_index = 0
    node._persist()
    assert loop.version == entry["version_id"]
    _, restored, _, _ = local_peer(tmp_path)
    assert restored.version == loop.version
    assert restored.fast_engine.trained_labels == 1
    assert np.array_equal(restored.fast_engine.classifier.Wh, loop.fast_engine.classifier.Wh)
    assert not restored.fast_engine.is_ready


def test_unresolved_silence_preserves_raft_timeout_without_training(tmp_path):
    node, loop, sent, events = local_peer(tmp_path)
    heartbeat(node, 1)
    node.clock.advance_to(100)
    heartbeat(node, 2)
    node.clock.advance_to(300)
    epoch = node._election_epoch
    loop._observe_silence(300)
    assert epoch == node._election_epoch
    assert [row for name, row in events if name == "suspicion_started"][0]["planner"] == "fallback"
    for msg in sent[-3:]:
        reply = dict(target="b", observer_boot=node.boot_id, target_boot_id=1,
                     target_alive=False, age_ms=300, probe_id=msg.payload["probe_id"])
        node.receive(Message(msg.receiver_id, "a", 1, MessageType.WITNESS_RESP, 1, payload=reply))
    resolved, = loop.labeler.expire(2300)
    loop._train_and_log(resolved)
    assert resolved.label.name == "UNRESOLVED"
    assert loop.fast_engine.trained_labels == 0
    assert epoch == node._election_epoch


def test_learning_packet_cannot_change_term_or_refresh_raft_contact(tmp_path):
    node, loop, _, _ = local_peer(tmp_path)
    heartbeat(node, 1)
    epoch, term = node._election_epoch, node.current_term
    node.clock.advance_to(100)
    node.receive(Message("b", "a", term + 10, MessageType.ENCODER_REPORT, 1))
    assert (node._election_epoch, node.current_term) == (epoch, term)
    assert node.peer_heard_map["b"] == 0
    assert not loop.exchange.reports
    with pytest.raises(ValueError):
        make_report(loop.fast_engine, node, INITIAL, 0, 0)


def test_corrupt_local_checkpoint_disables_advice_without_changing_raft(tmp_path):
    node, loop, _, _ = local_peer(tmp_path)
    loop.store.path.write_text('{"state":{},"checksum":"bad"}')
    other, failed, _, _ = local_peer(tmp_path)
    assert not failed.available and not failed.status()["classifier_ready"]
    assert other.commit_index == node.commit_index
    assert other.role is Role.FOLLOWER


def test_drift_state_is_json_safe():
    from src.ml.fast_loop import FastLoopNodeEngine
    engine = FastLoopNodeEngine()
    for _ in range(engine.detector.window_size):
        engine.train(np.ones(10), 0)
    assert type(engine.drift_detected) is bool
    assert type(engine.is_ready) is bool and not engine.is_ready
