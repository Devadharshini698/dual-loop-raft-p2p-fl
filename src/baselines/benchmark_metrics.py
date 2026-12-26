"""Aggregate trial outcomes without treating missing completions as zero latency."""
from collections import Counter

import numpy as np

from ..matched_metrics import scores
from ..ml.selective_metrics import selective
from .benchmark_config import HORIZON


def latency(values):
    times = [x for x in values if x is not None]
    n = len(times)
    return dict(n=n, median_ms=float(np.median(times)) if n else None,
                p95_ms=float(np.percentile(times, 95)) if n >= 20 else None,
                p99_ms=float(np.percentile(times, 99)) if n >= 100 else None)


def decision_metrics(rows):
    events = [e for row in rows for e in row.get("decisions", [])]
    predictions = [e for e in events if e["prediction"] is not None]
    actual = [e["truth"] for e in predictions]
    metrics = scores(actual, [e["prediction"] for e in predictions]) if predictions else None
    actions = [e for e in events if e["action"]]
    return dict(observations=len(events), interventions=len(actions),
                intervention_rate=len(actions)/len(events) if events else None,
                abstention_rate=1-len(actions)/len(events) if events else None,
                fallback=dict(Counter(e["reason"] for e in events if not e["action"])),
                ready=sum(bool(e["ready"]) for e in predictions),
                classification=metrics,
                selective=selective(actual, [e["prediction"] if e["action"] else -1
                                             for e in predictions]) if predictions else None)


def aggregate(rows):
    observed = [r for r in rows if "workload" in r]
    good = [r for r in observed if r["status"] == "complete"]
    work = [r["workload"] for r in observed]
    fields = ("fits", "repeated_fits", "uncommitted_updates", "duplicate_applications", "retries",
              "rejected_retries", "cancelled_checkpoints", "held_updates")
    totals = {k: sum(w[k] for w in work) for k in fields}
    traffic = {k: sum(r["traffic"][k] for r in observed)
               for k in ("protocol_bytes", "application_bytes", "ml_bytes", "total_bytes")}
    return dict(trials=len(rows), completed=len(good), status=dict(Counter(r["status"] for r in rows)),
                recovery=latency([r["recovery_ms"] for r in good]),
                round_time=latency([r["workload"]["round_ms"] for r in good]),
                elections=sum(r["elections"] for r in observed), handovers=sum(r["handovers"] for r in observed),
                accuracy=float(np.mean([r["workload"]["accuracy"] for r in good])) if good else None,
                prefix_checks=sum(r["prefix_consistent"] for r in observed), work=totals,
                traffic=traffic, decisions=decision_metrics(observed),
                cpu_s=sum(r["cpu_s"] for r in rows),
                peak_bytes=max((r["peak_bytes"] for r in rows if r.get("peak_bytes") is not None), default=None))


def cost(row, handover_ms, traffic_ms, lost_ms, wrong_ms):
    if "workload" not in row:
        return None
    latency_ms = row["recovery_ms"] if row["status"] == "complete" else 2 * HORIZON
    lost = row["workload"]["uncommitted_updates"] + row["workload"]["repeated_fits"]
    wrong = sum(e["action"] and e["prediction"] is not None and e["prediction"] != e["truth"]
                for e in row["decisions"])
    return (latency_ms + handover_ms * row["handovers"] + traffic_ms * row["traffic"]["total_bytes"]/1024
            + lost_ms * lost + wrong_ms * wrong)


COSTS = {"latency": (0, 0, 0, 0), "continuity": (250, 0, 100, 250),
         "bandwidth": (100, 1, 100, 250)}


def paired(rows, first, second):
    """Seed-block means of second minus first, with failures visible."""
    indexed = {(r["seed"],r["case"],r["method"]): r for r in rows}
    result = []
    for seed in sorted({r["seed"] for r in rows}):
        pairs = [(r, indexed.get((seed,r["case"],second))) for r in rows
                 if r["method"] == first and r["seed"] == seed]
        if not pairs:
            continue
        both = [(a,b) for a,b in pairs if b and "workload" in a and "workload" in b]
        success = [(a,b) for a,b in both if a["status"] == b["status"] == "complete"]
        if any(a["schedule_id"] != b["schedule_id"] for a,b in both):
            raise ValueError("unmatched fault or workload schedule")
        result.append(dict(seed=seed, scheduled=len(pairs), observed=len(both), complete_pairs=len(success),
                           latency_ms=float(np.mean([b["recovery_ms"]-a["recovery_ms"] for a,b in success]))
                           if success else None, handovers=sum(b["handovers"]-a["handovers"] for a,b in both),
                           bytes=sum(b["traffic"]["total_bytes"]-a["traffic"]["total_bytes"] for a,b in both),
                           costs={name: float(np.mean([cost(b,*settings)-cost(a,*settings) for a,b in both]))
                                  if both else None for name, settings in COSTS.items()}))
    return result


def summary(rows):
    names = list(dict.fromkeys(r["method"] for r in rows))
    results = {name: aggregate([r for r in rows if r["method"] == name]) for name in names}
    contrasts = (("standard","witness"), ("witness","evidence_guard"), ("witness","full"),
                 ("local","local_replay"), ("local","dual"), ("local_replay","dual_replay"),
                 ("dual","dual_replay"), ("standard","buffer_only"), ("evidence_guard","workload_only"),
                 ("workload_only","workload_buffer"), ("workload_buffer","full"), ("dual","dual_workload"),
                 ("dual","dual_int16"), ("dual","dual_original"))
    return dict(methods=results, comparisons={f"{a}_to_{b}": paired(rows,a,b)
                for a,b in contrasts if a in names and b in names}, cost_settings=COSTS)
