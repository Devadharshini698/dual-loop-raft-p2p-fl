"""Predeclared, paired simulator-only contribution relay study."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
import argparse
import json
import platform
import subprocess
import sys

import numpy as np

from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import HORIZON, Method
from src.baselines.relay_scenarios import CASES, plan


TREATMENTS = (
    Method("A_direct", "standard", delivery_ack=True),
    Method("B_timeout", "witness", delivery_ack=True),
    Method("C_witness_relay", "standard", relay_mode="witness", delivery_ack=True),
    Method("D_relay_timeout", "witness", relay_mode="witness", delivery_ack=True),
    Method("E_generic_relay", "standard", relay_mode="generic", delivery_ack=True),
)
PAIRS = (("B_timeout", "A_direct"), ("C_witness_relay", "A_direct"),
         ("D_relay_timeout", "B_timeout"), ("D_relay_timeout", "C_witness_relay"),
         ("C_witness_relay", "E_generic_relay"))


def git_head():
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf8")


def selected(args):
    if args.pilot:
        return (56000,), CASES[:7]
    return tuple(range(56000, 56006)), CASES


def manifest(args, seeds, cases):
    return dict(experiment="revision11_3_simulator_relay", phase="pilot" if args.pilot else "full",
                created_at=datetime.now(timezone.utc).isoformat(), git_commit=git_head(),
                python=sys.version, platform=platform.platform(), seeds=seeds, cases=cases,
                methods=[asdict(m) for m in TREATMENTS], horizon_ms=HORIZON,
                source="deterministic simulated messages and Raft/FedAvg state",
                measurement="Trial event and transport ledgers; incomplete trials right-censored",
                fault_schedule="relay_scenarios.plan, seeded separately from transport/elections")


def run_trials(path, seeds, cases):
    rows = []
    with path.open("x", encoding="utf8") as stream:
        for seed in seeds:
            for case in cases:
                for method in TREATMENTS:
                    try:
                        result = Trial(seed, case, method, scenario_plan=plan).run()
                    except Exception as error:
                        result = dict(seed=seed, case=case, method=method.name,
                                      status="execution_error", error=repr(error))
                    rows.append(result)
                    stream.write(json.dumps(result, allow_nan=False) + "\n")
                    stream.flush()
    return rows


def percentile(values, q):
    return float(np.percentile(values, q)) if values else None


def method_summary(rows):
    out = {}
    for method in TREATMENTS:
        own = [r for r in rows if r["method"] == method.name]
        complete = [r for r in own if r["status"] == "complete"]
        durations = [r["recovery_ms"] for r in complete]
        out[method.name] = dict(trials=len(own), complete=len(complete),
            incomplete=len(own)-len(complete), completion_rate=len(complete)/len(own),
            mean_ms=mean(durations) if durations else None,
            median_ms=median(durations) if durations else None,
            p95_ms=percentile(durations, 95), iqr_ms=(percentile(durations, 75)-percentile(durations, 25)) if durations else None,
            max_ms=max(durations) if durations else None,
            total_bytes=mean([r["traffic"]["total_bytes"] for r in own if "traffic" in r]),
            application_bytes=mean([r["traffic"]["application_bytes"] for r in own if "traffic" in r]),
            elections=mean([r["elections"] for r in own if "elections" in r]),
            handovers=mean([r["handovers"] for r in own if "handovers" in r]),
            safety_errors=sum(r["status"] == "safety_error" for r in own))
    return out


def restricted_time(row):
    return row["recovery_ms"] if row["status"] == "complete" else HORIZON


def paired(rows, seeds, cases):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    output = {}
    for candidate, control in PAIRS:
        by_seed = []
        differences = []
        for seed in seeds:
            block = []
            for case in cases:
                a, b = lookup[(seed, case, candidate)], lookup[(seed, case, control)]
                delta = restricted_time(b)-restricted_time(a)
                block.append(delta)
                differences.append(dict(seed=seed, case=case, difference_ms=delta,
                                        candidate_status=a["status"], control_status=b["status"]))
            by_seed.append(mean(block))
        rng = np.random.default_rng(113)
        bootstrap = [mean(rng.choice(by_seed, len(by_seed), replace=True)) for _ in range(2000)]
        values = [r["difference_ms"] for r in differences]
        output[f"{candidate} vs {control}"] = dict(
            convention="positive means candidate shorter restricted completion time",
            improved=sum(v > 0 for v in values), unchanged=sum(v == 0 for v in values),
            degraded=sum(v < 0 for v in values), mean_ms=mean(values), median_ms=median(values),
            worst_degradation_ms=max([0]+[-v for v in values]),
            seed_block_95ci_ms=[percentile(bootstrap, 2.5), percentile(bootstrap, 97.5)],
            seed_block_means_ms=by_seed, observations=differences)
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    seeds, cases = selected(args)
    root = args.output or Path("results/revision11/11_3") / ("pilot" if args.pilot else "matched")
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to overwrite existing evidence: {root}")
    write_json(root / "manifest.json", manifest(args, seeds, cases))
    rows = run_trials(root / "raw_trials.jsonl", seeds, cases)
    write_json(root / "summary.json", method_summary(rows))
    write_json(root / "paired.json", paired(rows, seeds, cases))
    write_json(root / "checksums.json", {p.name: sha256(p.read_bytes()).hexdigest()
                                          for p in root.iterdir() if p.is_file()})
    print(root, len(rows), "trials")


if __name__ == "__main__":
    main()
