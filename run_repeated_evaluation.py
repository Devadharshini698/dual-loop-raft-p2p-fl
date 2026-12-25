"""Repeat seeded RQ experiments and report mean and 95% confidence intervals."""
from __future__ import annotations
import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path
import numpy as np
from src.evaluation import run_experiments

def repeated_evaluation(runs: int = 30, seed: int = 42) -> list[dict]:
    grouped: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)
    for offset in range(runs):
        for row in run_experiments(seed + offset):
            key = (row["rq"], row["variant"], row["metric"], row["unit"])
            grouped[key].append(float(row["value"]))
    rows = []
    for (rq, variant, metric, unit), values in sorted(grouped.items()):
        std = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
        rows.append({"rq": rq, "variant": variant, "metric": metric, "unit": unit,
                     "runs": len(values), "mean": float(np.mean(values)),
                     "ci95": 1.96 * std / math.sqrt(len(values))})
    return rows

def write_statistics(rows: list[dict], output: str | Path) -> Path:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="results/rq_statistics_30_runs.csv")
    args = parser.parse_args()
    if args.runs < 2:
        raise SystemExit("--runs must be at least 2")
    print(write_statistics(repeated_evaluation(args.runs, args.seed), args.output))

if __name__ == "__main__":
    main()
