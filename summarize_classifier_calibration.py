"""Read-only post-hoc diagnostics for a frozen calibration experiment."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np

from experiment_artifacts import provenance, run_directory, sidecar
from src.ml.selective_metrics import classification, quantiles


def historical(path):
    with path.open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    by_policy = {}
    for policy in dict.fromkeys(r["policy"] for r in rows):
        trials = [r for r in rows if r["policy"] == policy]
        by_policy[policy] = {}
        for cause in ("link", "crash"):
            subset = [r for r in trials if r["fault"] == cause]
            p = np.array([[float(r["link_probability"]), float(r["crash_probability"])] for r in subset])
            p = np.column_stack([p, 1 - p.sum(axis=1)])
            by_policy[policy][cause] = dict(
                probabilities=quantiles(p), entropy=quantiles([float(r["entropy"]) for r in subset]),
                confidence=quantiles(p.max(axis=1)), readiness="assumed_true_in_legacy_runner",
                decisions=Counter(r["decision"] for r in subset),
                fallback=Counter(r["fallback_reason"] for r in subset if r["fallback_reason"]),
                replies=Counter(r["witness_replies"] for r in subset))
    return by_policy


def diagnostics(groups):
    rows = [r for group in groups for r in group]
    detail = {}
    for label in range(3):
        subset = [r for r in rows if r["truth"] == label]
        vectors = np.asarray([r["features"] for r in subset])
        detail[label] = dict(size=len(subset), mean=vectors.mean(axis=0).tolist(),
                             quantiles=quantiles(vectors),
                             zero_variance=np.where(vectors.std(axis=0) < 1e-12)[0].tolist(),
                             witness_counts=Counter(str((r["alive"], r["replies"])) for r in subset))
    crashes = [r for r in rows if r["truth"] == 1]
    confirmed = [r for r in crashes if r["resolution_received"] and r["resolution_boot"] > r["boot"]]
    return dict(features=detail, crash_gaps=len(crashes), eventual_boot_confirmation=len(confirmed),
                resolution_delay_ms=quantiles([r["resolved_ms"]-r["started_ms"] for r in confirmed]),
                unresolved=Counter(r["truth"] for r in rows if r["status"] != "resolved"))


def transfer(history, validation):
    result = {}
    for name, arm in history.items():
        changes = []
        for item in arm["installs"]:
            for peer, group in enumerate(validation):
                y = [r["truth"] for r in group]
                old = classification(y, item["before"][peer])
                new = classification(y, item["after"][peer])
                changes.append(dict(peer=peer, version=item["version"], before=old["macro_f1"],
                                    after=new["macro_f1"], delta=new["macro_f1"]-old["macro_f1"],
                                    crash_recall_delta=new["rare_crash_recall"]-old["rare_crash_recall"]))
        if changes:
            result[name] = changes
    return result


def native(root):
    result = {}
    for path in sorted((root / "runs/demo").glob("node*.jsonl")):
        rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        predictions = [r for r in rows if "planner" in r]
        result[path.stem] = dict(labels=Counter(r["label"] for r in rows if r["event"] == "label_resolved"),
                                 fallback=Counter(r["fallback_reason"] for r in predictions if r["fallback_reason"]),
                                 ready=sum(r["classifier_ready"] for r in predictions),
                                 applied=sum(r["timer_applied"] for r in predictions),
                                 replay=max((r.get("replay_updates", 0) for r in rows), default=0),
                                 drift_events=sum(r.get("drift_detected", False) for r in rows
                                                  if r["event"] == "label_resolved"),
                                 entropy=quantiles([r["entropy"] for r in predictions]),
                                 confidence=quantiles([max(r["prediction"]) for r in predictions]))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("study", type=Path)
    parser.add_argument("native", type=Path)
    args = parser.parse_args()
    def read(name):
        return json.loads((args.study / (name+".json")).read_text(encoding="utf8"))

    result = dict(historical=historical(Path("results/recovery_classifier/trials.csv")),
                  test=diagnostics(read("test_observations")), rare=diagnostics(read("rare_observations")),
                  installation_effects=transfer(read("training_history"), read("validation")),
                  native=native(args.native))
    output = run_directory("calibration_diagnostics") / "diagnostics.json"
    output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    meta = provenance("calibration_diagnostics", [*range(42,72), *range(100,130), *range(6000,6005),
                                                  *range(7000,7005), *range(7100,7105), 9001],
                      dict(study=str(args.study), native=str(args.native)), "Frozen raw traces",
                      "Post-hoc feature, calibration and installation diagnostics")
    sidecar(output, meta)
    print(output)


if __name__ == "__main__":
    main()
