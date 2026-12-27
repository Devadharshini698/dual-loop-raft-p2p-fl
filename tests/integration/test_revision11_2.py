"""Versioned label policy and independent development-population safeguards."""
import numpy as np
from dataclasses import replace
import pytest

from run_revision11_2 import TRAIN, VALID, TEST, OPER, matched_population
from src.calibration_training import online
from src.baselines.benchmark_config import METHODS, witness_eligibility
from src.baselines.benchmark_training import fit
from src.baselines.benchmark import Trial
from src.gap_diagnostics import gap_records
from src.ml.calibration import fit_temperature
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.features import TelemetryExtractor
from src.ml.logistic import MultinomialLogistic
from src.ml.online import OnlineLearner
from src.ml.self_labeler import FailureLabel
from src.ml.self_labeler_v2 import ProtocolSelfLabelerV2
from physical_testbed.config import load_lab_config


def labeler():
    model = ProtocolSelfLabelerV2(horizon_ms=500)
    model.suspect(0, "leader", np.zeros(10), 0, heartbeat_interval_ms=100, expected_witnesses=3)
    return model


def witness(model, timestamp, count=2, *, alive=True, age=0):
    for i in range(count):
        model.observe_witness(timestamp, "leader", str(i), True, alive,
                              0 if alive else None, age_ms=age, defer=True)
    return model.resolve_witnesses(timestamp, "leader")


def test_positive_witness_is_not_immediate_link_label():
    model = labeler()
    assert witness(model, 100, 1) is None
    assert witness(model, 100, 2) is None
    assert witness(model, 200, 3) is None
    assert not model.training_labels


def test_repeated_fresh_evidence_and_direct_return():
    model = labeler()
    witness(model, 100)
    witness(model, 200)
    result = model.observe_direct(300, "leader", 0, 0)
    assert result.label is FailureLabel.LINK_FAILURE
    assert len(model.training_labels) == 1
    assert result.confidence_weight == .5


def test_conflicting_or_stale_evidence_abstains():
    model = labeler()
    witness(model, 100, 1)
    model.observe_witness(100, "leader", "1", True, False, None, defer=True)
    model.resolve_witnesses(100, "leader")
    witness(model, 200, 2, age=201)
    result = model.observe_direct(300, "leader", 0, 0)
    assert result.label is FailureLabel.UNRESOLVED
    assert not model.training_labels


def test_unreachable_witness_does_not_prove_crash_or_link():
    model = labeler()
    model.observe_witness(100, "leader", "a", False, False, None, defer=True)
    assert model.resolve_witnesses(100, "leader") is None
    result = model.observe_direct(300, "leader", 0, 0)
    assert result.label is FailureLabel.UNRESOLVED
    assert not model.training_labels


def test_boot_change_and_mild_lag_are_distinct():
    crash = labeler().observe_direct(50, "leader", 1, 0)
    assert crash.label is FailureLabel.CRASH
    slow = labeler().observe_direct(130, "leader", 0, 0,
                                    heartbeat_delay_ms=130, local_health_lag_ms=30)
    assert slow.label is FailureLabel.HEALTHY_SLOW
    assert labeler().observe_direct(130, "leader", 0, 0).label is FailureLabel.UNRESOLVED


def test_prediction_precedes_delayed_training():
    learner = OnlineLearner(FastLoopNodeEngine(MultinomialLogistic()))
    record = dict(started_ms=100, resolved_ms=300, label=1, weight=.5,
                  features=np.zeros(10).tolist())
    events = online(learner, [record])
    assert events[0]["updates"] == 0
    assert learner.engine.trained_labels == 1
    assert learner.engine.class_counts.tolist() == [0, 1, 0]


def test_population_blocks_and_calibration_isolation():
    assert not (set(TRAIN) & set(VALID) | set(TRAIN) & set(TEST) | set(TEST) & set(OPER))
    probabilities = np.tile([.2, .3, .5], (3, 1))
    calibration = fit_temperature(probabilities, np.array([0, 1, 2]),
                                  split="validation", seeds=VALID, training_seeds=TRAIN)
    assert calibration.transform(probabilities, TEST).shape == (3, 3)


def test_legacy_population_matches_versioned_candidates():
    old = list(gap_records(52000, "burst"))
    explicit = list(gap_records(52000, "burst", label_policy="legacy"))
    revised = list(gap_records(52000, "burst", label_policy="delayed-evidence-v2"))
    assert old == explicit
    matched_population({52000: old}, {52000: revised})


def test_logistic_is_deterministic_with_fixed_order():
    x = np.linspace(0, 1, 10)
    a, b = MultinomialLogistic(), MultinomialLogistic()
    for label in (0, 1, 2, 0, 2):
        assert a.partial_fit(x, label, .5) == b.partial_fit(x, label, .5)
    np.testing.assert_array_equal(a.predict_proba(x), b.predict_proba(x))


def test_normalized_feature_order_is_interval_invariant():
    a, b = TelemetryExtractor(heartbeat_interval_ms=100), TelemetryExtractor(heartbeat_interval_ms=40)
    first = a.observe("leader", 100, rtt_ms=20, witnesses_alive=2, witnesses_queried=3,
                      local_health_lag_ms=10, term_delta=1, log_lag_delta=4,
                      inter_arrival_ms=100)
    second = b.observe("leader", 40, rtt_ms=8, witnesses_alive=2, witnesses_queried=3,
                       local_health_lag_ms=4, term_delta=1, log_lag_delta=4,
                       inter_arrival_ms=40)
    np.testing.assert_allclose(first, second)
    assert first[8] == 2/3 and first[9] == .1 and first[6] == .2
    missing = a.observe("leader", 200, received=False, rtt_ms=None,
                        term_delta=None, log_lag_delta=None, local_health_lag_ms=None,
                        track_missing=True)
    assert missing.shape == (10,) and a.availability("leader")[6:] == [False]*4


def test_witness_thresholds_are_distinct_only_on_constructed_edge_cases():
    methods = {item.name: item for item in METHODS}
    policy = methods["witness_2_agreement"]
    assert not witness_eligibility(policy, {"a"}, {"a": 1}, 5)[2]
    assert witness_eligibility(policy, {"a", "b"}, {"a": 1, "b": 1}, 5)[2]
    assert witness_eligibility(policy, {"a", "b", "c"}, {"a": 1, "b": 1, "c": 1}, 5)[2]
    assert not witness_eligibility(policy, {"a", "b"}, {"a": 1, "b": 1, "c": 1}, 5)[2]
    assert not witness_eligibility(policy, set(), {}, 5)[2]


def test_learned_encoder_exchange_preserves_peer_heads():
    blocks = [[list(gap_records(52000+i, "burst", label_policy="delayed-evidence-v2"))]
              for i in range(5)]
    models, detail = fit(next(m for m in METHODS if m.name == "matched_dual_v2"),
                         blocks, [peer[0] for peer in blocks])
    assert len(detail["installs"]) == 1
    install = detail["installs"][0]
    assert len(install["contributors"]) == 5
    assert install["index"] >= 0
    assert any(value > 0 for value in install["encoder_delta_l2"].values())
    assert detail["traffic"]["ml_bytes"] > 0
    assert all(learner.engine.trained_labels > 0 for learner in models)


def test_term_change_or_restored_contact_expires_pending_advice():
    policy = next(m for m in METHODS if m.name == "witness_2_agreement")
    trial = Trial(52000, "partial", policy)
    monitor = trial.monitors[trial.observer]
    node = monitor.node
    original = node.current_term
    trace = {}
    node.current_term += 1
    monitor.decide((original, monitor.target, monitor.last, 1, trace))
    assert trace["reason"] == "expired_decision"
    node.current_term = original
    prior = monitor.last
    monitor.last = prior + 1
    trace = {}
    monitor.decide((original, monitor.target, prior, 1, trace))
    assert trace["reason"] == "expired_decision"


def test_native_policy_switch_is_validated_and_defaults_to_legacy():
    config = load_lab_config("physical_testbed/configs/multi-host-3.json")
    assert config.label_policy == "legacy"
    replace(config, label_policy="delayed-evidence-v2").validate()
    with pytest.raises(ValueError):
        replace(config, label_policy="unknown").validate()
