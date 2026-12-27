"""Summarize every scheduled native attempt, including failures and missing blocks."""
import csv
import json
import statistics
from collections import Counter

from run_native_matched_evaluation import STUDY, protocol


PAIRS = (("dual", "standard"), ("dual", "witness"),
         ("dual", "local"), ("local", "witness"))
METRICS = ("fault_to_successor_s", "fault_to_sampled_manifest_upper_s",
           "live_leader_handover", "election_timeouts", "installed",
           "udp_payload_total", "peer_cpu_ms")


def read_rows():
    plan = json.loads((STUDY / "plan.json").read_text(encoding="utf8"))
    rows = []
    for item in plan:
        path = (STUDY / "runs" / f"seed-{item['seed']}" / item["scenario"] /
                item["arm"] / "attempt-1/trial.json")
        if path.exists():
            source = json.loads(path.read_text(encoding="utf8"))
            measured = source.get("measured", {})
            fault = measured.get("fault", {})
            resource = measured.get("resources", {})
            row = dict(**item, status=source["status"], error=source.get("error"),
                       exit_code=source["attempt"]["exit_code"],
                       started_utc=source["attempt"]["started_utc"],
                       finished_utc=source["attempt"]["finished_utc"],
                       **{name: fault.get(name) for name in METRICS if name in fault},
                       udp_payload_total=resource.get("udp_payload_total"),
                       peer_cpu_ms=resource.get("peer_cpu_ms"),
                       delivered_drops=fault.get("delivered_drops"),
                       positive_witnesses=fault.get("positive_witnesses"),
                       pre_fault_ready_peers=fault.get("pre_fault_ready_peers"),
                       pre_fault_fresh_peers=fault.get("pre_fault_fresh_peers"),
                       labels=measured.get("labels"),
                       warmup=measured.get("warmup"),
                       model=measured.get("model"))
        else:
            row = dict(**item, status="not_run", error=None, exit_code=None)
        rows.append(row)
    return rows


def numeric(row, metric):
    value = row.get(metric)
    return float(value) if row["status"] == "verified" and type(value) in (bool, int, float) else None


def paired(rows):
    by_key = {(r["seed"], r["scenario"], r["arm"]): r for r in rows}
    out = []
    for scenario in ("directional", "crash"):
        for left, right in PAIRS:
            for metric in METRICS:
                differences, missing = [], []
                for seed in protocol()["evaluation_seeds"]:
                    a, b = (by_key[(seed, scenario, arm)] for arm in (left, right))
                    x, y = numeric(a, metric), numeric(b, metric)
                    if x is None or y is None:
                        missing.append(seed)
                    else:
                        differences.append(dict(seed=seed, left=x, right=y, delta=x-y))
                values = [d["delta"] for d in differences]
                out.append(dict(scenario=scenario, comparison=f"{left}-{right}", metric=metric,
                                paired_n=len(values), scheduled_n=5, missing_seeds=missing,
                                per_seed=differences,
                                median_delta=statistics.median(values) if values else None,
                                min_delta=min(values) if values else None,
                                max_delta=max(values) if values else None))
    return out


def write_csv(rows):
    fields = ("sequence", "seed", "scenario", "arm", "status", "error", "exit_code",
              "delivered_drops", "positive_witnesses", "pre_fault_ready_peers",
              "pre_fault_fresh_peers", *METRICS)
    with (STUDY / "trials.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    rows = read_rows()
    pairs = paired(rows)
    status = Counter(row["status"] for row in rows)
    (STUDY / "trials.jsonl").write_text("".join(json.dumps(row, allow_nan=False) + "\n"
                                               for row in rows), encoding="utf8")
    (STUDY / "paired.json").write_text(json.dumps(pairs, indent=2, allow_nan=False), encoding="utf8")
    (STUDY / "summary.json").write_text(json.dumps(dict(scheduled=len(rows),
        status=dict(status), independent_seeds=protocol()["evaluation_seeds"],
        completed_blocks=sum(all(next(r for r in rows if r["seed"] == seed and
                                      r["scenario"] == scenario and r["arm"] == arm)["status"] != "not_run"
                                 for scenario in ("directional", "crash")
                                 for arm in ("standard", "witness", "local", "dual"))
                             for seed in protocol()["evaluation_seeds"])),
        indent=2), encoding="utf8")
    write_csv(rows)
    print(dict(status=dict(status), paired_rows=len(pairs)), flush=True)


if __name__ == "__main__":
    main()
