"""No-new-policy matched validation of the 11.4 simpler recovery reference."""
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

from run_revision11_4 import TREATMENTS as PRIOR, restricted
from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import HORIZON, START
from src.baselines.revision11_4_scenarios import plan as prior_plan
from src.core.types import FaultType
from src.baselines.relay_scenarios import add


NAMES = ("A_direct", "B_timeout", "C_witness_relay", "D_relay_timeout",
         "E_generic_relay", "H_conventional", "I_conventional_generic",
         "J_conventional_witness")
ARMS = tuple(m for m in PRIOR if m.name in NAMES)
REPRESENTATIVE = ("healthy", "latency", "heartbeat_delay", "client_to_leader",
                  "leader_to_client", "bidirectional", "asymmetric", "early_restore",
                  "late_restore", "pending_before", "pending_after", "leader_crash",
                  "leader_isolation", "slow_client", "follower_isolation",
                  "temporary_loss", "majority_loss")
TARGETED = ("persistent_partial", "one_witness", "no_witness", "witness_failure",
            "witness_after_positive", "leader_replacement", "combined_failure",
            "no_outstanding_at_fault", "already_delivered_at_fault")
DEVELOPMENT = tuple(range(59000, 59005))
VALIDATION = tuple(range(60000, 60005))
FINAL_RESERVED = tuple(range(61000, 61050))
PAIRS = (("B_timeout", "A_direct", "installed"),
         ("C_witness_relay", "A_direct", "relay"),
         ("D_relay_timeout", "C_witness_relay", "installed"),
         ("E_generic_relay", "A_direct", "relay"),
         ("H_conventional", "A_direct", "prevote"),
         ("I_conventional_generic", "H_conventional", "relay"),
         ("J_conventional_witness", "I_conventional_generic", "relay"),
         ("I_conventional_generic", "J_conventional_witness", "relay"))
LATENCY_MARGIN_MS = 40.0
TRAFFIC_MARGIN_BYTES = 5000
TAIL_MARGIN_MS = 40.0
WORST_DEGRADATION_MS = 100.0


def plan(seed, case, leader, observer, peers, work):
    if case not in ("no_outstanding_at_fault", "already_delivered_at_fault"):
        return prior_plan(seed, case, leader, observer, peers, work)
    events, slow = prior_plan(seed, "healthy", leader, observer, peers, work)
    when = START + 600 if case == "no_outstanding_at_fault" else START - 200
    work.releases = dict.fromkeys(peers, when)
    add(events, START, START+500, FaultType.LINK_DROP, (observer, leader))
    return events, slow


def write(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf8")


def manifest(population, seeds, cases):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    return dict(experiment="revision11_5_no_new_policy", population=population,
        created_at=datetime.now(timezone.utc).isoformat(), git_commit=head,
        python=sys.version, platform=platform.platform(), seeds=seeds, cases=cases,
        final_reserved_seeds=FINAL_RESERVED, treatments=[asdict(m) for m in ARMS],
        scenario_source="revision11_4_scenarios plus two targeted timing controls",
        measurement="actual Trial protocol/workload event ledgers; simulated virtual time",
        horizon_ms=HORIZON, latency_margin_ms=LATENCY_MARGIN_MS,
        traffic_margin_bytes=TRAFFIC_MARGIN_BYTES, tail_margin_ms=TAIL_MARGIN_MS,
        worst_degradation_ms=WORST_DEGRADATION_MS,
        interpretation="representative and targeted populations are never pooled")


def action_count(row, kind):
    if kind == "installed":
        return sum(bool(x.get("installed")) for x in row.get("funnel", []))
    if kind == "relay":
        return row.get("workload", {}).get("relay", {}).get("attempts", 0)
    return row.get("pre_vote_attempts", 0)


def run_trials(path, seeds, cases):
    rows = []
    with path.open("x", encoding="utf8") as stream:
        for seed in seeds:
            for case in cases:
                block = []
                for method in ARMS:
                    try:
                        row = Trial(seed, case, method, scenario_plan=plan).run()
                    except Exception as error:
                        row = dict(seed=seed, case=case, method=method.name,
                                   status="execution_error", error=repr(error))
                    block.append(row)
                    rows.append(row)
                    stream.write(json.dumps(row, allow_nan=False) + "\n")
                    stream.flush()
                if (len({r.get("schedule_id") for r in block}) != 1 or
                        len({r.get("workload", {}).get("reference_digest") for r in block}) != 1):
                    raise RuntimeError(f"unmatched block: {seed}, {case}")
    return rows


def summary(rows):
    output = {}
    for method in ARMS:
        own = [r for r in rows if r["method"] == method.name]
        complete = [r for r in own if r["status"] == "complete"]
        times = [r["recovery_ms"] for r in complete]
        output[method.name] = dict(trials=len(own), complete=len(complete),
            incomplete=len(own)-len(complete), mean_restricted_ms=mean(restricted(r) for r in own),
            median_completed_ms=median(times) if times else None,
            p95_completed_ms=float(np.percentile(times, 95)) if times else None,
            max_completed_ms=max(times) if times else None,
            mean_bytes=mean(r["traffic"]["total_bytes"] for r in own if "traffic" in r),
            mean_elections=mean(r["elections"] for r in own if "elections" in r),
            mean_handovers=mean(r["handovers"] for r in own if "handovers" in r),
            exact_models=sum(r.get("workload", {}).get("exact_model") is True for r in own),
            consistent_prefixes=sum(r.get("prefix_consistent") is True for r in own),
            duplicate_applications=sum(r.get("workload", {}).get("duplicate_applications", 0)
                                       for r in own))
    return output


def comparisons(rows, seeds, cases):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    output = {}
    for candidate, control, kind in PAIRS:
        records = []
        for seed in seeds:
            for case in cases:
                a, b = lookup[seed, case, candidate], lookup[seed, case, control]
                delta = restricted(b)-restricted(a)
                count = action_count(a, kind)
                records.append(dict(seed=seed, case=case, improvement_ms=delta,
                    traffic_delta_bytes=a["traffic"]["total_bytes"]-b["traffic"]["total_bytes"],
                    candidate_status=a["status"], control_status=b["status"],
                    action_count=count, action_kind=kind,
                    classification="not_activated" if count == 0 else
                    "beneficial" if delta > LATENCY_MARGIN_MS else
                    "harmful" if delta < -LATENCY_MARGIN_MS else "neutral"))
        blocks = [mean(r["improvement_ms"] for r in records if r["seed"] == seed)
                  for seed in seeds]
        rng = np.random.default_rng(115)
        boots = [mean(rng.choice(blocks, len(blocks), replace=True)) for _ in range(2000)]
        values = [r["improvement_ms"] for r in records]
        output[f"{candidate} vs {control}"] = dict(mean_ms=mean(values),
            median_ms=median(values), seed_block_95ci_ms=list(np.percentile(boots, [2.5, 97.5])),
            p95_difference_ms=float(np.percentile(values, 95)),
            worst_degradation_ms=max(0, -min(values)),
            mean_traffic_delta_bytes=mean(r["traffic_delta_bytes"] for r in records),
            classifications={k: sum(r["classification"] == k for r in records)
                             for k in ("beneficial", "neutral", "harmful", "not_activated")},
            extra_traffic_neutral=sum(r["classification"] == "neutral" and r["traffic_delta_bytes"] > 0
                                      for r in records), observations=records)
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("population", choices=("pilot", "development", "validation", "targeted"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    seeds = DEVELOPMENT[:1] if args.population == "pilot" else (
        VALIDATION if args.population == "validation" else DEVELOPMENT)
    cases = (REPRESENTATIVE[:2] if args.population == "pilot" else
             TARGETED if args.population == "targeted" else REPRESENTATIVE)
    root = args.output or Path("results/revision11/11_5") / args.population
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to overwrite existing evidence: {root}")
    write(root / "manifest.json", manifest(args.population, seeds, cases))
    rows = run_trials(root / "raw_trials.jsonl", seeds, cases)
    write(root / "summary.json", summary(rows))
    write(root / "comparisons.json", comparisons(rows, seeds, cases))
    write(root / "checksums.json", {p.name: sha256(p.read_bytes()).hexdigest()
                                    for p in root.iterdir() if p.is_file()})
    print(root, len(rows), "trials")


if __name__ == "__main__":
    main()
