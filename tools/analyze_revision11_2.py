"""Derive transfer and paired uncertainty from immutable development ledgers."""
import argparse
import json
from pathlib import Path

import numpy as np

from src.calibration_training import collect
from src.ml.selective_metrics import classification


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))


def scored(values, truth):
    p = np.concatenate([np.asarray(row) for row in values])
    y = np.concatenate([np.asarray(row) for row in truth])
    return classification(y, p)["macro_f1"]


def transfer(folder):
    details = read(folder / "training.json")
    truth = [[r["truth"] for r in collect(seed, (
        "latency", "jitter", "burst", "asymmetric", "partition", "crash",
        "restart", "correlated", "churn", "topology", "isolation", "leader_partition"))]
        for seed in range(53000, 53005)]
    output = {}
    for name in ("M2_legacy_dual", "M4_v2_dual", "M7_truth_dual_diagnostic"):
        installs = details[name]["installs"]
        rows = []
        for event in installs:
            before, after = scored(event["before"], truth), scored(event["after"], truth)
            rows.append(dict(index=event["index"], contributors=event["contributors"],
                             before_macro_f1=before, after_macro_f1=after,
                             delta=after-before, encoder_delta_l2=event["encoder_delta_l2"],
                             aggregation_weights=event["aggregation_weights"],
                             sample_counts=event["samples"], checksum=event["checksum"]))
        output[name] = dict(installs=len(rows), steps=rows,
                            mean_immediate_delta=float(np.mean([r["delta"] for r in rows])))
    write(folder / "training_diagnosis.json", output)


def pair_intervals(folder):
    summary = read(folder / "operational_summary.json")
    result = {}
    for name, rows in summary["comparisons"].items():
        values = np.asarray([r["latency_ms"] for r in rows if r["latency_ms"] is not None])
        if not len(values):
            result[name] = dict(status="no_complete_pairs", seed_blocks=0)
            continue
        half = 1.96 * float(values.std(ddof=1)) / np.sqrt(len(values)) if len(values)>1 else None
        result[name] = dict(seed_blocks=len(values), mean_ms=float(values.mean()),
                            approximate_95_ci_ms=[float(values.mean()-half),
                                                  float(values.mean()+half)] if half is not None else None,
                            individual_seed_means_ms=values.tolist())
    write(folder / "operational_pair_intervals.json", result)


def original_leader_quorum(row, at):
    active = [f for f in row["faults"] if f["start_time"] <= at < f["end_time"]]
    leader = row["initial_leader"]
    if any(f["fault_type"] == "NODE_CRASH" and leader in f["target_nodes"] for f in active):
        return False
    peers = set(str(i) for i in range(5))
    reachable = 1
    for peer in peers - {leader}:
        lost = any(f["fault_type"] == "NODE_CRASH" and peer in f["target_nodes"]
                   or f["fault_type"] == "LINK_DROP" and {leader, peer} <= set(f["target_nodes"])
                   for f in active)
        reachable += not lost
    return reachable >= 3


def election_context(folder):
    rows = [json.loads(line) for line in (folder / "trials.jsonl").open(encoding="utf8")]
    events = []
    for row in rows:
        if "votes" not in row:
            continue
        end = max((f["end_time"] for f in row["faults"]), default=3100)
        for vote in row["votes"]:
            events.append(dict(seed=row["seed"], case=row["case"], method=row["method"],
                               term=vote["term"], candidate=vote["candidate"], at=vote["at"],
                               before_checkpoint=row["workload"]["completion_at_ms"] is None
                               or vote["at"] <= row["workload"]["completion_at_ms"],
                               original_leader_quorum=original_leader_quorum(row, vote["at"]),
                               before_fault_end=vote["at"] < end))
    with (folder / "election_context.jsonl").open("x", encoding="utf8", newline="\n") as stream:
        for event in events:
            stream.write(json.dumps(event, sort_keys=True)+"\n")
    result = {name: dict(total=sum(e["method"] == name for e in events),
                         original_leader_quorum_attempts=sum(
                             e["method"] == name and e["original_leader_quorum"]
                             and e["before_fault_end"] for e in events))
              for name in {r["method"] for r in rows}}
    write(folder / "election_context_summary.json", result)


def fault_only_recovery(folder):
    rows = [json.loads(line) for line in (folder / "trials.jsonl").open(encoding="utf8")]
    result = {}
    for name in {r["method"] for r in rows}:
        relevant = [r for r in rows if r["method"] == name and r["case"] != "healthy"]
        complete = [r["recovery_ms"] for r in relevant if r["status"] == "complete"]
        result[name] = dict(attempted=len(relevant), completed=len(complete),
                            median_ms=float(np.median(complete)) if complete else None,
                            p95_ms=float(np.percentile(complete, 95)) if complete else None,
                            worst_ms=float(max(complete)) if complete else None)
    write(folder / "fault_only_recovery.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    transfer(folder)
    pair_intervals(folder)
    election_context(folder)
    fault_only_recovery(folder)


if __name__ == "__main__":
    main()
