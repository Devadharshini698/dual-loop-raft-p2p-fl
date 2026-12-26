"""Matched incremental Raft benchmark with append-only raw evidence."""
import argparse
from dataclasses import asdict
import json
import platform
import time
import tracemalloc

from experiment_artifacts import provenance, run_directory, sidecar
from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import (CASES, METHODS, TRAIN_SEEDS, VALIDATION_SEEDS,
                                             PILOT_SEEDS, HEARTBEAT, START, HORIZON, PEERS)
from src.baselines.benchmark_metrics import summary
from src.baselines.benchmark_training import fit, training_inputs
from src.calibration_training import evaluation_data, predict, TRAIN_CASES
from src.fl.p2p_fl_task import flower_runtime_status
from src.ml.selective_metrics import classification


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--methods", nargs="+", choices=[m.name for m in METHODS])
    parser.add_argument("--cases", nargs="+", choices=CASES)
    parser.add_argument("--start-seed", type=int, default=PILOT_SEEDS[0])
    parser.add_argument("--seeds", type=int, default=len(PILOT_SEEDS))
    parser.add_argument("--memory", action="store_true", help="trace allocation peaks for the first seed")
    parser.add_argument("--threshold", type=float, default=.60)
    args = parser.parse_args()
    if not 1 <= args.seeds <= 100 or args.start_seed < 9000 or not .5 < args.threshold <= 1:
        parser.error("use 1–100 seeds starting at 9000 or later and a threshold in (0.5,1]")
    if args.cases and len(args.cases) != len(set(args.cases)):
        parser.error("repeated scenarios")
    return args


def measure(seed, case, method, learners, memory):
    if memory:
        tracemalloc.start()
    start = time.process_time()
    try:
        trial = Trial(seed, case, method, learners)
        row = trial.run()
    except Exception as error:
        row = dict(seed=seed, case=case, method=method.name, status="error",
                   error_type=type(error).__name__, error=str(error))
    finally:
        cpu = time.process_time()-start
        peak = tracemalloc.get_traced_memory()[1] if memory else None
        if memory:
            tracemalloc.stop()
    return dict(row, cpu_s=cpu, peak_bytes=peak)


def save(folder, name, content, meta):
    path = folder / (name + ".json")
    with path.open("x", encoding="utf8") as out:
        json.dump(content, out, allow_nan=False, separators=(",", ":"))
    sidecar(path, meta)


def train(folder, methods, meta):
    data = training_inputs()
    validation = evaluation_data(VALIDATION_SEEDS)
    save(folder, "training_observations", data, meta)
    save(folder, "validation_observations", validation, meta)
    arms, training = {}, {}
    for method in methods:
        if not method.learner:
            continue
        start = time.process_time()
        try:
            models, info = fit(method, data, validation)
            arms[method.name] = models
            training[method.name] = dict(info, status="complete", cpu_s=time.process_time()-start)
        except Exception as error:
            training[method.name] = dict(status="error", error=str(error), cpu_s=time.process_time()-start)
    save(folder, "learning", training, meta)
    return arms


def classification_check(folder, arms, seeds, meta):
    groups = evaluation_data([100000 + 5*seeds[0] + i for i in range(len(PEERS))])
    save(folder, "classification_observations", groups, meta)
    results = {}
    for name, learners in arms.items():
        truth, probabilities, peers = [], [], []
        for learner, rows in zip(learners, groups, strict=True):
            values = predict(learner.engine, rows).tolist()
            actual = [r["truth"] for r in rows]
            peers.append(classification(actual, values))
            probabilities.extend(values)
            truth.extend(actual)
        results[name] = dict(pooled=classification(truth, probabilities), peers=peers,
                             probabilities=probabilities)
    save(folder, "classification", results, meta)


def config(args, methods, seeds):
    return dict(methods=[asdict(m) for m in methods], seeds=seeds, cases=args.cases or CASES,
                voters=PEERS, heartbeat_ms=HEARTBEAT, election_timeout_ms=[150,300],
                incremental=True, batch_entries=16, leader_barrier=True, start_ms=START,
                horizon_ms=HORIZON, client_samples=90, clients=5, local_epochs=2,
                training_seeds=TRAIN_SEEDS, training_cases=TRAIN_CASES, validation_seeds=VALIDATION_SEEDS,
                classifier_seed=42, classification_seeds=[100000+5*seeds[0]+i for i in range(len(PEERS))],
                profile_first_seed=args.memory, platform=platform.platform(),
                processor=platform.processor(), flower=flower_runtime_status())


def run(folder, args, methods, seeds, arms, meta):
    path = folder / "trials.jsonl"
    rows = []
    with path.open("x", encoding="utf8") as out:
        for seed in seeds:
            for case in args.cases or CASES:
                for method in methods:
                    row = measure(seed, case, method, arms.get(method.name, ()),
                                  args.memory and seed == seeds[0])
                    rows.append(row)
                    out.write(json.dumps(row, allow_nan=False, separators=(",", ":"))+"\n")
                    out.flush()
            print("completed seed", seed, flush=True)
    sidecar(path, meta)
    result = summary(rows)
    save(folder, "summary", result, meta)
    print("trials", len(rows), "failed or incomplete", sum(r["status"]!="complete" for r in rows))


def main():
    args = options()
    methods = [type(m)(**dict(asdict(m), threshold=args.threshold)) for m in METHODS
               if not args.methods or m.name in args.methods]
    seeds = list(range(args.start_seed, args.start_seed+args.seeds))
    folder = run_directory("baseline_benchmark")
    print(folder, flush=True)
    meta = provenance("baseline_benchmark", seeds, config(args, methods, seeds),
                      "Simulated packet and committed receipt events, non-IID synthetic holdouts",
                      "Matched incremental Raft, fresh schedules, serialized JSON plus 28 B per transmission")
    save(folder, "configuration", meta, meta)
    arms = train(folder, methods, meta) if any(m.learner for m in methods) else {}
    run(folder, args, methods, seeds, arms, meta)
    if arms:
        classification_check(folder, arms, seeds, meta)


if __name__ == "__main__":
    main()
