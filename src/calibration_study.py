"""Separate validation fitting, frozen evaluation and protocol outcome scoring."""
from collections import Counter
import numpy as np

from .calibration_training import ARMS, TRAIN, VALIDATION, TEST, fit, predict, collect
from .fault_stream import SCENARIOS
from .ml.calibration import fit_temperature, temperature_scale
from .ml.fast_loop import SplitFailureClassifier
from .ml.selective_metrics import classification, label_metrics, quantiles, selective
from .selective_recovery import Policy, paired, select_link_threshold


def flatten(groups):
    return [item for rows in groups for item in rows]


def outcomes(rows):
    result = {}
    for method in dict.fromkeys(row["method"] for row in rows):
        trials = [row for row in rows if row["method"] == method]
        complete = [row for row in trials if row["completion_ms"] is not None]
        result[method] = dict(trials=len(trials), completed=len(complete),
                              latency_ms=quantiles([r["completion_ms"] for r in complete]),
                              stall_ms=quantiles([r["stall_ms"] for r in complete]),
                              actions=sum(r["applied"] for r in trials),
                              handovers=sum(r["spurious_handovers"] for r in trials),
                              fallback=dict(Counter(r["fallback_reason"] for r in trials if not r["applied"])),
                              votes=sum(r["election_starts"] for r in trials),
                              probes=sum(r["probes"] for r in trials),
                              transmitted=sum(r["network"]["transmitted"] for r in trials),
                              duplicates=sum(r["duplicate_updates_applied"] or 0 for r in trials))
    return result


def evidence(row):
    """Use only the state visible at the decision deadline."""
    if row["received"]:
        return 2
    if row["alive"] >= 2 and row["alive"] == row["replies"]:
        return 0
    return -1


def abstain(row, p, ready, thresholds):
    choice = int(p.argmax())
    if not ready:
        return "classifier_not_ready"
    if evidence(row) == -1:
        return "ambiguous_silence"
    if choice != evidence(row):
        return "contradictory_evidence"
    if SplitFailureClassifier.predictive_entropy(p) > .75:
        return "high_entropy"
    if p[choice] < thresholds[choice]:
        return "below_action_threshold"
    return None


def decide(rows, values, ready, thresholds):
    results, reasons = [], []
    for row, p, active in zip(rows, values, ready, strict=True):
        reason = abstain(row, p, active, thresholds)
        reasons.append(reason)
        results.append(-1 if reason else int(p.argmax()))
    actual = [r["truth"] for r in rows]
    return dict(**selective(actual, results), actions=results, reasons=reasons,
                fallback_by_class=[dict(Counter(reason for reason, y in zip(reasons, actual)
                                                 if reason and y == i)) for i in range(3)],
                ready_by_class=[sum(bool(active) for active, y in zip(ready, actual) if y == i)
                                for i in range(3)])


def tune_slow(rows, p, ready):
    # Only directly observed delays are eligible. Wrong advice costs four missed opportunities.
    costs = []
    for t in (.60, .70, .80, .90, 1.):
        actions = decide(rows, p, ready, (.60, .60, t))["actions"]
        errors = sum(a == 2 and r["truth"] != 2 for r, a in zip(rows, actions))
        misses = sum(a != 2 and r["truth"] == 2 for r, a in zip(rows, actions))
        costs.append(dict(threshold=t, cost=4*errors+misses))
    return min(costs, key=lambda c: (c["cost"], -c["threshold"]))["threshold"], costs


def calibrate(engines, validation, trials):
    rows = flatten(validation)
    raw = np.vstack([predict(e, group) for e, group in zip(engines, validation, strict=True)])
    ready = [e.is_ready for e, group in zip(engines, validation) for _ in group]
    y = [r["truth"] for r in rows]
    fitted = fit_temperature(raw, y, split="validation", seeds=VALIDATION, training_seeds=TRAIN)
    scaled = temperature_scale(raw, fitted.temperature)
    link, costs = select_link_threshold(trials, engines, fitted.temperature, split="validation",
                                        seeds=VALIDATION, forbidden=set(TRAIN) | set(TEST))
    slow, delay_costs = tune_slow(rows, scaled, ready)
    return dict(temperature=fitted.temperature, thresholds=[link, .60, slow], costs=costs,
                slow_costs=delay_costs, raw=raw.tolist(), calibrated=scaled.tolist())


def compare(engines, groups, params):
    scores = [predict(e, rows) for e, rows in zip(engines, groups, strict=True)]
    raw = np.vstack(scores)
    scaled = temperature_scale(raw, params["temperature"])
    rows = flatten(groups)
    truth = [r["truth"] for r in rows]
    ready = [e.is_ready for e, group in zip(engines, groups) for _ in group]
    per_peer = [dict(counts=e.class_counts.tolist(), ready=e.is_ready,
                     metrics=classification([r["truth"] for r in group], values))
                for e, group, values in zip(engines, groups, scores)]
    default = [.60]*3
    return dict(raw=classification(truth, raw), calibrated=classification(truth, scaled),
                peer=per_peer, raw_probabilities=raw.tolist(), scaled_probabilities=scaled.tolist(),
                gates=dict(default=decide(rows, raw, ready, default),
                           temperature=decide(rows, scaled, ready, default),
                           threshold=decide(rows, raw, ready, params["thresholds"]),
                           combined=decide(rows, scaled, ready, params["thresholds"])))


def label_comparisons(seeds):
    results = {}
    for name, settings in (("legacy", dict(confirmation=False, coverage=False)),
                           ("coverage", dict(confirmation=False)),
                           ("confirmation", {}), ("two_witnesses", dict(minimum=2))):
        rows = [row for seed in seeds for row in collect(seed, SCENARIOS, **settings)]
        results[name] = dict(metrics=label_metrics(rows), records=rows)
    return results


def train_arms(train, validation):
    trials = paired(VALIDATION, [Policy("standard"), Policy("witness")])
    models, controls = {}, {}
    for arm in ARMS:
        engines, history = fit(arm, train, validation)
        models[arm.name] = tuple(engines)
        params = calibrate(engines, validation, trials)
        controls[arm.name] = dict(params=params, **history)
    return models, controls, trials


def policies(models, controls):
    result = [Policy("standard"), Policy("witness")]
    for name, engines in models.items():
        if name.startswith("oracle"):
            continue
        result.append(Policy(name, engines))
        if name in ("local", "dual_robust"):
            params = controls[name]["params"]
            temperature = params["temperature"]
            thresholds = tuple(params["thresholds"][:2])
            result.extend([Policy(name+"_temperature", engines, temperature),
                           Policy(name+"_threshold", engines, 1., thresholds),
                           Policy(name+"_combined_gate", engines, temperature, thresholds)])
    return result
