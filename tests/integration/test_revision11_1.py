"""Measurement and matched-gate regressions for the development audit."""
import numpy as np

from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import METHODS, witness_eligibility
from src.baselines.benchmark_metrics import funnel_metrics
from src.baselines.benchmark_training import copies
from src.fl.planner_gate import SafeRaftPlanner
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.online import LearningOptions, OnlineLearner


def method(name):
    return next(item for item in METHODS if item.name == name)


def test_pretrained_counts_are_not_new_online_labels():
    learner = OnlineLearner(FastLoopNodeEngine())
    for index in range(20):
        learner.train(np.full(10, index / 100), index % 3, .8)
    row = Trial(51000, "healthy", method("matched_local"), [learner] * 5).run()
    report = row["training_accounting"]
    assert report["inherited_pretrained_samples"] == [20] * 5
    assert report["new_online_labels"] == [0] * 5
    assert report["final_cumulative_samples"] == [20] * 5
    assert row["online_updates"] == [20] * 5  # historical field remains cumulative


def test_replay_counts_do_not_increase_unique_observations():
    learner = OnlineLearner(FastLoopNodeEngine(), LearningOptions(replay_per_class=2))
    for label in (0, 1, 0, 0):
        learner.train(np.ones(10), label, .8)
    assert learner.engine.trained_labels == 4 and learner.replays > 0
    cloned = copies([learner])[0]
    assert cloned.engine.trained_labels == 4 and cloned.replays == learner.replays


def test_matched_witness_gates_and_mixed_evidence():
    fresh, all_positive = {"a", "b"}, {"a": 1, "b": 1}
    mixed = dict(all_positive, c=1)
    for name in ("witness_2_agreement", "matched_local", "matched_dual"):
        assert witness_eligibility(method(name), fresh, all_positive, 5) == (True, True, True)
        assert witness_eligibility(method(name), fresh, mixed, 5) == (True, False, False)
    assert witness_eligibility(method("witness_1"), {"a"}, mixed, 5)[2]
    assert not witness_eligibility(method("witness_2"), {"a"}, mixed, 5)[2]
    assert witness_eligibility(method("witness_2"), fresh, mixed, 5)[2]


def test_funnel_prediction_is_not_installed_intervention():
    learners = [OnlineLearner(FastLoopNodeEngine()) for _ in range(5)]
    row = Trial(51000, "crash", method("matched_local"), learners).run()
    funnel = funnel_metrics([row])
    assert funnel["stages"]["prediction"] > 0
    assert funnel["stages"]["installed"] == 0
    assert row["prefix_consistent"] and row["workload"]["duplicate_applications"] == 0
    assert all(e["reason"] == "classifier_not_ready" for e in row["decisions"])


def test_workload_and_election_timeline_accounting():
    row = Trial(51000, "partial", method("witness_2_agreement")).run()
    events = row["workload"]["events"]
    assert row["elections"] == row["elections_before_completion"] + row["elections_after_completion"]
    assert row["first_suspicion_ms"] == min(e["suspicion_at"] for e in row["funnel"])
    assert row["first_intervention_ms"] == min(e["intervention_at"] for e in row["funnel"] if e["installed"])
    assert {"fit", "submit_attempt", "receipt", "contribution_commit",
            "aggregation_complete", "checkpoint_complete"} <= {e["kind"] for e in events}


def test_byte_categories_are_exclusive_and_repeatable():
    first = Trial(51000, "partial", method("witness_2_agreement")).run()
    second = Trial(51000, "partial", method("witness_2_agreement")).run()
    detail = first["traffic_detail"]
    assert detail == second["traffic_detail"]
    assert detail["total_bytes"] == first["traffic"]["total_bytes"]
    assert detail["total_bytes"] == sum(detail[k] for k in
        ("protocol_bytes", "witness_bytes", "application_bytes", "ml_bytes"))
    assert detail["repeated_entry_candidate_bytes"] <= detail["total_bytes"]


def test_full_isolation_does_not_count_as_unnecessary_handover():
    row = Trial(51000, "isolation", method("standard")).run()
    assert len(row["leaders"]) > 0
    assert row["handovers"] == 0


def test_stale_model_and_ground_truth_remain_outside_deployed_gate():
    planner = SafeRaftPlanner(40, 0, 0)
    decision = planner.plan(np.array([.9, .05, .05]), True, .2, 3,
                            abstain_reason="stale_model")
    assert decision.mode == "fallback" and decision.fallback_reason == "stale_model"
    trial = Trial(51000, "partial", method("witness_2_agreement"))
    trial.truth = lambda row: (_ for _ in ()).throw(AssertionError("scoring called"))
    trial.clock.advance_to(1200)  # decisions execute without the independent fault ledger


def test_stale_witness_contact_is_not_eligible():
    trial = Trial(51000, "partial", method("witness_2_agreement"))
    monitor = trial.monitors[trial.observer]
    node = monitor.node
    now = trial.clock.now_ms
    node.probes.requests[monitor.target] = (1, node.current_term, node.boot_id, now, set())
    node.probes.replies[monitor.target] = {"2": now-10, "3": now-11}
    node.probes.target_boots[monitor.target] = {"2": monitor.boot, "3": monitor.boot}
    assert node.probes.fresh(monitor.target, now-5, monitor.boot) == set()
    assert not witness_eligibility(method("witness_2_agreement"), set(),
                                   node.probes.replies[monitor.target], 5)[2]
