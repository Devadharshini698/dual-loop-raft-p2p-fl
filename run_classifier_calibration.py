"""Bounded calibration pilot. Run --pilot before --held-out."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

from experiment_artifacts import provenance, run_directory, sidecar
from src.calibration_training import TRAIN, VALIDATION, TEST, ARMS, training_data, evaluation_data
from src.calibration_study import (compare, evidence, flatten, label_comparisons, outcomes,
                                   policies, train_arms)
from src.evaluation_protocol import _schedule
from src.gap_diagnostics import gap_records
from src.ml.selective_metrics import classification, label_metrics, selective
from src.ml.slow_loop import SlowFederatedAggregator
from src.selective_recovery import paired


def save(folder, name, value, metadata):
    path = folder / (name + ".json")
    with path.open("x", encoding="utf8") as out:
        json.dump(value, out, allow_nan=False, separators=(",", ":"))
    sidecar(path, metadata)


def settings(models, controls):
    return {name: dict(temperature=controls[name]["params"]["temperature"],
                       thresholds=controls[name]["params"]["thresholds"],
                       counts=[e.class_counts.tolist() for e in engines],
                       encoders=[SlowFederatedAggregator.checksum(e.classifier.get_encoder_weights())
                                 for e in engines],
                       heads=[hashlib.sha256(e.classifier.Wh.tobytes()+e.classifier.bh.tobytes()).hexdigest()
                              for e in engines]) for name, engines in models.items()}


def references(train, groups):
    rows = flatten(groups)
    truth = [r["truth"] for r in rows]
    labels = [r["label"] for r in flatten(flatten(train)) if r["label"] >= 0]
    majority = int(np.bincount(labels).argmax())
    scores = np.tile(np.eye(3)[majority], (len(rows), 1))
    return dict(majority=majority, majority_metrics=classification(truth, scores),
                witness_only=selective(truth, [evidence(r) for r in rows]))


def rare_groups():
    seeds = range(7100, 7105)
    return [list(gap_records(seed, "custom", plan=_schedule(seed, "B", True),
                             guarded=True, end_ms=12600)) for seed in seeds]


def evaluate(folder, groups, train, models, controls, metadata, prefix):
    save(folder, prefix+"_observations", groups, metadata)
    results = {}
    for name, engines in models.items():
        results[name] = compare(engines, groups, controls[name]["params"])
    save(folder, prefix+"_metrics", dict(models=results, references=references(train, groups)), metadata)
    for name, data in results.items():
        scores = data["calibrated"]
        print(name, round(scores["macro_f1"], 4), round(scores["rare_crash_recall"], 4),
              round(scores["brier"], 4), round(scores["reliability"]["ece"], 4),
              data["gates"]["combined"]["issued"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pilot", action="store_true")
    mode.add_argument("--held-out", type=Path, help="pilot directory containing frozen settings")
    args = parser.parse_args()
    name = "calibration_pilot" if args.pilot else "calibration_heldout"
    folder = run_directory(name)
    print(folder, flush=True)
    config = dict(training=list(TRAIN), validation=list(VALIDATION), test=list(TEST),
                  rare=list(range(7100, 7105)), arms=[a.name for a in ARMS],
                  initialization=42, development_only=args.pilot)
    metadata = provenance(name, list(TRAIN)+list(VALIDATION) if args.pilot else list(TEST)+config["rare"],
                          config, "Delivered protocol observations and independent scoring ledger",
                          "Chronological updates, frozen peer predictions and paired simulated Raft recovery")
    train, validation = training_data(), evaluation_data(VALIDATION)
    models, controls, trials = train_arms(train, validation)
    frozen = settings(models, controls)
    save(folder, "frozen", frozen, metadata)
    if args.held_out:
        prior = json.loads((args.held_out / "frozen.json").read_text())
        if frozen != prior:
            raise ValueError("settings differ from the development checkpoint")
    save(folder, "training", train, metadata)
    save(folder, "validation", validation, metadata)
    save(folder, "training_history", controls, metadata)
    save(folder, "validation_recovery", trials, metadata)
    if args.pilot:
        evaluate(folder, validation, train, models, controls, metadata, "development")
        return
    heldout(folder, train, models, controls, metadata)


def heldout(folder, train, models, controls, metadata):
    groups = evaluation_data(TEST)
    evaluate(folder, groups, train, models, controls, metadata, "test")
    evaluate(folder, rare_groups(), train, models, controls, metadata, "rare")
    save(folder, "label_quality", label_comparisons(TEST), metadata)
    start = time.process_time()
    trials = paired(TEST, policies(models, controls))
    save(folder, "recovery", trials, metadata)
    save(folder, "recovery_metrics", dict(summary=outcomes(trials), process_cpu_s=time.process_time()-start),
         metadata)


if __name__ == "__main__":
    main()
