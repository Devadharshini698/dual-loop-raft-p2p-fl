from dataclasses import asdict

from src.baselines.ablation import ARMS, FULL, inputs, trial
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.online import OnlineLearner


def test_component_switches_are_isolated():
    for method in ARMS:
        if method.name not in {"no_sharing", "no_fast_adaptation", "no_drift", "no_witness",
                               "no_personal_heads", "simple_mean", "no_workload", "no_compression"}:
            continue
        differences = {key for key, value in asdict(method).items()
                       if value != asdict(FULL)[key]}
        assert len(differences) == 2 and "name" in differences


def test_no_witness_keeps_identical_fault_and_application_inputs():
    learners = [OnlineLearner(FastLoopNodeEngine()) for _ in range(3)]
    off = next(method for method in ARMS if method.name == "no_witness")
    full, removed = [trial(15100, "partial", method, learners, ("0", "1", "2"))
                     for method in (FULL, off)]
    assert full["schedule_id"] == removed["schedule_id"]
    assert full["workload"]["reference_digest"] == removed["workload"]["reference_digest"]
    assert not removed["messages"].get("WITNESS_REQ")
    assert all(not event["action"] for event in removed["decisions"])
    assert len(full["commit_indices"]) == len(removed["commit_indices"]) == 3


def test_observation_budget_uses_fixed_chronological_prefix():
    short, long = [inputs(3, "heterogeneous", n) for n in (4, 10)]
    for a, b in zip(short, long, strict=True):
        assert all(s == l[:4] for s, l in zip(a, b, strict=True))
