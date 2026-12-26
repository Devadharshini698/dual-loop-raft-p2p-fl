"""Counterfactual tests for split isolation and causal information flow."""
import numpy as np
import pytest

from src.core.types import FaultEvent, FaultType
from src.evaluation_protocol import derive_protocol_dataset, prequential
from src.fault_stream import stream
from src.fl.p2p_fl_task import P2PFLTask, make_non_iid_shards
from src.matched_metrics import detector_series, scores
from src.ml.crash_calibration import CrashCalibrator
from src.ml.fast_loop import FastLoopNodeEngine, SplitFailureClassifier
from src.ml.self_labeler import FailureLabel, ResolvedLabel
from src.recovery_replay import RecoveryTrial, Trace


def test_native_client_partitions_are_deterministic_disjoint_and_non_iid(tmp_path):
    pytest.importorskip("flwr")
    from flowerapp.dual_loop_flower.client_app import PhysicalFlowerClient, partitions
    seen = set()
    for peer in range(5):
        data = partitions(peer, 5, 90, 6, 42)
        for split, (x, y) in data.items():
            x2, y2 = partitions(peer, 5, 90, 6, 42)[split]
            np.testing.assert_array_equal(x, x2)
            np.testing.assert_array_equal(y, y2)
            assert len(y) == (90 if split == "train" else 30)
            assert np.bincount(y, minlength=3).argmax() == peer % 3
            rows = {tuple(row) for row in x}
            assert len(rows) == len(x) and rows.isdisjoint(seen)
            seen.update(rows)
        client = PhysicalFlowerClient(*data["train"], str(peer), str(tmp_path/"status"),
                                      validation=data["validation"], test=data["test"])
        params = client.get_parameters()
        before = client.fit(params, {})[0]
        for split in ("validation", "test"):
            _, count, metrics = client.evaluate(params, {"split": split})
            assert count == len(data[split][1])
            assert metrics["accuracy"] == np.mean(data[split][1] == 0)
            assert metrics["split"] == split
            data[split][1][:] = 1
        for a, b in zip(before, client.fit(params, {})[0], strict=True):
            np.testing.assert_array_equal(a, b)
        with pytest.raises(ValueError):
            client.evaluate(params, {"split": "train"})
        with pytest.raises(ValueError, match="overlapping"):
            PhysicalFlowerClient(*data["train"], str(peer), "", validation=data["train"], test=data["test"])


def test_native_server_reserves_test_for_final_round():
    pytest.importorskip("flwr")
    from types import SimpleNamespace
    from flowerapp.dual_loop_flower.server_app import server_fn, aggregate_accuracy
    cfg = {"num-rounds": 3, "min-agreeing-peers": 3, "learning-rate": .2, "local-epochs": 2}
    strategy = server_fn(SimpleNamespace(run_config=cfg)).strategy
    assert [strategy.on_evaluate_config_fn(i)["split"] for i in (1, 2, 3)] == [
        "validation", "validation", "test"]
    cfg.update({"num-rounds": 1, "final-test": False})
    assert server_fn(SimpleNamespace(run_config=cfg)).strategy.on_evaluate_config_fn(1)["split"] == "validation"
    with pytest.raises(ValueError, match="mixed"):
        aggregate_accuracy([(1, {"split": "test"}), (1, {"split": "validation"})])


def sdk_rounds(tmp_path):
    """Exercise Flower's public fit/evaluate messages with a fixed local status fixture."""
    import json
    from types import SimpleNamespace
    from flwr.common import FitIns, EvaluateIns, ndarrays_to_parameters
    from flowerapp.dual_loop_flower.client_app import client_fn
    from flowerapp.dual_loop_flower.server_app import server_fn
    cfg = {"num-rounds": 2, "min-agreeing-peers": 3, "learning-rate": .2, "local-epochs": 2,
           "num-partitions": 5, "feature-count": 6, "samples-per-peer": 90, "seed": 42}
    strategy = server_fn(SimpleNamespace(run_config=cfg)).strategy
    clients = []
    for i in range(5):
        path = tmp_path / f"status-{i}.json"
        path.write_text(json.dumps(dict(node_id=str(i), term=1, leader_id="0")), encoding="utf8")
        config = {"partition-id": i, "raft-status-path": str(path)}
        clients.append(client_fn(SimpleNamespace(run_config=cfg, node_config=config)))
    params = ndarrays_to_parameters([np.zeros((6, 3)), np.zeros(3)])
    results = []
    for step in (1, 2):
        fit = FitIns(params, strategy.on_fit_config_fn(step))
        updates = [(None, c.fit(fit)) for c in clients]
        params, metrics = strategy.aggregate_fit(step, updates, [])
        assert metrics["accepted_updates"] == 5 and all(r.num_examples == 90 for _, r in updates)
        evaluation = EvaluateIns(params, strategy.on_evaluate_config_fn(step))
        checks = [(None, c.evaluate(evaluation)) for c in clients]
        loss, metrics = strategy.aggregate_evaluate(step, checks, [])
        results.append(dict(round=step, samples=sum(r.num_examples for _, r in checks), loss=loss, **metrics))
    return results


def test_flower_sdk_rounds_use_distinct_evaluation_sets(tmp_path):
    pytest.importorskip("flwr")
    rows = sdk_rounds(tmp_path)
    assert [row["split"] for row in rows] == ["validation", "test"]
    assert all(row["samples"] == 150 and 0 <= row["accuracy"] <= 1 for row in rows)


def test_simulated_workload_test_labels_cannot_change_updates_or_validation():
    first = P2PFLTask(*make_non_iid_shards(seed=123))
    second = P2PFLTask(*make_non_iid_shards(seed=123))
    second.test[1][:] = (second.test[1] + 1) % 3
    for task in (first, second):
        for _ in range(3):
            task.run_round()
    assert first.receipts.version == second.receipts.version
    assert first.metrics.round_accuracy == second.metrics.round_accuracy
    assert first.metrics.virtual_time_to_target_ms == second.metrics.virtual_time_to_target_ms
    assert first.test_accuracy() != second.test_accuracy()


def test_protocol_dataset_split_identity_and_training_interface():
    splits = [derive_protocol_dataset(30, "A", 18, split=name)
              for name in ("train", "validation", "test", "adapt")]
    ids = set()
    for data in splits:
        assert ids.isdisjoint(data.sample_ids)
        ids.update(data.sample_ids)
        assert len(data.training()) == 2 and data.training()[1] is data.labels
        assert not data.features.flags.writeable
    assert len(ids) == 120
    assert derive_protocol_dataset(30, "A", 18).sample_ids == splits[0].sample_ids


def test_hidden_fault_state_cannot_change_identical_observations(monkeypatch):
    import src.fault_stream as simulation
    original = stream(9, "restart")
    monkeypatch.setattr(simulation, "scoring_state", lambda *_: FailureLabel.LINK_FAILURE)
    changed = stream(9, "restart")
    assert original[3] != changed[3]
    for left, right in zip(original[0], changed[0], strict=True):
        assert not {"down", "fault", "truth", "crashed", "future"} & left.keys()
        np.testing.assert_array_equal(left["vector"], right["vector"])
        with pytest.raises(TypeError):
            left["down"] = True
    assert [x.label for x in original[1]] == [x.label for x in changed[1]]
    assert detector_series(*original[:2], 9) == detector_series(*changed[:2], 9)


def test_future_fault_does_not_change_prefix_or_prediction():
    def future(net):
        net.add_fault(FaultEvent(8000, 9000, FaultType.NODE_CRASH, ("leader",)))
    def clear(net):
        return None
    a, b = [stream(91, "custom", plan=plan) for plan in (future, clear)]
    for x, y in zip(a[0][:80], b[0][:80], strict=True):
        np.testing.assert_array_equal(x["vector"], y["vector"])
    assert a[3][80] != b[3][80]
    assert detector_series(*a[:2], 91)["Online"][:80] == detector_series(*b[:2], 91)["Online"][:80]


def test_prequential_prediction_precedes_resolution_and_excludes_unresolved():
    vector = np.ones(10)
    samples = [dict(time=i, vector=vector) for i in range(4)]
    def run(cause):
        labels = [ResolvedLabel(0, 2, "a", vector, cause, 1.0),
                  ResolvedLabel(1, 3, "b", vector, FailureLabel.UNRESOLVED, .1),
                  ResolvedLabel(3, 10, "c", vector, FailureLabel.CRASH, 1.)]
        engine = FastLoopNodeEngine(SplitFailureClassifier(seed=1))
        predictions, counts = [], []
        for result in prequential(engine, samples, labels):
            predictions.append(result)
            counts.append(engine.trained_labels)
        assert counts == [0, 0, 0, 1] and engine.trained_labels == 1
        return np.array(predictions)
    a, b = run(FailureLabel.CRASH), run(FailureLabel.LINK_FAILURE)
    np.testing.assert_array_equal(a[:3], b[:3])
    assert not np.array_equal(a[3], b[3])


def test_recovery_planner_uses_local_evidence_only():
    control, trial = [RecoveryTrial(Trace.generate(97, "link", False), "current_gate",
                                    SplitFailureClassifier()) for _ in range(2)]
    for item in (control, trial):
        item.interrupt()
    trial.start -= 200
    trial.net.crashed.add(trial.original.node_id)
    trial.trace = Trace.generate(97, "crash", False)
    np.testing.assert_array_equal(trial.decision_features(), control.decision_features())
    assert trial.suspected_at == trial.last_direct + 2 * trial.observer.heartbeat_interval_ms


def test_native_learner_logs_prediction_before_delayed_training():
    from types import SimpleNamespace
    from physical_testbed.learning import PhysicalLearningLoop
    from src.core.clock_network import VirtualClock
    from src.core.types import Message, MessageType
    events = []
    logger = SimpleNamespace(write=lambda name, now, **data: events.append((name, now, data)))
    node = SimpleNamespace(role=SimpleNamespace(name="FOLLOWER"), leader_id="a",
                           peers=["a", "b", "c", "d"], peer_heard_map={"a": 0},
                           peer_boot_ids={"a": 1}, peer_log_indices={}, current_term=1,
                           log=[], query_witnesses=lambda *_: None, physical_witness_reports=[])
    clock = VirtualClock()
    loop = PhysicalLearningLoop(node, clock, logger, 100)
    clock.advance_to(300)
    loop._observe_silence(clock.now_ms)
    assert events[0][0] == "observation" and not events[0][2]["received"]
    assert events[1][0] == "suspicion_started" and events[1][2]["prior_updates"] == 0
    assert sum(events[1][2]["prediction"]) == pytest.approx(1)
    clock.advance_to(600)
    loop.observe_message(Message("a", "b", 1, MessageType.HEARTBEAT, boot_id=2))
    assert events[2][0] == "observation" and events[2][2]["received"]
    assert events[3][0] == "label_resolved" and events[3][2]["label"] == "CRASH"
    assert events[3][2]["features"] == events[1][2]["features"]
    assert loop.fast_engine.trained_labels == 1


def test_three_class_scores_and_abstention():
    result = scores([0, 0, 1, 1, 2, 2], [0, 2, 1, -1, 2, 2])
    assert result["matrix"] == [[1, 0, 1, 0], [0, 1, 0, 1], [0, 0, 2, 0]]
    assert result["macro_f1"] == pytest.approx((2/3 + 2/3 + 4/5)/3)
    assert result["classes"][2]["recall"] == 1
    assert result["classes"][2]["precision"] == pytest.approx(2/3)
    with pytest.raises(ValueError):
        scores([-1], [0])


def test_calibration_rejects_test_and_reused_seeds():
    cal = CrashCalibrator()
    visible = [dict(received=False, alive=0, replies=3)]
    cal.fit_trace([.6], visible, [1], seed=5, split="validation")
    before = cal.count.copy()
    with pytest.raises(ValueError):
        cal.fit_trace([.6], visible, [0], seed=8, split="test")
    with pytest.raises(ValueError):
        cal.fit_trace([.6], visible, [0], seed=5, split="validation")
    with pytest.raises(ValueError):
        cal.check_holdout(5)
    cal.check_holdout(8)
    cal(np.array([.6]), visible)
    np.testing.assert_array_equal(cal.count, before)
