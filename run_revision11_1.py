"""Append-only matched development benchmark for the Prompt 11.1 audit."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np

from run_baseline_benchmark import measure
from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import METHODS, START
from src.baselines.benchmark_metrics import aggregate, summary
from src.baselines.benchmark_training import fit, training_inputs
from src.calibration_training import evaluation_data
from src.matched_metrics import scores


METHOD_NAMES = ("standard", "witness_1", "witness_2", "witness_2_agreement",
                "matched_local", "matched_dual")
SCENARIOS = ("healthy", "delay", "asymmetric", "partial", "crash", "isolation", "overlap")


def write(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, indent=2)


def metadata(seeds):
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], text=True).strip())
    return dict(commit=commit, dirty_worktree=dirty, python=sys.version, numpy=np.__version__,
                platform=platform.platform(), generated_at=datetime.now(timezone.utc).isoformat(),
                experiment_type="development_matched_simulation", seeds=seeds,
                scenarios=SCENARIOS, methods=METHOD_NAMES, cluster_size=5,
                data_source="seeded simulator protocol events and held-out fault ledger",
                measurement_method="virtual event timestamps and serialized transmitted messages",
                fault_onset_ms=START)


def label_quality(data):
    rows = [row for peer in data for block in peer for row in block]
    resolved = [row for row in rows if row["label"] >= 0]
    matrix = scores([row["truth"] for row in resolved], [row["label"] for row in resolved])
    confidence = [row["weight"] for row in resolved]
    wrong = [row for row in resolved if row["truth"] != row["label"]]
    return dict(total=len(rows), resolved=len(resolved), unresolved=len(rows)-len(resolved),
                agreement=(len(resolved)-len(wrong))/len(resolved) if resolved else None,
                confusion=matrix, truth_distribution=dict(Counter(row["truth"] for row in rows)),
                label_distribution=dict(Counter(row["label"] for row in rows)),
                confidence=dict(min=min(confidence), median=float(np.median(confidence)),
                                p95=float(np.percentile(confidence, 95)), max=max(confidence)),
                incorrect_by_scenario=dict(Counter(row["scenario"] for row in wrong)),
                incorrect_examples=wrong[:8])


def train(data):
    methods = [m for m in METHODS if m.name in METHOD_NAMES and m.learner]
    validation = evaluation_data(range(8300, 8305))
    trained, info = {}, {}
    for method in methods:
        try:
            trained[method.name], info[method.name] = fit(method, data, validation)
            info[method.name]["status"] = "complete"
        except Exception as error:
            info[method.name] = dict(status="error", error_type=type(error).__name__, error=str(error))
    return trained, info


def communication_probe(seed=51000, case="partial"):
    method = next(m for m in METHODS if m.name == "witness_2_agreement")
    row = Trial(seed, case, method).run()
    return dict(traffic=row["traffic"], detail=row["traffic_detail"],
                messages=row["messages"], schedule_id=row["schedule_id"],
                recovery_ms=row["recovery_ms"], status=row["status"])


def reproducibility():
    same = [communication_probe() for _ in range(2)]
    cross = {}
    for salt in ("0", "37"):
        env = dict(os.environ, PYTHONHASHSEED=salt)
        command = [sys.executable, __file__, "--probe"]
        cross[salt] = json.loads(subprocess.check_output(command, env=env, text=True))
    totals = [row["traffic"]["total_bytes"] for row in [*same, *cross.values()]]
    return dict(within_process_equal=same[0] == same[1],
                across_process_equal=same[0] == cross["0"] == cross["37"],
                max_total_byte_difference=max(totals)-min(totals), observations=same+list(cross.values()))


def execute(folder, seeds, models):
    rows = []
    methods = [next(m for m in METHODS if m.name == name) for name in METHOD_NAMES]
    with (folder / "trials.jsonl").open("x", encoding="utf8") as stream:
        for seed in seeds:
            for case in SCENARIOS:
                for method in methods:
                    row = measure(seed, case, method, models.get(method.name, ()), False)
                    rows.append(row)
                    stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+"\n")
                    stream.flush()
            print(f"completed seed {seed}: {len(rows)} attempted", flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--start-seed", type=int, default=51000)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    if args.probe:
        print(json.dumps(communication_probe(), sort_keys=True))
        return
    if args.seeds < 1 or args.start_seed < 50000:
        parser.error("development seeds must start at 50000 or later")
    seeds = list(range(args.start_seed, args.start_seed + args.seeds))
    folder = args.output or Path("results/revision11/11_1") / datetime.now().strftime("development-%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "configuration.json", metadata(seeds))
    data = training_inputs()
    write(folder / "training_observations.json", data)
    write(folder / "label_quality.json", label_quality(data))
    models, info = train(data)
    write(folder / "training.json", info)
    write(folder / "communication_repro.json", reproducibility())
    rows = execute(folder, seeds, models)
    overview = summary(rows)
    overview["by_scenario"] = {name: {case: aggregate([row for row in rows if row["method"] == name
                                                      and row["case"] == case]) for case in SCENARIOS}
                               for name in METHOD_NAMES}
    write(folder / "summary.json", overview)
    print(folder, "attempted", len(rows), "completed", sum(r["status"] == "complete" for r in rows))


if __name__ == "__main__":
    main()
