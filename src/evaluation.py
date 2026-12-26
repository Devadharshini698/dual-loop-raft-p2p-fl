"""Seeded, deterministic experiments for research questions RQ1--RQ5."""

from __future__ import annotations

from time import perf_counter

import numpy as np

from src.fl.p2p_fl_task import P2PFLTask, make_non_iid_shards
from src.ml.fast_loop import SplitFailureClassifier


def fit_model(features: np.ndarray, labels: np.ndarray, seed: int = 42,
              epochs: int = 6, confidences: np.ndarray | None = None
              ) -> SplitFailureClassifier:
    model = SplitFailureClassifier(seed=seed, default_lr=0.06)
    weights = np.ones(len(labels)) if confidences is None else confidences
    for _ in range(epochs):
        for vector, label, confidence in zip(features, labels, weights, strict=True):
            model.partial_fit(vector, int(label), float(confidence), 0.06)
    return model


def predict(model: SplitFailureClassifier, features: np.ndarray) -> np.ndarray:
    return np.asarray([np.argmax(model.predict_proba(vector)) for vector in features])


def macro_f1(truth: np.ndarray, predicted: np.ndarray) -> float:
    from src.matched_metrics import scores
    return scores(truth, predicted)["macro_f1"]


def add(rows: list[dict], rq: str, variant: str, metric: str,
        value: float, unit: str) -> None:
    rows.append({"rq": rq, "variant": variant, "metric": metric,
                 "value": None if value is None else round(float(value), 6), "unit": unit})


def evaluate_rq1(rows: list[dict], seed: int, evidence=None) -> None:
    from src.stable_study import examples
    from src.matched_metrics import scores
    from src.gap_diagnostics import CASES, census, diagnose, gap_records
    from src.fault_stream import SCENARIOS

    # Disjoint seed ranges. Both models see the same resolved gaps.
    training, evaluation = [], []
    train = list(examples(range(24), training))
    test = list(examples([seed + 1000], evaluation))
    x, truth, labels, confidence = map(np.asarray, zip(*train))
    test_x, test_y, derived, _ = map(np.asarray, zip(*test))
    if evidence is not None:
        evidence.update(truth=test_y.tolist(), labels=derived.tolist(), training_gaps=len(train))
    for name, y, weights in (("ProtocolMLP", labels, confidence),
                             ("OracleUpperBoundReference", truth, None)):
        model = fit_model(x, y, seed, 6, weights)
        predictions = predict(model, test_x)
        if evidence is not None:
            evidence[name] = predictions.tolist()
        result = scores(test_y, predictions)
        if evidence is not None:
            evidence[name + "_scores"] = result
        if name == "ProtocolMLP":
            diagnostics = diagnose(model, evaluation)
            if evidence is not None:
                evidence.update(training_census=census(training), diagnostics=diagnostics)
                extra = [r for case in SCENARIOS if case not in CASES
                         for r in gap_records(seed+1000, case)]
                evidence["extended_diagnostics"] = diagnose(model, evaluation + extra)
            add(rows, "RQ1", name, "all_gaps", len(evaluation), "count")
            add(rows, "RQ1", name, "unresolved_gaps", len(evaluation)-len(test), "count")
            add(rows, "RQ1", name, "gate_abstentions", len(evaluation)-diagnostics["actionable"], "count")
            add(rows, "RQ1", name, "all_gap_macro_f1", diagnostics["prediction_vs_truth"]["macro_f1"], "ratio")
        add(rows, "RQ1", name, "macro_f1", result["macro_f1"], "ratio")
    add(rows, "RQ1", "ProtocolMLP", "label_noise_rate", np.mean(derived != test_y), "ratio")
    add(rows, "RQ1", "ProtocolMLP", "resolved_gaps", len(test), "count")
    add(rows, "RQ1", "ProtocolMLP", "label_errors", np.count_nonzero(derived != test_y), "count")


def evaluate_rq2(rows: list[dict], seed: int, evidence=None) -> None:
    from src.fault_stream import SCENARIOS, stream
    from src.matched_metrics import fault_metrics

    traces = [fault_metrics(seed, case, *stream(seed, case)) for case in SCENARIOS]
    if evidence is not None:
        evidence["scenarios"] = traces
        from src.gap_diagnostics import census, gap_records
        gaps = [gap for case in SCENARIOS for gap in gap_records(seed, case)]
        evidence["gap_census"] = census(gaps)
        evidence["gap_ledger"] = gaps
    for name in traces[0]["detectors"]:
        metrics = [trace["detectors"][name] for trace in traces]
        recovered = [m["recovery_samples"] for m in metrics if m["recovery_samples"] is not None]
        healthy = sum(m["healthy_ms"] for m in metrics)
        mistakes = sum(m["mistakes"] for m in metrics)
        add(rows, "RQ2", name, "recovery_samples", np.mean(recovered) if recovered else None, "samples")
        add(rows, "RQ2", name, "recovered_cases", len(recovered), "count")
        add(rows, "RQ2", name, "unrecovered_cases", len(metrics)-len(recovered), "count")
        add(rows, "RQ2", name, "false_suspicions_per_healthy_hour", mistakes*3600000/healthy if healthy else None, "events/hour")
        add(rows, "RQ2", name, "missed_crashes", sum(m["missed_crashes"] for m in metrics), "count")


def evaluate_rq3(rows: list[dict], seed: int, evidence=None) -> None:
    from src.rq_studies import transfer_trials
    for name, result in transfer_trials(seed, evidence).items():
        for metric, value in result.items():
            add(rows, "RQ3", name, metric, value, "count" if metric.endswith("_count") else "ratio")


def evaluate_rq4(rows: list[dict], seed: int, evidence=None) -> None:
    clients, validation = make_non_iid_shards(seed=seed)
    task = P2PFLTask(clients, validation)
    task.run_round(leader_available=False)
    started = perf_counter()
    for _ in range(8):
        task.run_round()
    wall_ms = (perf_counter() - started) * 1_000 / 8
    metrics = task.metrics
    if evidence is not None:
        evidence.update(validation_curve=metrics.round_accuracy, final_test_accuracy=task.test_accuracy(), timed_rounds=len(metrics.round_accuracy),
                        unavailable_rounds=metrics.stalled_rounds, elapsed_ms=wall_ms*8)
    values = [("wall_time_per_round", wall_ms, "ms"),
              ("model_parameter_bytes", task.model_bytes, "bytes"),
              ("client_parameter_bytes", metrics.message_bytes, "bytes"),
              ("stalled_rounds", metrics.stalled_rounds, "rounds"),
              ("time_to_target_accuracy", metrics.virtual_time_to_target_ms,
               "virtual_ms"),
              ("final_accuracy", task.test_accuracy(), "ratio")]
    for metric, value, unit in values:
        add(rows, "RQ4", "P2PFL", metric, value, unit)


def evaluate_rq5(rows: list[dict], seed: int, evidence=None) -> None:
    from src.rq_studies import recovery_trials
    results = recovery_trials(seed)
    if evidence is not None:
        evidence.update(results)
    for name, trials in results.items():
        crashes = [r for r in trials if r["fault"] == "crash"]
        links = [r for r in trials if r["fault"] == "link"]
        stalls = [r["stall_ms"] for r in crashes if r["stall_ms"] is not None]
        add(rows, "RQ5", name, "stall_duration", np.mean(stalls) if stalls else None, "ms")
        add(rows, "RQ5", name, "spurious_handovers", sum(r["spurious_handovers"] for r in links), "count")
        add(rows, "RQ5", name, "link_election_starts", sum(r["elections_during_fault"] for r in links), "count")
        add(rows, "RQ5", name, "completed", sum(r["completion_ms"] is not None for r in trials), "count")
        add(rows, "RQ5", name, "incomplete", sum(r["completion_ms"] is None for r in trials), "count")
        add(rows, "RQ5", name, "completed_crashes", len(stalls), "count")
        add(rows, "RQ5", name, "provisional_transfers", sum(r["transfers"] for r in trials), "count")


def run_experiments(seed: int = 42, evidence=None, observations=None) -> list[dict]:
    if seed < 0:
        raise ValueError("seed must be nonnegative")
    rows: list[dict] = []
    evaluators = (evaluate_rq1, evaluate_rq2, evaluate_rq3,
                  evaluate_rq4)
    for index, evaluator in enumerate(evaluators, 1):
        raw = observations.setdefault(f"RQ{index}", {}) if observations is not None else None
        evaluator(rows, seed, raw)
    evaluate_rq5(rows, seed, evidence)
    for row in rows:
        row["seed"] = seed
    return rows
