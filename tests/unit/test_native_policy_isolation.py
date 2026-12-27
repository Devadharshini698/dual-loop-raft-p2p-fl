"""Treatment-isolation checks for native recovery policy comparisons."""
from types import SimpleNamespace

import numpy as np

from physical_testbed.config import LabConfig, NodeSpec
from physical_testbed.learning import PhysicalLearningLoop
from physical_testbed.runtime import PhysicalNodeRuntime
from src.core.clock_network import VirtualClock
from src.core.types import Role
from src.ml.self_labeler import FailureLabel, ResolvedLabel


def make_loop(policy="ml", share=True):
    events = []
    clock = VirtualClock()
    node = SimpleNamespace(current_term=4, role=Role.FOLLOWER, leader_id="leader",
                           _election_epoch=7)
    logger = SimpleNamespace(write=lambda name, now, **fields: events.append((name, fields)))
    config = SimpleNamespace(recovery_policy=policy, share_encoder=share)
    return PhysicalLearningLoop(node, clock, logger, 100, config=config), events


def test_standard_policy_has_no_periodic_learning_or_telemetry():
    loop, events = make_loop("standard")
    loop.start()
    loop.clock.advance_to(1000)
    assert not loop._active
    assert not loop.clock._queue
    assert not events
    assert loop.fast_engine.trained_labels == 0
    assert not loop.labeler.pending_suspicions


def test_standard_native_runtime_leaves_telemetry_hooks_unset(tmp_path, monkeypatch):
    import physical_testbed.runtime as native_runtime

    class Network:
        def __init__(self, node_id, addresses, clock, boot_id, security=None):
            self.boot_ids = {node_id: boot_id}
            self.crashed = set()
            self.on_send = self.on_receive = None

        def register(self, *_args):
            pass

    monkeypatch.setattr(native_runtime, "UdpRaftNetwork", Network)
    nodes = tuple(NodeSpec(f"n{i}", "127.0.0.1", 30000 + i, i, "lo")
                  for i in range(3))
    config = LabConfig("isolation", nodes, state_root=str(tmp_path / "state"),
                       evidence_root=str(tmp_path / "evidence"), recovery_policy="standard")
    runtime = PhysicalNodeRuntime(config, "n0", "standard")
    try:
        assert runtime.node.protocol_observer is None
        assert runtime.network.on_send is None
        assert runtime.network.on_receive is None
    finally:
        runtime.clock.close()


def test_witness_positive_response_uses_rule_without_ml(monkeypatch):
    loop, events = make_loop("witness")
    scheduled = []
    loop.node.schedule_follower_timeout = lambda peer, term, remaining: scheduled.append(
        (peer, term, remaining))
    loop.telemetry.last["leader"] = 0
    vector = np.zeros(10)
    loop.labeler.suspect(50, "leader", vector, 1)
    loop.clock.advance_to(100)

    def unexpected(*_args):
        raise AssertionError("witness policy must not infer or train with ML")

    monkeypatch.setattr(loop.fast_engine.classifier, "predict_proba", unexpected)
    monkeypatch.setattr(loop.learner, "train", unexpected)
    loop._predict("leader", vector, confirmed=True)
    resolved = ResolvedLabel(50, 100, "leader", vector, FailureLabel.LINK_FAILURE, .8)
    loop._train_and_log(resolved)

    assert scheduled == [("leader", 4, 275.)]
    prediction = [fields for name, fields in events if name == "prediction"][0]
    assert prediction["planner"] == "witness"
    assert prediction["prediction"] is None and prediction["timer_applied"]
    assert not loop.fast_engine.trained_labels
    assert [fields for name, fields in events if name == "label_resolved"][0]["trained"] is False


def test_local_and_shared_ml_differ_only_in_encoder_exchange(monkeypatch):
    local, _ = make_loop("ml", share=False)
    shared, _ = make_loop("ml", share=True)
    calls = []
    monkeypatch.setattr(local.exchange, "tick", lambda: calls.append("local"))
    monkeypatch.setattr(shared.exchange, "tick", lambda: calls.append("shared"))
    for loop in (local, shared):
        loop.start()
        loop.clock.advance_to(50)
    assert calls == ["shared"]

    vector = np.zeros(10)
    resolved = ResolvedLabel(0, 50, "leader", vector, FailureLabel.CRASH, .8)
    for loop in (local, shared):
        loop._train_and_log(resolved)
    assert local.fast_engine.trained_labels == shared.fast_engine.trained_labels == 1
    for key, weights in local.fast_engine.classifier.get_encoder_weights().items():
        np.testing.assert_array_equal(weights, shared.fast_engine.classifier.get_encoder_weights()[key])
