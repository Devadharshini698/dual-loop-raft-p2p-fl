"""Repeat seeded RQ experiments and report mean and 95% confidence intervals."""
from __future__ import annotations
import argparse
import csv
import json
from experiment_artifacts import run_directory, sidecar
from run_evaluation import rq_metadata
from collections import defaultdict
from pathlib import Path
import numpy as np
from src.evaluation import run_experiments

def repeated_evaluation(runs: int = 30, seed: int = 42, raw=None) -> list[dict]:
    grouped: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)
    for offset in range(runs):
        evidence, inputs = {}, {}
        observations = run_experiments(seed + offset, evidence, inputs)
        if raw is not None:
            raw.append(dict(seed=seed+offset, metrics=observations, trials=evidence, observations=inputs))
        for row in observations:
            key = (row["rq"], row["variant"], row["metric"], row["unit"])
            values = grouped[key]
            if row["value"] is not None:
                values.append(float(row["value"]))
    rows = []
    for (rq, variant, metric, unit), values in sorted(grouped.items()):
        interval = [None, None]
        if len(values) >= 10:
            means = np.random.default_rng(42).choice(values, (2000,len(values))).mean(axis=1)
            interval = np.percentile(means, [2.5,97.5]).tolist()
        rows.append({"rq": rq, "variant": variant, "metric": metric, "unit": unit,
                     "runs": runs, "observed": len(values), "missing": runs-len(values),
                     "mean": float(np.mean(values)) if values else None,
                     "ci_low": interval[0], "ci_high": interval[1]})
    return rows

def write_statistics(rows: list[dict], output: str | Path) -> Path:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    if args.runs < 2:
        raise SystemExit("--runs must be at least 2")
    raw = []
    output = Path(args.output) if args.output else run_directory("repeated") / "rq_statistics.csv"
    summary = repeated_evaluation(args.runs, args.seed, raw)
    meta = rq_metadata(list(range(args.seed, args.seed+args.runs)))
    meta.update(experiment_type="repeated_rq", measurement_method=meta["measurement_method"]+
                " Conditional averages and seed bootstrap, 2000 draws, seed 42, minimum 10 observations.")
    source = output.with_suffix(".trials.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with source.open("x", encoding="utf8") as stream:
        json.dump(raw, stream, allow_nan=False)
    sidecar(source, meta)
    print(write_statistics(summary, output))
    sidecar(output, meta)

if __name__ == "__main__":
    main()
