"""Matched simulator study of conventional Raft and contribution forwarding.

The manifest is written before outcomes; existing evidence is never overwritten.
"""
from dataclasses import asdict, replace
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

from run_revision11_3 import TREATMENTS as LEGACY
from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import HORIZON, Method
from src.baselines.revision11_4_scenarios import CASES, plan


A, B, C, D, E = LEGACY
TREATMENTS = LEGACY + (
    replace(A, name="F_pre_vote", pre_vote=True),
    replace(A, name="G_check_quorum", check_quorum=True),
    replace(A, name="H_conventional", pre_vote=True, check_quorum=True),
    replace(A, name="I_conventional_generic", pre_vote=True, check_quorum=True,
            relay_mode="generic_ungated"),
    replace(A, name="J_conventional_witness", pre_vote=True, check_quorum=True,
            relay_mode="witness"),
    replace(A, name="K_ungated_generic", relay_mode="generic_ungated"),
    replace(A, name="L_local_forward", relay_mode="local"),
    replace(A, name="M_evidence_matched", relay_mode="evidence_matched"),
)
PAIRS = (("F_pre_vote", "A_direct"), ("G_check_quorum", "A_direct"),
         ("H_conventional", "A_direct"), ("H_conventional", "B_timeout"),
         ("K_ungated_generic", "A_direct"), ("C_witness_relay", "A_direct"),
         ("I_conventional_generic", "H_conventional"),
         ("J_conventional_witness", "H_conventional"),
         ("C_witness_relay", "E_generic_relay"),
         ("C_witness_relay", "K_ungated_generic"),
         ("C_witness_relay", "L_local_forward"),
         ("C_witness_relay", "M_evidence_matched"),
         ("J_conventional_witness", "I_conventional_generic"),
         ("D_relay_timeout", "C_witness_relay"),
         ("D_relay_timeout", "I_conventional_generic"))
SEEDS = tuple(range(57000, 57005))
RESERVED = tuple(range(58000, 58050))
EFFECT_MARGIN_MS = 40.0
TRAFFIC_MARGIN_BYTES = 5000


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf8")


def restricted(row):
    return row.get("recovery_ms") if row.get("status") == "complete" else HORIZON


def manifest(seeds, cases, phase):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    return dict(experiment="revision11_4_matched_simulator", phase=phase,
                created_at=datetime.now(timezone.utc).isoformat(), git_commit=head,
                python=sys.version, platform=platform.platform(), seeds=seeds, cases=cases,
                reserved_evaluation_seeds=RESERVED, methods=[asdict(m) for m in TREATMENTS],
                effect_margin_ms=EFFECT_MARGIN_MS, traffic_margin_bytes=TRAFFIC_MARGIN_BYTES,
                bootstrap_seed=114, horizon_ms=HORIZON,
                source="deterministic simulated Raft messages and application workload",
                measurement="Trial event/transport ledgers; incomplete executions restricted to horizon",
                protocol_activation="variants enabled at 650 ms after common healthy election",
                schedule="legacy relay scenarios unchanged; extra scenarios in revision11_4_scenarios")


def run_trials(path, seeds, cases):
    rows = []
    with path.open("x", encoding="utf8") as stream:
        for seed in seeds:
            for case in cases:
                block = []
                for method in TREATMENTS:
                    try:
                        row = Trial(seed, case, method, scenario_plan=plan).run()
                    except Exception as error:
                        row = dict(seed=seed, case=case, method=method.name,
                                   status="execution_error", error=repr(error))
                    block.append(row)
                    rows.append(row)
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
                    stream.flush()
                schedules = {r.get("schedule_id") for r in block}
                digests = {r.get("workload", {}).get("reference_digest") for r in block}
                if len(schedules) != 1 or len(digests) != 1 or None in schedules:
                    raise RuntimeError(f"matched-condition violation: {seed}, {case}")
    return rows


def summary(rows):
    result = {}
    for method in TREATMENTS:
        own = [r for r in rows if r["method"] == method.name]
        completed = [r for r in own if r["status"] == "complete"]
        times = [r["recovery_ms"] for r in completed]
        valid = [r for r in own if "traffic" in r]
        result[method.name] = dict(trials=len(own), completed=len(completed),
            incomplete=len(own)-len(completed), mean_completed_ms=mean(times) if times else None,
            median_completed_ms=median(times) if times else None,
            p95_completed_ms=float(np.percentile(times, 95)) if times else None,
            restricted_mean_ms=mean(restricted(r) for r in own),
            total_bytes=mean(r["traffic"]["total_bytes"] for r in valid) if valid else None,
            elections=mean(r["elections"] for r in valid) if valid else None,
            handovers=mean(r["handovers"] for r in valid) if valid else None,
            pre_vote_attempts=sum(r.get("pre_vote_attempts", 0) for r in own),
            check_quorum_stepdowns=sum(r.get("check_quorum_stepdowns", 0) for r in own),
            safety_errors=sum(r["status"] == "safety_error" for r in own))
    return result


def comparisons(rows, seeds, cases):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    output = {}
    for candidate, control in PAIRS:
        records, blocks = [], []
        for seed in seeds:
            own = []
            for case in cases:
                a, b = lookup[seed, case, candidate], lookup[seed, case, control]
                delta = restricted(b) - restricted(a)
                own.append(delta)
                records.append(dict(seed=seed, case=case, improvement_ms=delta,
                                    candidate_status=a["status"], control_status=b["status"],
                                    traffic_delta_bytes=(a["traffic"]["total_bytes"]-
                                                         b["traffic"]["total_bytes"])))
            blocks.append(mean(own))
        rng = np.random.default_rng(114)
        boots = [mean(rng.choice(blocks, len(blocks), replace=True)) for _ in range(2000)]
        values = [r["improvement_ms"] for r in records]
        output[f"{candidate} vs {control}"] = dict(
            positive_means_faster=True, mean_ms=mean(values), median_ms=median(values),
            improved=sum(v > 0 for v in values), unchanged=sum(v == 0 for v in values),
            degraded=sum(v < 0 for v in values), worst_degradation_ms=max(0, -min(values)),
            p95_difference_ms=float(np.percentile(values, 95)),
            relative_to_control=mean(values)/mean(restricted(lookup[s, c, control])
                                                  for s in seeds for c in cases),
            mean_traffic_delta_bytes=mean(r["traffic_delta_bytes"] for r in records),
            seed_block_95ci_ms=list(np.percentile(boots, [2.5, 97.5])),
            seed_block_means_ms=blocks, observations=records)
    return output


def scenario_summary(rows):
    output = {}
    for case in CASES:
        output[case] = {}
        for method in TREATMENTS:
            own = [r for r in rows if r["case"] == case and r["method"] == method.name]
            if own:
                output[case][method.name] = dict(completed=sum(r["status"] == "complete" for r in own),
                    trials=len(own), restricted_mean_ms=mean(restricted(r) for r in own),
                    mean_elections=mean(r.get("elections", 0) for r in own),
                    mean_bytes=mean(r["traffic"]["total_bytes"] for r in own))
    return output


def selections(rows):
    output = []
    for row in rows:
        relay = row.get("workload", {}).get("relay", {})
        for event in relay.get("events", []):
            if event["kind"] == "relay_attempt":
                output.append(dict(seed=row["seed"], case=row["case"], method=row["method"],
                                   **event))
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    seeds = SEEDS[:1] if args.pilot else SEEDS
    cases = CASES[:4] if args.pilot else CASES
    root = args.output or Path("results/revision11/11_4") / ("pilot" if args.pilot else "matched")
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to overwrite evidence: {root}")
    write(root / "manifest.json", manifest(seeds, cases, "pilot" if args.pilot else "full"))
    rows = run_trials(root / "raw_trials.jsonl", seeds, cases)
    write(root / "summary.json", summary(rows))
    write(root / "comparisons.json", comparisons(rows, seeds, cases))
    write(root / "scenario_summary.json", scenario_summary(rows))
    write(root / "forwarding_selections.json", selections(rows))
    write(root / "checksums.json", {p.name: sha256(p.read_bytes()).hexdigest()
                                    for p in root.iterdir() if p.is_file()})
    print(f"{root}: {len(rows)} trials")


if __name__ == "__main__":
    main()
