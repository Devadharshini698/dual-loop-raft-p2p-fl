"""Compare recovery policies on shared synthetic interruptions and training traces."""
import argparse
import csv
from experiment_artifacts import run_directory, sidecar, provenance
from pathlib import Path

import numpy as np

from src.recovery_replay import CLASSIFIER_POLICIES, POLICIES, RecoveryTrial, Trace, fit_recovery_classifier


def replay(start_seed, seeds, model=None):
    if seeds < 1 or start_seed < 0:
        raise ValueError("use at least one nonnegative seed")
    policies = CLASSIFIER_POLICIES if model is not None else POLICIES
    if model is None:
        model = fit_recovery_classifier()
    if set(range(start_seed, start_seed + seeds)) & getattr(model, "training_seeds", set()):
        raise ValueError("evaluation seeds overlap training seeds")
    return [RecoveryTrial(Trace.generate(seed, fault, early), policy, model).run()
            for seed in range(start_seed, start_seed + seeds)
            for fault in ("link", "crash") for early in (False, True) for policy in policies]


def summarize(rows):
    summary = []
    for stage in ("all", "ready", "training"):
        for policy in dict.fromkeys(row["policy"] for row in rows):
            trials = [r for r in rows if r["policy"] == policy and
                      (stage == "all" or (stage == "ready") == (r["training_ms"] == 0))]
            times = [r["completion_ms"] for r in trials if r["completion_ms"] is not None]
            actions = [r for r in trials if r["decision"] != "fallback"]
            justified = sum(r["decision"] == "likely_" + r["fault"] for r in actions)
            summary.append(dict(stage=stage, policy=policy, completed=len(times), trials=len(trials),
                                median_ms=float(np.median(times)) if times else None,
                                p95_ms=float(np.percentile(times, 95)) if times else None,
                                spurious_handovers=sum(r["spurious_handovers"] for r in trials),
                                probes=sum(r["probes"] for r in trials),
                                acted=len(actions), justified=justified,
                                high_entropy=sum(r["fallback_reason"] == "high_entropy" for r in trials),
                                below_threshold=sum(r["fallback_reason"] == "below_action_threshold" for r in trials),
                                duplicate_updates_applied=sum(r["duplicate_updates_applied"] for r in trials if r["duplicate_updates_applied"] is not None),
                                incomplete=len(trials)-len(times)))
    return summary


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--start-seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--classifier", action="store_true")
    args = parser.parse_args()
    if args.start_seed < 24:
        parser.error("classifier evaluation seeds must be at least 24")
    model = fit_recovery_classifier() if args.classifier else None
    rows = replay(args.start_seed, args.seeds, model)
    summary = summarize(rows)
    study = 'recovery_classifier' if args.classifier else 'recovery_protocol'
    args.output = args.output or run_directory(study)
    args.output.mkdir(parents=True, exist_ok=True)
    meta = provenance(study, list(range(args.start_seed,args.start_seed+args.seeds)),
                      dict(policies=list(CLASSIFIER_POLICIES if args.classifier else POLICIES),
                           training_seeds=list(range(24)),
                           horizon_ms=1560, inspection_ms=5, stages=['ready','training']),
                      'Simulated Raft and FedAvg, ' + 'frozen classifier trained from protocol evidence',
                      'Observed committed round, distinct replacement leader terms and vote requests. '
                      'Completion percentiles are conditional on completion.')
    print(args.output)
    write_csv(args.output / "trials.csv", rows)
    write_csv(args.output / "summary.csv", summary)
    for filename in ('trials.csv', 'summary.csv'):
        sidecar(args.output / filename, meta)
    for row in summary:
        if row["stage"] != "all":
            continue
        print(row)


if __name__ == "__main__":
    main()
