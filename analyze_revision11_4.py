"""Read-only diagnostics over the predeclared revision 11.4 trial ledger."""
from collections import Counter
from pathlib import Path
from statistics import mean
import argparse
import json
import numpy as np

from run_revision11_4 import restricted


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def first_selection(row):
    events = row.get("workload", {}).get("relay", {}).get("events", [])
    return next((event for event in events if event["kind"] == "relay_attempt"), None)


def selection_diagnosis(rows):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    methods = ("E_generic_relay", "K_ungated_generic", "L_local_forward",
               "M_evidence_matched")
    output = {}
    keys = sorted({(r["seed"], r["case"]) for r in rows})
    for method in methods:
        paired, differing, multi = 0, [], 0
        absent = Counter()
        for seed, case in keys:
            witness = lookup[seed, case, "C_witness_relay"]
            control = lookup[seed, case, method]
            a, b = first_selection(witness), first_selection(control)
            if not a or not b:
                absent[(bool(a), bool(b))] += 1
                continue
            paired += 1
            multi += a.get("eligible", 0) >= 2
            if a["witness"] != b["witness"]:
                differing.append(dict(seed=seed, case=case, witness=a["witness"],
                    control=b["witness"], eligible=a.get("eligible"),
                    improvement_ms=restricted(control)-restricted(witness)))
        output[method] = dict(matched_attempts=paired, only_one_or_no_attempt=dict(
            (str(k), v) for k, v in absent.items()), multiple_eligible=multi,
            different_peer=len(differing), conditional_different=differing,
            conditional_mean_ms=mean(r["improvement_ms"] for r in differing) if differing else None)
    return output


def traffic_categories(rows):
    output = {}
    for method in sorted({r["method"] for r in rows}):
        own = [r for r in rows if r["method"] == method and "bytes_by_kind" in r]
        kinds = sorted({kind for r in own for kind in r["bytes_by_kind"]})
        output[method] = {kind: mean(r["bytes_by_kind"].get(kind, 0) for r in own)
                          for kind in kinds}
    return output


def factorial_interaction(rows):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    output = []
    for seed, case in sorted({(r["seed"], r["case"]) for r in rows}):
        a, b, c, d = (restricted(lookup[seed, case, name]) for name in
                      ("A_direct", "B_timeout", "C_witness_relay", "D_relay_timeout"))
        output.append(dict(seed=seed, case=case, interaction_ms=(b-d)-(a-c)))
    seeds = sorted({r["seed"] for r in output})
    blocks = [mean(r["interaction_ms"] for r in output if r["seed"] == seed)
              for seed in seeds]
    rng = np.random.default_rng(114)
    boots = [mean(rng.choice(blocks, len(blocks), replace=True)) for _ in range(2000)]
    return dict(mean_ms=mean(r["interaction_ms"] for r in output),
                seed_block_95ci_ms=list(np.percentile(boots, [2.5, 97.5])),
                observations=output)


def tail_summary(rows):
    output = {}
    for method in sorted({r["method"] for r in rows}):
        own = [r for r in rows if r["method"] == method]
        times = [r["recovery_ms"] for r in own if r["status"] == "complete"]
        readiness = [v for r in own for v in r["workload"]["relay"]["readiness_to_commit_ms"]]
        output[method] = dict(trials=len(own), completed=len(times),
            median_ms=float(np.median(times)) if times else None,
            p95_ms=float(np.percentile(times, 95)) if times else None,
            iqr_ms=float(np.percentile(times, 75)-np.percentile(times, 25)) if times else None,
            max_ms=max(times) if times else None,
            mean_contribution_readiness_to_commit_ms=mean(readiness) if readiness else None,
            mean_training_round_ms=mean(r["workload"]["round_ms"] for r in own),
            mean_application_accuracy=mean(r["workload"]["accuracy"] for r in own),
            relay_attempts=sum(r["workload"]["relay"]["attempts"] for r in own))
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path,
                        default=Path("results/revision11/11_4/matched_verified"))
    parser.add_argument("--tails-only", action="store_true")
    args = parser.parse_args()
    rows = read_rows(args.root / "raw_trials.jsonl")
    if args.tails_only:
        target = args.root / "tail_summary.json"
        if target.exists():
            raise SystemExit(f"refusing to overwrite {target}")
        target.write_text(json.dumps(tail_summary(rows), indent=2), encoding="utf8")
        print(target)
        return
    result = dict(selection=selection_diagnosis(rows), traffic=traffic_categories(rows),
                  interaction=factorial_interaction(rows))
    target = args.root / "diagnostics.json"
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    target.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    print(target)


if __name__ == "__main__":
    main()
