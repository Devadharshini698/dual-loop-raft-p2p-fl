"""Frozen Prompt 10 seed-block analysis; reads raw rows without filtering failures."""
import csv
import json
import statistics
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
RUN = ROOT / "results/experiments/baseline_benchmark/9d5f2943628044e99720cc5f77f14fd6"
ARMS = ("standard", "witness", "local", "dual")
CASES = ("healthy", "delay", "asymmetric", "crash", "isolation")
PAIRS = (("witness", "standard"), ("local", "witness"),
         ("dual", "local"), ("dual", "witness"), ("dual", "standard"))
METRICS = ("handovers", "elections", "workload_completion_ms", "leader_successor_ms",
           "protocol_bytes", "ml_bytes", "total_bytes", "cpu_s")


def raw_rows():
    return [json.loads(line) for line in (RUN / "trials.jsonl").read_text().splitlines()]


def flattened(row):
    work, traffic = row.get("workload", {}), row.get("traffic", {})
    leaders = [x["at"] - 900 for x in row.get("leaders", [])
               if x["peer"] != row["target"] and x["at"] >= 900]
    faults = row.get("faults", [])
    return dict(seed=row["seed"], case=row["case"], arm=row["method"],
                status=row["status"], schedule_id=row["schedule_id"],
                fault_events=len(faults), fault_drops=row["accounting"]["dropped"],
                handovers=row["handovers"], elections=row["elections"],
                workload_completion_ms=row["recovery_ms"],
                leader_successor_ms=min(leaders) if row["case"] == "crash" and leaders else None,
                prefix_consistent=row["prefix_consistent"],
                exact_model=work.get("exact_model"), duplicate_applications=work.get("duplicate_applications"),
                accuracy=work.get("accuracy"), fits=work.get("fits"),
                repeated_fits=work.get("repeated_fits"),
                trained_labels=sum(row.get("online_updates", [])),
                decisions=len(row.get("decisions", [])),
                protocol_bytes=traffic.get("protocol_bytes"), ml_bytes=traffic.get("ml_bytes"),
                total_bytes=traffic.get("total_bytes"), cpu_s=row.get("cpu_s"))


def group_stats(rows):
    output = []
    for case in CASES:
        for arm in ARMS:
            group = [r for r in rows if r["case"] == case and r["arm"] == arm]
            for metric in METRICS:
                values = [float(r[metric]) for r in group if r["status"] == "complete"
                          and r[metric] is not None]
                output.append(dict(case=case, arm=arm, metric=metric, scheduled_n=30,
                                   complete_n=sum(r["status"] == "complete" for r in group),
                                   observed_n=len(values),
                                   mean=statistics.mean(values) if values else None,
                                   median=statistics.median(values) if values else None,
                                   sd=statistics.stdev(values) if len(values) > 1 else None,
                                   q1=float(np.quantile(values, .25)) if values else None,
                                   q3=float(np.quantile(values, .75)) if values else None,
                                   p95=float(np.quantile(values, .95)) if len(values) >= 20 else None))
    return output


def comparisons(rows):
    lookup = {(r["seed"], r["case"], r["arm"]): r for r in rows}
    rng = np.random.default_rng(42)
    output = []
    for case in CASES:
        for left, right in PAIRS:
            for metric in METRICS:
                values, missing = [], []
                for seed in range(18000, 18030):
                    a, b = lookup[(seed, case, left)], lookup[(seed, case, right)]
                    if (a["status"] != "complete" or b["status"] != "complete"
                            or a[metric] is None or b[metric] is None):
                        missing.append(seed)
                    else:
                        values.append(dict(seed=seed, left=a[metric], right=b[metric],
                                           delta=float(a[metric])-float(b[metric]),
                                           relative=None if b[metric] == 0 else
                                           float(a[metric])/float(b[metric])-1))
                d = np.array([v["delta"] for v in values], dtype=float)
                draws = rng.choice(d, size=(5000, len(d)), replace=True).mean(axis=1) if len(d) else []
                output.append(dict(case=case, comparison=f"{left}-{right}", metric=metric,
                                   scheduled_n=30, paired_n=len(d), missing_seeds=missing,
                                   per_seed=values, mean_delta=float(d.mean()) if len(d) else None,
                                   median_delta=float(np.median(d)) if len(d) else None,
                                   ci95_mean_delta=[float(np.quantile(draws, q)) for q in (.025, .975)]
                                   if len(d) >= 10 else None))
    return output


def primary(rows):
    lookup = {(r["seed"], r["case"], r["arm"]): r for r in rows}
    values = []
    for seed in range(18000, 18030):
        delta = sum(lookup[(seed, case, "witness")]["handovers"] -
                    lookup[(seed, case, "standard")]["handovers"]
                    for case in ("healthy", "delay", "asymmetric", "isolation"))
        values.append(dict(seed=seed, witness_minus_standard=delta))
    rng = np.random.default_rng(42)
    v = np.array([r["witness_minus_standard"] for r in values], dtype=float)
    bootstrap = rng.choice(v, size=(5000, len(v)), replace=True).mean(axis=1)
    return dict(metric="unnecessary handovers across four no-crash conditions per seed",
                independent_blocks=30, per_seed=values, mean_delta=float(v.mean()),
                median_delta=float(np.median(v)), sample_sd=float(v.std(ddof=1)),
                ci95_mean_delta=[float(np.quantile(bootstrap, q)) for q in (.025, .975)])


def main():
    raw = raw_rows()
    rows = [flattened(row) for row in raw]
    if len(rows) != 600 or len({(r["seed"], r["case"], r["arm"]) for r in rows}) != 600:
        raise ValueError("primary matrix incomplete or duplicated")
    result = dict(primary=primary(rows), groups=group_stats(rows), paired=comparisons(rows))
    (OUT / "analysis.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    (OUT / "trials.csv").write_text("")
    with (OUT / "trials.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, rows[0]); writer.writeheader(); writer.writerows(rows)
    print('rows',len(rows),'primary',result['primary'])


if __name__ == "__main__":
    main()
