"""Recompute native predictions and learned aggregates from retained peer traces."""
import argparse
import json
from pathlib import Path

import numpy as np

from experiment_artifacts import provenance, run_directory, sidecar
from physical_testbed.learning_state import head
from physical_testbed.native_encoder import INITIAL, digest, weights_of
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.online import OnlineLearner, LearningOptions
from src.ml.calibration import temperature_scale
from src.ml.self_labeler import FailureLabel
from src.ml.slow_loop import EncoderReport, SlowFederatedAggregator


def require(valid, message):
    if not valid:
        raise ValueError(message)


def committed(root):
    states = [json.loads(path.read_text()) for path in sorted((root / "state").glob("node*.json"))]
    require(len(states) == 5, "missing voter")
    prefixes = [s["log"][:s["commit_index"] + 1] for s in states]
    require(all(p == prefixes[0] for p in prefixes), "prefix mismatch")
    versions = {}
    base = INITIAL
    for _, entry in prefixes[0]:
        if isinstance(entry, dict) and entry.get("type") == "encoder_version":
            version = entry["version_id"]
            if version in versions:
                require(entry == versions[version], "conflicting version reuse")
                continue
            require(digest({k: v for k, v in entry.items() if k != "version_id"}) == version,
                    "invalid version identifier")
            require(entry["base"] == base, "nonlinear version chain")
            versions[version] = entry
            base = version
    return versions


def check_prediction(row, engine, version):
    model = engine.classifier
    require(row["version"] == version and row["updates"] == engine.trained_labels,
            "prediction used a different model or training count")
    require(row["classifier_ready"] == engine.is_ready and row["counts"] == engine.class_counts.tolist(),
            "readiness mismatch")
    require(row["head"] == digest(head(model)), "wrong local head")
    require(row["checksum"] == SlowFederatedAggregator.checksum(model.get_encoder_weights()),
            "wrong encoder")
    predicted = model.predict_proba(np.asarray(row["features"]))
    predicted = temperature_scale([predicted], row.get("temperature", 1.))[0]
    require(np.allclose(predicted, row["prediction"], rtol=1e-12, atol=1e-14), "score mismatch")
    if row["timer_applied"]:
        require(engine.is_ready and row["planner"] == "likely_link"
                and predicted[0] >= row.get("thresholds", [.60])[0]
                and model.predictive_entropy(predicted) <= .75,
                "unsafe advice")


def replay_peer(path, versions, trained, options):
    engine = FastLoopNodeEngine()
    learner = OnlineLearner(engine, options)
    model = engine.classifier
    version = INITIAL
    checked, installs, restarts = 0, [], 0
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        kind = row["event"]
        if kind == "encoder_installed":
            version = row["version"]
            model.set_encoder_weights(weights_of(versions[version]))
            require(row["head_before"] == row["head_after"] == digest(head(model)), "head changed")
            installs.append(version)
        elif kind == "learning_restored":
            require(row["version"] == version and row["head"] == digest(head(model)), "restart mismatch")
            require(row["updates"] == engine.trained_labels, "restart count mismatch")
            require(row["checksum"] == SlowFederatedAggregator.checksum(model.get_encoder_weights()),
                    "restart encoder mismatch")
            restarts += 1
        elif kind in ("suspicion_started", "prediction"):
            check_prediction(row, engine, version)
            checked += 1
        elif kind == "label_resolved" and row["trained"]:
            learner.train(np.asarray(row["features"]), FailureLabel[row["label"]], row["confidence"])
            weights = model.get_encoder_weights()
            require(row["encoder_after"] == SlowFederatedAggregator.checksum(weights), "training mismatch")
            require(row["head"] == digest(head(model)), "personalized update mismatch")
            trained[path.stem, version, row["updates"]] = weights
    require(installs == list(versions), "peer did not install all committed versions")
    return dict(predictions=checked, updates=engine.trained_labels, counts=engine.class_counts.tolist(),
                restarts=restarts-1, head=digest(head(model)))


def verify_aggregates(versions, trained):
    aggregator = SlowFederatedAggregator()
    counts = []
    for entry in versions.values():
        reports = []
        for source in entry["sources"]:
            name = source["node_id"]
            weights = trained[name, entry["base"], source["total"]]
            require(aggregator.checksum(weights) == source["checksum"], "wrong source update")
            reports.append(EncoderReport(name, weights, source["confidence"], source["drift"],
                                         source["samples"], np.asarray(source["classes"])))
        require(len(reports) >= 3, "too few reports")
        aggregate = aggregator.aggregate(reports)
        require(aggregator.checksum(aggregate) == entry["checksum"], "aggregate mismatch")
        counts.append(len(reports))
    return counts


def verify(root):
    versions = committed(root)
    config = json.loads((root / "lab.json").read_text())
    options = LearningOptions(config.get("class_weighting", False), config.get("replay_per_class", 0))
    trained = {}
    peers = {p.stem: replay_peer(p, versions, trained, options)
             for p in sorted((root / "runs/demo").glob("node*.jsonl"))}
    require(len(peers) == 5, "missing peer trace")
    return dict(peers=peers, contributing_peers=verify_aggregates(versions, trained))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    root = parser.parse_args().run
    result = verify(root)
    output = run_directory("native_replay") / "verification.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf8")
    seed = json.loads((root / "provenance.json").read_text())["seed"]
    metadata = provenance("native_learning_replay", seed, {"run": str(root)},
                          "Original peer traces and durable Raft logs",
                          "Recompute online updates, predictions and shared aggregates")
    sidecar(output, metadata)
    print(output, result)
