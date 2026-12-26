"""Regression checks for shared workload, safety and benchmark accounting."""
import numpy as np
import pytest

from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import METHODS, TRAIN_SEEDS, VALIDATION_SEEDS, PILOT_SEEDS
from src.baselines.benchmark_metrics import aggregate, latency, paired
from src.baselines.benchmark_training import decode, payload, copies
from src.baselines.benchmark_wire import packet_size
from src.core.types import Message, MessageType
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.online import OnlineLearner


def method(name):
    return next(m for m in METHODS if m.name == name)


def test_disjoint_partitions_and_incremental_replication():
    assert not set(TRAIN_SEEDS) & set(VALIDATION_SEEDS)
    assert not set(VALIDATION_SEEDS) & set(PILOT_SEEDS)
    assert not set(TRAIN_SEEDS) & set(PILOT_SEEDS)
    trial = Trial(9010, "crash", method("standard"))
    assert all(n.replication and n.replication.batch_size == 16 for n in trial.nodes.values())
    assert all(n.timeout_planner is None for n in trial.nodes.values())


def test_paired_trial_preserves_schedule_and_reference():
    rows = [Trial(9010, "partial", method(name)).run()
            for name in ("standard", "adaptive_rtt", "phi", "lifeguard", "witness", "evidence_guard")]
    assert len({r["schedule_id"] for r in rows}) == 1
    assert len({r["workload"]["reference_digest"] for r in rows}) == 1
    assert all(r["prefix_consistent"] for r in rows)
    assert all(r["workload"]["duplicate_applications"] == 0 for r in rows)
    for row in rows:
        if row["status"] == "complete":
            assert row["workload"]["exact_model"]
        traffic = row["traffic"]
        assert traffic["total_bytes"] == sum(traffic[k] for k in
                                              ("protocol_bytes", "application_bytes", "ml_bytes"))
        assert row["accounting"]["transmitted"] == sum(row["messages"].values())
        assert row["elections"] == len(row["votes"])
    assert rows[0] == Trial(9010, "partial", method("standard")).run()


def test_checkpoint_interruption_uses_committed_recovery():
    row = Trial(9010, "checkpoint", method("standard")).run()
    work = row["workload"]
    assert work["stage_at_fault"]["pending_checkpoint"]
    assert work["cancelled_checkpoints"] == 1
    assert work["fits"] == 5 and work["repeated_fits"] == 0
    assert work["digest"] == work["reference_digest"]


def test_witness_advice_does_not_slide_deadline_across_duplicate_attempts():
    trial = Trial(9010, "partial", method("witness"))
    monitor = trial.monitors[trial.observer]
    node = monitor.node
    assert monitor.target == node.leader_id
    deadline = monitor.last + 375.
    written = []
    node.schedule_follower_timeout = lambda leader, term, delay: written.append((
        leader, term, trial.clock.now_ms + delay))
    monitor.extend({"positive": 1})
    trial.clock.advance_to(trial.clock.now_ms + 5)
    monitor.extend({"positive": 1})
    assert written == [(node.leader_id, node.current_term, deadline)] * 2
    trial.clock.advance_to(deadline)
    expired = {"positive": 1}
    monitor.last = deadline - 375.
    monitor.extend(expired)
    assert expired["reason"] == "expired" and len(written) == 2


def test_failure_and_tail_denominators():
    row = Trial(9010, "crash", method("standard")).run()
    row.update(cpu_s=0., peak_bytes=None)
    error = dict(seed=9011, case="crash", method="standard", status="error", cpu_s=0.)
    result = aggregate([row, error])
    assert result["trials"] == 2 and result["completed"] == 1
    assert result["status"]["error"] == 1
    assert result["recovery"]["n"] == 1 and result["recovery"]["p95_ms"] is None
    assert latency([1]*99)["p99_ms"] is None
    assert latency([1]*100)["p99_ms"] == 1
    with pytest.raises(ValueError):
        paired([row, dict(row, method="other", schedule_id="wrong")], "standard", "other")


def test_encoder_transport_separates_payload_and_envelope():
    weights = FastLoopNodeEngine().classifier.get_encoder_weights()
    for mode in ("original", "lossless", "int16"):
        value = payload(weights, mode)
        decoded = decode(value, weights)
        for k in weights:
            if mode != "int16":
                np.testing.assert_array_equal(decoded[k], weights[k])
            else:
                assert np.max(np.abs(decoded[k]-weights[k])) <= np.max(abs(weights[k])) / 32767
        message = Message("a", "b", 1, MessageType.HEARTBEAT,
                          payload={"entries": [(1, dict(value, type="encoder_version"))]})
        protocol, ml, client = packet_size(message)
        assert protocol > 28 and ml > 0 and client == 0
        report = Message("a", "b", 1, MessageType.ENCODER_REPORT, payload=value)
        assert packet_size(report)[0] == 0 and packet_size(report)[1] > 0


def test_each_trial_has_independent_local_weights_and_history():
    learner = OnlineLearner(FastLoopNodeEngine())
    a, b = copies([learner, learner])
    vector = np.ones(10)
    a.train(vector, 1, .9)
    assert not np.array_equal(a.engine.classifier.predict_proba(vector),
                              b.engine.classifier.predict_proba(vector))
    assert b.engine.trained_labels == learner.engine.trained_labels == 0


def test_ambiguous_crash_evidence_cannot_authorize_ml():
    learners = [OnlineLearner(FastLoopNodeEngine()) for _ in range(5)]
    row = Trial(9010, "crash", method("local"), learners).run()
    assert row["decisions"]
    assert all(not e["action"] and e["reason"] == "classifier_not_ready" for e in row["decisions"])
