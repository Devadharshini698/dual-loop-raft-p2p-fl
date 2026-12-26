"""Scientific and safety checks for optional selective learning."""
import numpy as np
import pytest

from src.calibration_training import online
from src.fl.planner_gate import ProvisionalLeaderGate, SafeRaftPlanner
from src.fl.recovery import begin_recovery
from src.ml.calibration import fit_temperature, temperature_scale
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.online import LearningOptions, OnlineLearner
from src.ml.selective_metrics import classification, selective
from src.ml.self_labeler import FailureLabel, ProtocolSelfLabeler
from src.recovery_replay import RecoveryTrial, Trace
from src.selective_recovery import select_link_threshold


def labeler(lag=0., **options):
    model = ProtocolSelfLabeler(require_confirmation=True, **options)
    x = np.zeros(10)
    x[9] = lag
    model.suspect(100, "leader", x, 1, expected_witnesses=3)
    return model


def test_coverage_age_and_health_bound_witness_weight():
    def single(lag, age):
        return labeler(lag).observe_witness(101, "leader", "a", True, True, 1, age_ms=age).confidence_weight
    assert single(0, 0) <= .4
    assert single(.8, 0) < single(0, 0)
    assert single(0, 140) < single(0, 0)
    many = labeler()
    for witness in "abc":
        many.observe_witness(101, "leader", witness, True, True, 1, defer=True)
    assert single(0, 0) < many.resolve_witnesses(101, "leader").confidence_weight <= .865


def test_witness_support_must_be_distinct_consistent_and_current():
    model = labeler(min_witnesses=2)
    for _ in range(2):
        assert model.observe_witness(110, "leader", "a", True, True, 1) is None
    assert model.observe_witness(120, "leader", "b", True, True, 1, age_ms=201) is None
    assert model.observe_witness(311, "leader", "c", True, True, 1) is None
    model.observe_witness(312, "leader", "b", True, False, None)
    assert model.observe_witness(313, "leader", "a", True, True, 1) is None
    assert model.expire(2100)[0].label == FailureLabel.UNRESOLVED
    assert not model.training_labels


def test_confirmation_required_even_when_every_witness_reports_silence():
    model = labeler()
    for peer in "abc":
        model.observe_witness(2090, "leader", peer, True, False, None)
    assert model.expire(2100)[0].label == FailureLabel.UNRESOLVED


def test_learning_uses_only_prior_resolved_evidence():
    def run(label):
        learner = OnlineLearner(FastLoopNodeEngine(), LearningOptions(True, 2))
        records = [dict(started_ms=i, resolved_ms=i if i != 0 else 2, label=label if not i else 0,
                        features=np.ones(10), weight=.8) for i in range(4)]
        logs = online(learner, records)
        return logs, learner
    a, learner = run(1)
    b, _ = run(2)
    assert a[:3] == b[:3]
    assert a[3]["prediction"] != b[3]["prediction"]
    assert [row["updates"] for row in a] == [0, 0, 1, 3]
    assert learner.replays == 1 and learner.engine.trained_labels == 4
    assert learner.engine.class_counts.tolist() == [3, 1, 0]
    assert not learner.engine.is_ready


def test_replay_bounds_and_readiness_exclude_extra_optimizer_steps():
    learner = OnlineLearner(FastLoopNodeEngine(), LearningOptions(True, 2))
    for label in [0, 0, 1, 0, 2, 0, 0]:
        learner.train(np.ones(10), label, .8)
    assert all(len(rows) <= 2 for rows in learner.history)
    assert learner.engine.trained_labels == 7
    assert learner.weight(0, .8) < learner.weight(1, .8)
    assert not learner.engine.is_ready
    with pytest.raises(ValueError):
        learner.train(np.ones(10), -1, 1.)
    with pytest.raises(ValueError):
        LearningOptions(replay_per_class=33)


def test_calibration_split_and_temperature_are_isolated():
    p = np.array([[.9, .05, .05], [.1, .8, .1], [.3, .3, .4]])
    y = np.array([0, 2, 1])
    fitted = fit_temperature(p, y, split="validation", seeds=[4], training_seeds=[3])
    scaled = fitted.transform(p, [5])
    assert np.array_equal(p.argmax(axis=1), scaled.argmax(axis=1))
    assert np.allclose(scaled.sum(axis=1), 1)
    with pytest.raises(ValueError):
        fitted.transform(p, [4])
    with pytest.raises(ValueError):
        fit_temperature(p, y, split="test", seeds=[5])
    with pytest.raises(ValueError):
        fit_temperature(p, y, split="validation", seeds=[3], training_seeds=[3])
    with pytest.raises(ValueError):
        temperature_scale(p, 0)
    with pytest.raises(ValueError):
        select_link_threshold([], [], 1., split="test", seeds=[5], forbidden=[3])


def test_multiclass_brier_reliability_and_zero_coverage():
    p = np.eye(3)
    scores = classification([0, 1, 2], p)
    assert scores["brier"] == scores["reliability"]["ece"] == 0
    assert scores["balanced_accuracy"] == 1.
    assert scores["reliability"]["bins"][-1]["count"] == 3
    empty = selective([0, 1, 2], [-1, -1, -1])
    assert empty["coverage"] == 0 and empty["risk"] is None
    assert selective([0, 1, 2], [1, -1, 2])["risk"] == .5


def test_ambiguous_or_low_confidence_fallback_preserves_existing_timer():
    trial = RecoveryTrial(Trace.generate(41, "link", False), "current_gate")
    node = trial.observer
    gate = ProvisionalLeaderGate(SafeRaftPlanner(40, 20, 5))
    for scores, evidence in (([.05, .90, .05], False), ([.55, .40, .05], True)):
        epoch = node._election_epoch
        decision = begin_recovery(node, gate, np.asarray(scores), True, .4, evidence=evidence)
        assert decision.mode == "fallback"
        assert epoch == node._election_epoch and not gate.state.active
    decision = gate.planner.plan(np.array([.75, .20, .05]), True, .4, 1, thresholds=(.8, .6))
    assert decision.mode == "fallback"
