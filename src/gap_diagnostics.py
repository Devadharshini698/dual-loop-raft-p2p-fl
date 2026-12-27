"""Offline gap accounting. Neither injected schedules nor outcomes enter predictions."""
from collections import Counter
import numpy as np

from .fault_stream import stream
from .core.types import FaultType
from .ml.self_labeler import FailureLabel
from .matched_metrics import scores
from .fl.planner_gate import SafeRaftPlanner


CASES = ("burst", "restart", "asymmetric", "partition", "crash", "jitter")


def independent_state(faults, timestamp):
    """Cross-check the scoring ledger from original half-open injection records."""
    relevant = [f for f in faults if f.start_time <= timestamp < f.end_time]
    if any(f.fault_type == FaultType.NODE_CRASH and "leader" in f.target_nodes for f in relevant):
        return FailureLabel.CRASH
    for f in relevant:
        if f.fault_type == FaultType.LINK_DROP and {"leader", "observer"} <= set(f.target_nodes):
            return FailureLabel.LINK_FAILURE
        if (f.fault_type == FaultType.ASYMMETRIC_LOSS and f.target_nodes[:2] == ("leader", "observer")
                and f.params.get("loss_ratio", 1.) > 0):
            return FailureLabel.LINK_FAILURE
    return FailureLabel.HEALTHY_SLOW


def gap_records(seed, case, *, guarded=False, plan=None, end_ms=16000,
                label_options=None, label_policy="legacy"):
    audit = {}
    frames, labels, pending, states = stream(seed, case, guarded=guarded, plan=plan,
                                               end_ms=end_ms, audit=audit, label_options=label_options,
                                               label_policy=label_policy)
    net = audit["network"]
    index = {frame["time"]: i for i, frame in enumerate(frames)}
    for i, frame in enumerate(frames):
        if independent_state(net.faults, frame["sent_at"]) != states[i]:
            raise ValueError("scoring ledger disagrees with injection schedule")
    for label in [*labels, *audit["pending"]]:
        i = index[label.started_ms]
        frame = frames[i]
        restored = next((later for later in frames[i+1:] if later["received"]), None)
        if not np.array_equal(frame["vector"], label.features):
            raise ValueError("snapshot differs from the observation at suspicion")
        resolved = getattr(label, "resolved_ms", None)
        outcome = int(getattr(label, "label", FailureLabel.UNRESOLVED))
        yield dict(seed=seed, scenario=case, pulse=frame["sent_at"], started_ms=label.started_ms,
                   active_faults=[dict(kind=f.fault_type.name, start=f.start_time, end=f.end_time,
                                       targets=f.target_nodes) for f in net.active_faults(frame["sent_at"])],
                   resolved_ms=resolved, truth=int(states[i]), label=outcome,
                   status="pending" if resolved is None else "unresolved" if outcome < 0 else "resolved",
                   weight=getattr(label, "confidence_weight", None), features=label.features.tolist(),
                   replies=frame["replies"], alive=frame["alive"], boot=frame["direct_boot"],
                   received=frame["received"],
                   last_contact_ms=frame["seen"], witness_reports=frame["witness_reports"],
                   next_direct_ms=restored["time"] if restored else None,
                   next_direct_boot=restored["direct_boot"] if restored else None,
                   resolution_boot=frames[index[resolved]]["direct_boot"] if resolved in index else None,
                   resolution_received=frames[index[resolved]]["received"] if resolved in index else None)


def distribution(rows, field):
    counts = Counter(r[field] for r in rows)
    return {str(i): counts[i] for i in (-1, 0, 1, 2)}


def census(rows):
    return {kind: dict(count=len(group), truth=distribution(group, "truth"),
                       labels=distribution(group, "label"))
            for kind in ("all", "resolved", "unresolved", "pending")
            for group in [[row for row in rows if kind == "all" or row["status"] == kind]]}


def diagnose(model, rows):
    planner = SafeRaftPlanner(100, 20, 5)
    for row in rows:
        probs = model.predict_proba(np.asarray(row["features"]))
        entropy = model.predictive_entropy(probs)
        decision = planner.plan(probs, True, entropy, 0)
        row.update(prediction=int(probs.argmax()), probabilities=probs.tolist(), entropy=entropy,
                   gate=decision.mode, fallback_reason=decision.fallback_reason)
    resolved = [r for r in rows if r["status"] == "resolved"]
    answers = [r for r in rows if r["gate"] != "fallback"]
    def matrix(group, actual, predicted):
        return scores([r[actual] for r in group], [r[predicted] for r in group])
    return dict(gaps=rows, census=census(rows), abstentions=distribution(
                    [r for r in rows if r["gate"] == "fallback"], "truth"),
                actionable=len(answers), action_correct=sum(
                    r["gate"] == ("likely_link", "likely_crash", "healthy_slow")[r["truth"]] for r in answers),
                protocol_vs_truth=matrix(rows, "truth", "label"),
                prediction_vs_truth=matrix(rows, "truth", "prediction"),
                prediction_vs_protocol=matrix(resolved, "label", "prediction"),
                resolved_prediction_vs_truth=matrix(resolved, "truth", "prediction"),
                unresolved_prediction_vs_truth=matrix([r for r in rows if r["status"] != "resolved"],
                                                      "truth", "prediction"))


def records(seeds):
    return [row for seed in seeds for case in CASES for row in gap_records(seed, case)]
