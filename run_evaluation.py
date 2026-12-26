"""Run deterministic RQ1-RQ5 experiments and write Markdown/CSV results."""

from __future__ import annotations

import csv
import json
import argparse
from experiment_artifacts import provenance, run_directory, sidecar
from src.fl.p2p_fl_task import flower_runtime_status
from pathlib import Path
from time import perf_counter

from src.evaluation import run_experiments


def write_results(rows: list[dict],
                  output_dir: str | Path = "results", evidence=None, observations=None) -> tuple[Path, Path]:
    directory = run_directory("rq", output_dir)
    if not rows or len({r["seed"] for r in rows}) != 1:
        raise ValueError("one seed per RQ artifact required")
    metadata = rq_metadata(rows[0]["seed"])
    csv_path = directory / "rq_metrics.csv"
    markdown_path = directory / "rq_summary.md"
    with csv_path.open("x", newline="", encoding="utf-8") as handle:
        fields = ["rq", "variant", "metric", "value", "unit", "seed"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    lines = ["# RQ Evaluation Summary", "", f"Seed {metadata['seed']} | Git {metadata['git_commit']}", "",
             metadata["measurement_method"], "",
             "Synthetic seeded benchmarks for implementation validation. "
             "Results are not deployment measurements. Wall timing is "
             "machine-dependent and can vary between runs.", ""]
    for rq in ("RQ1", "RQ2", "RQ3", "RQ4", "RQ5"):
        lines.extend([f"## {rq}", "", "| Variant | Metric | Value | Unit |",
                      "|---|---|---:|---|"])
        lines.extend(
            f"| {row['variant']} | {row['metric']} | {row['value'] if row['value'] is not None else 'Unavailable'} | {row['unit']} |"
            for row in rows if row["rq"] == rq
        )
        lines.append("")
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
    for name, raw in (("rq5_trials.json", evidence), ("rq1_4_observations.json", observations)):
        if raw is not None:
            trace_path = directory / name
            trace_path.write_text(json.dumps(raw, indent=2, allow_nan=False), encoding="utf8")
            sidecar(trace_path, metadata)
    sidecar(markdown_path, metadata)
    sidecar(csv_path, metadata)
    return markdown_path, csv_path


def rq_metadata(seed):
    settings = dict(rq1="training seeds 0–23, test seed +1000, 6 epochs, resolved gaps",
                    rq2="12 fault streams, 100 ms sampling, 20 samples, sustained 85% agreement",
                    rq3="5 peers × 100 samples, 60 A + 40 B, 5% restart schedule probability, 20-step exchanges, 500 B test",
                    rq4="one unavailable round, 8 timed rounds, 80% target, 1000 virtual ms per round",
                    rq5="5 voters, 4 clients, 4 seeds starting at 1000+4*seed, both faults and stages, "
                        "message transition timestamps plus 5 ms inspection, 1560 ms horizon, classifier trained on seeds 0–23",
                    runtime=flower_runtime_status())
    settings.update(rq3_variants={"fast": "local drift adaptation", "slow": "fixed LR plus sharing",
                    "unweighted": "local adaptation plus uniform sharing", "full": "drift-aware sharing"},
                    initialization="shared starting seed, fresh head seed+7000", tuning_trials=0,
                    rq5_inputs="same frozen model and observed features, two missed heartbeat intervals then 20 ms witness sampling",
                    network="half-open fault intervals, keyed packet loss and latency, fixed initial leader in RQ5",
                    rq1_diagnostics="six primary schedules, six additional held-out schedules reported separately")
    return provenance("rq_evaluation", seed, settings, "Protocol-visible message traces, separate scoring ledger and synthetic FedAvg holdouts",
                      "RQ1 resolved-gap labels vs injected state. RQ2 binary alarms vs node state. "
                      "RQ3 paired peer predictions. RQ4 validation curve, final test accuracy, wall clock and parameter sizes. "
                      "RQ5 verified committed round minus work-ready time and distinct link leader terms.")


if __name__ == "__main__":
    start = perf_counter()
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    evidence, observations = {}, {}
    rows = run_experiments(args.seed, evidence, observations)
    summary, metrics = write_results(rows, evidence=evidence, observations=observations)
    print(f"Wrote {summary} and {metrics} in {perf_counter() - start:.2f}s")
