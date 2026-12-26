"""Independently inspect native event ordering, durable prefixes and learning checkpoints."""
from collections import Counter
import json

from experiment_artifacts import sidecar
from .native_encoder import INITIAL, weights_of


def inspect_events(rows):
    predictions, training, installed = {}, set(), {}
    counts = Counter()
    errors = []
    prior = None
    head = None
    model = INITIAL
    for row in rows:
        kind = row["event"]
        if kind == "learning_restored":
            if head and row["head"] != head:
                errors.append("head changed on restart")
            if prior is not None and row["updates"] != prior:
                errors.append("update count changed on restart")
            head, model = row["head"], row["version"]
            predictions.clear()
            counts["restores"] += 1
        elif kind == "suspicion_started":
            predictions[row["peer_id"]] = row
        elif kind == "label_resolved" and row["trained"]:
            before = predictions.pop(row["peer_id"], None)
            if (not before or before["started_ms"] != row["started_ms"]
                    or before["prior_updates"] >= row["updates"]
                    or row["features"] != before["features"]
                    or row["resolved_ms"] < before["started_ms"]):
                errors.append("training without matching earlier prediction")
            if row["encoder_before"] != row["encoder_after"]:
                training.add(row["encoder_after"])
            head = row["head"]
            counts["trained"] += 1
        elif kind == "encoder_installed":
            if row["head_before"] != row["head_after"] or row["head_after"] != head:
                errors.append("head changed on install")
            if row["index"] > row["committed"]:
                errors.append("uncommitted install")
            model = row["version"]
            installed[model] = row["checksum"]
        if kind in ("suspicion_started", "prediction"):
            check_decision(row, counts, installed, model, errors)
        if kind in ("learning_disabled", "runtime_error", "scenario_read_failure"):
            errors.append(row.get("reason", row.get("message", kind)))
        prior = row.get("updates", prior)
    return counts, training, installed, errors


def check_decision(row, counts, installed, model, errors):
    counts["predictions"] += 1
    counts["ready"] += int(row["classifier_ready"])
    counts["applied"] += int(row["timer_applied"])
    counts["after_install"] += int(model != INITIAL and model == row["version"])
    counts["on_committed_weights"] += int(installed.get(model) == row["checksum"])
    if row["timer_applied"] and row.get("recovery_policy", "ml") == "ml" and (
                                 not row["classifier_ready"] or row["planner"] != "likely_link"
                                 or row["prediction"][0] < row.get("thresholds", [.60])[0]
                                 or row["entropy"] > .75):
        errors.append("unsafe timer intervention")


def check_versions(prefix, peers, trained, installed, errors):
    versions = []
    for _, entry in prefix:
        if not isinstance(entry, dict) or entry.get("type") != "encoder_version":
            continue
        identifier = entry["version_id"]
        if identifier in versions:
            continue
        versions.append(identifier)
        weights_of(entry)
        sources = entry["sources"]
        names = {s["node_id"] for s in sources}
        if len(names) != len(sources) or len(names) < len(peers) // 2 + 1:
            errors.append("insufficient distinct contributors")
        if any(s["checksum"] not in trained.get(s["node_id"], set()) for s in sources):
            errors.append("unknown learned report")
        if any(installed[p].get(identifier) != entry["checksum"] for p in peers):
            errors.append("install missing or inconsistent")
    return versions


def audit(run, metadata):
    states = {p.stem: json.loads(p.read_text()) for p in (run / "state").glob("node*.json")}
    counts, trained, installed, errors = {}, {}, {}, []
    prefixes = []
    observed_faults = set()
    for peer, state in states.items():
        path = run / "runs/demo" / f"{peer}.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        observed_faults.update(row.get("fault_id") for row in rows
                               if row["event"] == "emulated_drop")
        counts[peer], trained[peer], installed[peer], issues = inspect_events(rows)
        errors.extend(f"{peer} {issue}" for issue in issues)
        prefixes.append(state["log"][:state["commit_index"] + 1])
    if len(states) != 5 or any(prefix != prefixes[0] for prefix in prefixes):
        errors.append("incomplete or divergent committed prefixes")
    for a in prefixes:
        for b in prefixes:
            n = min(len(a), len(b))
            if a[:n] != b[:n]:
                errors.append("conflict at a shared commit index")
    versions = check_versions(max(prefixes, key=len, default=[]), states, trained, installed, errors)
    ledger = run / "runs/demo/fault-events.jsonl"
    completed = ledger.exists() and "learning_experiment_finished" in ledger.read_text(encoding="utf8")
    if ledger.exists():
        scheduled = {row["id"] for line in ledger.read_text(encoding="utf8").splitlines()
                     if (row := json.loads(line))["event"] == "outage_started"}
        for missing in sorted(scheduled - observed_faults):
            errors.append(f"outage {missing} had no observed message drop")
    result = dict(peers=counts, versions=versions, errors=errors, completed=completed,
                  flower_verified=(run / "matched_resume_evidence.json").exists())
    output = run / "learning-audit.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf8")
    sidecar(output, metadata)
    print(dict(peers=counts, versions=len(versions), errors=errors, completed=completed,
               flower_verified=result["flower_verified"]), flush=True)
    return result
