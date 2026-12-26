"""Run predeclared ablations with disjoint validation and evaluation seeds."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import time

import numpy as np

from experiment_artifacts import provenance, run_directory, sidecar
from src.baselines.ablation import ARMS, classify, groups, inputs, prepare, trial
from src.baselines.benchmark_metrics import aggregate, paired
from src.core.streams import generator


def save(root, name, data, meta):
    path = root / (name + ".json")
    with path.open("x", encoding="utf8") as out:
        json.dump(data, out, allow_nan=False)
    sidecar(path, meta)


def interval(values, seed=42):
    if len(values) < 2:
        return None
    sample = generator(seed, "ablation-bootstrap").choice(values, (4000, len(values)))
    return np.quantile(sample.mean(axis=1), [.025, .975]).tolist()


def summarize(rows, full_class, test):
    result = {}
    for name in dict.fromkeys(row["method"] for row in rows):
        arm = [row for row in rows if row["method"] == name]
        comparisons = paired(rows, "full", name)
        delays = [c["latency_ms"] for c in comparisons if c["latency_ms"] is not None]
        accuracy = []
        for seed, score in test.get(name, {}).items():
            baseline = full_class.get(seed)
            if baseline is not None:
                accuracy.append(dict(seed=seed, macro_f1=score["pooled"]["macro_f1"]
                                     -baseline["pooled"]["macro_f1"]))
        result[name] = dict(overall=aggregate(arm), recovery_pairs=comparisons,
                            recovery_interval_ms=interval(delays), predictive_pairs=accuracy,
                            macro_f1_interval=interval([a["macro_f1"] for a in accuracy]),
                            by_case={c: aggregate([r for r in arm if r["case"] == c])
                                     for c in dict.fromkeys(r["case"] for r in arm)})
    return result


def run_cell(plan, cell, raw, meta):
    size, skew, budget = cell["peers"], cell["skew"], cell["observations"]
    peers = tuple(map(str, range(size)))
    data, validation = inputs(size, skew, budget), groups(size, 13000)
    save(raw, "development", dict(train=data, validation=validation), meta)
    training, fitted = {}, {}
    for method in ARMS:
        start = time.process_time()
        try:
            configured, models, record = prepare(method, data, validation)
            fitted[method.name] = configured, models
            training[method.name] = dict(config=asdict(configured), **record, status="complete")
        except Exception as e:
            training[method.name] = dict(status="error", error=str(e))
        training[method.name]["cpu_s"] = time.process_time()-start
    save(raw, "training", training, meta)
    evaluate(plan, raw, meta, peers, fitted)


def evaluate(plan, raw, meta, peers, fitted):
    rows, test, observations = [], {}, {}
    path = raw / "trials.jsonl"
    with path.open("x", encoding="utf8") as out:
        for seed in plan["seeds"]:
            unseen = observations[str(seed)] = groups(len(peers), 200000 + seed*10)
            for method in ARMS:
                cfg, models = fitted.get(method.name, (method, ()))
                if models:
                    test.setdefault(method.name, {})[str(seed)] = classify(models, unseen, cfg.temperature)
                for case in plan["cases"]:
                    start = time.process_time()
                    try:
                        row = trial(seed, case, cfg, models, peers)
                    except Exception as e:
                        row = dict(seed=seed, case=case, method=method.name, status="error",
                                   error_type=type(e).__name__, error=str(e))
                    row.update(cpu_s=time.process_time()-start, peak_bytes=None)
                    rows.append(row)
                    out.write(json.dumps(row, allow_nan=False)+"\n")
                    out.flush()
    sidecar(path, meta)
    save(raw, "predictions", dict(observations=observations, evaluation=test), meta)
    save(raw, "summary", summarize(rows, test.get("full", {}), test), meta)
    print(raw.name, len(rows), sum(r["status"]!="complete" for r in rows), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("docs/validation/ablation_pilot.json"))
    args = parser.parse_args()
    plan = json.loads(args.config.read_text())
    if not plan["seeds"] or min(plan["seeds"]) < 15000 or len(set(plan["seeds"])) != len(plan["seeds"]):
        parser.error("use distinct evaluation seeds at or above 15000")
    root = run_directory("ablation")
    print(root, flush=True)
    for i, cell in enumerate(plan["cells"]):
        if cell["peers"] not in (3, 5, 7) or cell["skew"] not in ("common","heterogeneous") or cell["observations"] < 1:
            parser.error("invalid experimental cell")
        raw = root / f"cell-{i}"
        raw.mkdir()
        meta = provenance("ablation", plan["seeds"], dict(plan=plan, cell=cell, arms=[asdict(a) for a in ARMS]),
                          "Delivered simulator evidence and independent scoring labels",
                          "Paired simulated Raft and FedAvg, training transport, per-seed bootstrap")
        run_cell(plan, cell, raw, meta)


if __name__ == "__main__":
    main()
