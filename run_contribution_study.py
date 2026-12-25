"""Paired synthetic contribution study; no forced improvement assertions.

Features and protocol evidence are synthetic and generated from fault classes.
This measures learning and planner policies, not physical FL continuity.
"""
import argparse
import copy
import csv
from pathlib import Path

import numpy as np

from src.evaluation import failure_data, fit_model, macro_f1, predict
from src.evaluation_protocol import derive_protocol_dataset
from src.fl.planner_gate import SafeRaftPlanner
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.slow_loop import EncoderReport, SlowFederatedAggregator


def protocol_data(count, regime, seed):
    x, y = failure_data(count, regime, seed)
    px, py, weights, noise, coverage = derive_protocol_dataset(x, y, seed + 1000)
    return x, y, px, py, weights, noise, coverage


def synchronize(engines, counts):
    reports = [EncoderReport(str(i), engine.classifier.get_encoder_weights(),
                             1.0, engine.drift_score, counts[i],
                             np.zeros(2)) for i, engine in enumerate(engines)]
    weights = SlowFederatedAggregator().aggregate(reports)
    for engine in engines:
        engine.classifier.set_encoder_weights(weights)


def adapt(base, seed, federated):
    engines = [FastLoopNodeEngine(copy.deepcopy(base)) for _ in range(3)]
    datasets = [protocol_data(120, "B", seed + 20 + i) for i in range(3)]
    counts = [0, 0, 0]
    for step in range(min(len(data[3]) for data in datasets)):
        for i, engine in enumerate(engines):
            _, _, x, y, confidence, _, _ = datasets[i]
            engine.train(x[step], int(y[step]), float(confidence[step]))
            counts[i] += 1
        if federated and (step + 1) % 20 == 0:
            synchronize(engines, counts)
    return engines[0].classifier


def policy_metrics(model, x, y, seed, enabled):
    planner = SafeRaftPlanner(100, 20, 5, seed=seed)
    false_activations, crash_timeouts = [], []
    for term, (vector, truth) in enumerate(zip(x, y, strict=True)):
        probs = model.predict_proba(vector)
        decision = planner.plan(probs, True, model.predictive_entropy(probs),
                                term, classifier_enabled=enabled)
        if truth == 0:
            false_activations.append(int(decision.activate_provisional_leader))
        if truth == 1:
            crash_timeouts.append(decision.timeout_ms)
    return {"link_provisional_activation_rate": float(np.mean(false_activations)),
            "crash_planned_timeout_ms": float(np.mean(crash_timeouts))}


def study(seed):
    x, y, px, py, confidence, noise, coverage = protocol_data(240, "A", seed)
    base = fit_model(px, py, seed, 4, confidence)
    oracle = fit_model(x, y, seed, 4)
    test_a, truth_a = failure_data(240, "A", seed + 10)
    test_b, truth_b = failure_data(240, "B", seed + 11)
    rows = []
    def record(comparison, variant, metric, value):
        rows.append(dict(seed=seed, comparison=comparison, variant=variant,
                         metric=metric, value=float(value)))
    for name, model in (("ProtocolLabels", base), ("OracleLabels", oracle)):
        record("labels", name, "heldout_macro_f1", macro_f1(truth_a, predict(model, test_a)))
    record("labels", "ProtocolLabels", "noise_rate", noise)
    record("labels", "ProtocolLabels", "coverage", coverage)
    dual = adapt(base, seed, True)
    for name, model in (("Frozen", base), ("FastOnly", adapt(base, seed, False)),
                        ("DualLoop", dual)):
        record("drift", name, "heldout_macro_f1", macro_f1(truth_b, predict(model, test_b)))
    for name, enabled in (("StandardTimeout", False), ("CauseAware", True)):
        for metric, value in policy_metrics(dual, test_b, truth_b, seed, enabled).items():
            record("gating_policy_only", name, metric, value)
    return rows


def paired_differences(rows):
    comparisons = [("labels", "heldout_macro_f1", "ProtocolLabels", "OracleLabels"),
                   ("drift", "heldout_macro_f1", "DualLoop", "Frozen"),
                   ("drift", "heldout_macro_f1", "DualLoop", "FastOnly"),
                   ("gating_policy_only", "link_provisional_activation_rate", "CauseAware", "StandardTimeout"),
                   ("gating_policy_only", "crash_planned_timeout_ms", "CauseAware", "StandardTimeout")]
    result = []
    for comparison, metric, left, right in comparisons:
        values = {(r["seed"], r["variant"]): r["value"] for r in rows
                  if r["comparison"] == comparison and r["metric"] == metric}
        diffs = np.array([values[s, left] - values[s, right] for s in sorted({s for s, _ in values})])
        rng = np.random.default_rng(123)
        means = rng.choice(diffs, (2000, len(diffs)), replace=True).mean(axis=1)
        low, high = np.quantile(means, [0.025, 0.975])
        result.append(dict(comparison=comparison, metric=metric, contrast=f"{left} minus {right}",
                           runs=len(diffs), mean_difference=diffs.mean(), ci_low=low, ci_high=high))
    return result


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.runs < 2:
        parser.error("at least two paired seeds are required")
    rows = [row for offset in range(args.runs) for row in study(args.seed + offset)]
    write_csv(Path("results/contribution_raw.csv"), rows)
    write_csv(Path("results/contribution_paired.csv"), paired_differences(rows))
    print("Wrote paired synthetic results; gating metrics are NOT measured FL stalls.")


if __name__ == "__main__":
    main()
