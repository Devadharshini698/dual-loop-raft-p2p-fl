"""Disjoint-seed label, classifier and matched recovery development evaluation."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess
import sys

import numpy as np

from run_baseline_benchmark import measure
from src.baselines.benchmark_config import METHODS
from src.baselines.benchmark_metrics import aggregate, summary
from src.baselines.benchmark_training import fit
from src.calibration_training import collect, online
from src.fault_stream import SCENARIOS
from src.gap_diagnostics import gap_records
from src.ml.calibration import fit_temperature, reliability
from src.ml.fast_loop import FastLoopNodeEngine
from src.ml.logistic import MultinomialLogistic
from src.ml.online import OnlineLearner
from src.ml.selective_metrics import classification, label_metrics


TRAIN = tuple(range(52000, 52050))
VALID = tuple(range(53000, 53015))
TEST = tuple(range(54000, 54030))
OPER = tuple(range(55000, 55020))
CASES = ("healthy", "delay", "asymmetric", "partial", "crash", "isolation", "overlap")
POLICIES = ("legacy", "delayed-evidence-v2")
METHODS_RUN = ("standard", "witness_2_agreement", "matched_local", "matched_dual",
               "matched_local_v2", "matched_dual_v2")


def write(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))


def collect_split(seeds, policy):
    return {seed: collect(seed, SCENARIOS, label_policy=policy) for seed in seeds}


def key(row):
    return row["seed"], row["scenario"], row["pulse"], row["started_ms"]


def matched_population(legacy, revised):
    for seed in legacy:
        a, b = {key(r): r for r in legacy[seed]}, {key(r): r for r in revised[seed]}
        if a.keys() != b.keys() or any(a[k]["features"] != b[k]["features"] for k in a):
            raise ValueError(f"label policies changed candidate population at seed {seed}")


def label_summary(groups):
    rows = [r for group in groups.values() for r in group]
    overall = label_metrics(rows)
    overall["class_coverage"] = {str(c): sum(r["label"] >= 0 for r in rows if r["truth"] == c)
                                 / max(1, sum(r["truth"] == c for r in rows)) for c in range(3)}
    overall["by_scenario"] = {case: label_metrics([r for r in rows if r["scenario"] == case])
                              for case in SCENARIOS if any(r["scenario"] == case for r in rows)}
    resolved = [r for r in rows if r["label"] >= 0]
    overall["confidence_reliability"] = reliability(
        [r["weight"] for r in resolved], [r["label"] == r["truth"] for r in resolved]) if resolved else None
    overall["correct_per_candidate"] = sum(r["label"] == r["truth"] for r in resolved)/len(rows)
    return overall


def feature_summary(groups):
    rows = [r for batch in groups.values() for r in batch]
    values = np.asarray([r["features"] for r in rows], dtype=float)
    keys = ("mean_interval", "std_interval", "mean_rtt", "rtt_jitter", "loss_ratio",
            "missed_run", "term_delta", "log_lag", "witness_fraction", "health_lag")
    return {name: dict(min=float(col.min()), max=float(col.max()), mean=float(col.mean()),
                       median=float(np.median(col)), std=float(col.std()),
                       quantiles=np.quantile(col, [.1, .25, .5, .75, .9]).tolist())
            for name, col in zip(keys, values.T, strict=True)}


def historical_mismatches(folder):
    source = Path("results/revision11/11_1/development-51000-51009-funnel-final/training_observations.json")
    if not source.exists():
        write(folder / "historical_mismatches_status.json", dict(status="source_unavailable", source=str(source)))
        return
    blocks = json.loads(source.read_text(encoding="utf8"))
    rows = [r for peer in blocks for block in peer for r in block if r["label"] != r["truth"]]
    with (folder / "historical_mismatches.jsonl").open("x", encoding="utf8", newline="\n") as stream:
        for row in rows:
            record = dict(row, inferred_legacy_rule="positive_witness_immediate"
                          if row["resolved_ms"] == row["started_ms"] and row["alive"] else "other")
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False)+"\n")
    write(folder / "historical_mismatches_status.json", dict(status="complete", source=str(source),
                                                                 mismatches=len(rows)))


def historical_timeline(folder):
    source = folder / "historical_mismatches.jsonl"
    if not source.exists():
        return
    originals = [json.loads(line) for line in source.open(encoding="utf8")]
    keys = {(r["seed"], r["scenario"]) for r in originals}
    replay = {(row["seed"], row["scenario"], row["pulse"]): row
              for seed, case in keys for row in gap_records(seed, case)}
    with (folder / "historical_mismatch_timeline.jsonl").open("x", encoding="utf8", newline="\n") as output:
        for row in originals:
            current = replay[(row["seed"], row["scenario"], row["pulse"])]
            if current["label"] != row["label"] or current["features"] != row["features"]:
                raise ValueError("historical evidence was not reproduced")
            output.write(json.dumps(dict(row, next_direct_ms=current["next_direct_ms"],
                                         next_direct_boot=current["next_direct_boot"]),
                                    sort_keys=True, allow_nan=False)+"\n")


def training_blocks(groups):
    return [[groups[TRAIN[10*peer+step]] for step in range(10)] for peer in range(5)]


def supplementary_labels(folder, populations=None):
    for split, seeds in (("training", TRAIN), ("test", TEST)):
        policy_groups = (populations[split] if populations is not None else
                         {policy: collect_split(seeds, policy) for policy in POLICIES})
        per_seed = {policy: {seed: label_metrics(rows) for seed, rows in groups.items()}
                    for policy, groups in policy_groups.items()}
        write(folder / f"{split}_label_by_seed.json", per_seed)
        if split == "training":
            per_peer = {policy: {str(i): label_metrics([r for seed in seeds[10*i:10*i+10]
                                                        for r in groups[seed]]) for i in range(5)}
                        for policy, groups in policy_groups.items()}
            write(folder / "training_label_by_peer.json", per_peer)


def train_mlp(name, learner_name, data, validation):
    from src.baselines.benchmark_config import Method
    method = Method(name, "ml", learner_name, label_policy=("delayed-evidence-v2" if "v2" in name else "legacy"))
    return fit(method, data, validation)


def train_logistic(data):
    learners = [OnlineLearner(FastLoopNodeEngine(MultinomialLogistic())) for _ in data]
    for blocks in zip(*data, strict=True):
        for learner, rows in zip(learners, blocks, strict=True):
            visible = [{k: row[k] for k in ("started_ms", "resolved_ms", "label", "weight", "features")}
                       for row in rows]
            online(learner, visible)
    return learners, dict(status="complete", counts=[l.engine.class_counts.tolist() for l in learners])


def train_models(data, validation):
    legacy, revised = training_blocks(data["legacy"]), training_blocks(data["delayed-evidence-v2"])
    reference = list(validation.values())
    per_peer_validation = reference[:5]
    models, details = {}, {}
    settings = (("M1_legacy_local", "local", legacy),
                ("M2_legacy_dual", "dual_robust", legacy),
                ("M3_v2_local", "local", revised),
                ("M4_v2_dual", "dual_robust", revised),
                ("M6_truth_local_diagnostic", "oracle_training_reference", legacy),
                ("M7_truth_dual_diagnostic", "oracle_dual_reference", legacy))
    for name, learner_name, blocks in settings:
        models[name], details[name] = train_mlp(name, learner_name, blocks, per_peer_validation)
    models["M5_v2_logistic"], details["M5_v2_logistic"] = train_logistic(revised)
    labels = [r["label"] for peer in revised for block in peer for r in block if r["label"] >= 0]
    counts = np.bincount(labels, minlength=3).astype(float) + 1.
    models["M0_majority"] = counts/counts.sum()
    details["M0_majority"] = dict(counts=counts.tolist(), status="complete")
    return models, details


def predict(model, rows, peer):
    if isinstance(model, np.ndarray):
        return np.repeat(model[None, :], len(rows), axis=0)
    classifier = model[peer].engine.classifier
    return np.asarray([classifier.predict_proba(np.asarray(r["features"])) for r in rows])


def extended_metrics(actual, values):
    result = classification(actual, values)
    y, p = np.asarray(actual), np.asarray(values)
    guess = p.argmax(axis=1)
    entropy = -(p*np.log(np.clip(p, 1e-15, 1))).sum(axis=1)/np.log(3)
    result.update(accuracy=float(np.mean(guess == y)),
                  weighted_f1=float(sum(c["f1"]*c["support"] for c in result["classes"])/len(y)),
                  negative_log_likelihood=float(-np.log(np.clip(p[np.arange(len(y)), y], 1e-15, 1)).mean()),
                  mean_entropy=float(entropy.mean()),
                  coverage=float(np.mean((p.max(axis=1) >= .60) & (entropy <= .75))))
    result["abstention_rate"] = 1-result["coverage"]
    return result


def evaluate_models(folder, models, validation, testing):
    results, records = {}, []
    for name, model in models.items():
        val_y, val_p, test_y, test_p = [], [], [], []
        per_seed = {}
        for split, groups in (("validation", validation), ("test", testing)):
            for seed, rows in groups.items():
                p = predict(model, rows, seed % 5)
                y = [r["truth"] for r in rows]
                if split == "validation":
                    val_y.extend(y); val_p.extend(p.tolist())
                else:
                    test_y.extend(y); test_p.extend(p.tolist())
                    per_seed[seed] = extended_metrics(y, p)
                    records.extend(dict(model=name, seed=seed, scenario=r["scenario"],
                                        started_ms=r["started_ms"], truth=r["truth"],
                                        probabilities=prob.tolist()) for r, prob in zip(rows, p, strict=True))
        calibrated = fit_temperature(val_p, np.asarray(val_y), split="validation", seeds=VALID, training_seeds=TRAIN)
        scaled = calibrated.transform(test_p, TEST)
        results[name] = dict(uncalibrated=extended_metrics(test_y, test_p),
                             calibrated=extended_metrics(test_y, scaled),
                             temperature=calibrated.temperature, per_seed=per_seed)
    with (folder / "prediction_ledger.jsonl").open("x", encoding="utf8", newline="\n") as stream:
        for record in records:
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False)+"\n")
    write(folder / "classification.json", results)
    write(folder / "classifier_pairs.json", classifier_pairs(results))
    return results


def classifier_pairs(results):
    contrasts = (("M1_legacy_local", "M3_v2_local"), ("M2_legacy_dual", "M4_v2_dual"),
                 ("M3_v2_local", "M4_v2_dual"), ("M3_v2_local", "M5_v2_logistic"),
                 ("M1_legacy_local", "M6_truth_local_diagnostic"))
    output = {}
    for first, second in contrasts:
        paired = []
        for seed in TEST:
            a, b = (results[name]["per_seed"][seed]["macro_f1"] for name in (first, second))
            paired.append(dict(seed=seed, macro_f1_second_minus_first=b-a))
        diffs = np.asarray([row["macro_f1_second_minus_first"] for row in paired])
        half_width = 1.96*float(diffs.std(ddof=1))/np.sqrt(len(diffs))
        output[f"{first}_to_{second}"] = dict(per_seed=paired, mean=float(diffs.mean()),
                                                approximate_95_ci=[float(diffs.mean()-half_width),
                                                                   float(diffs.mean()+half_width)])
    return output


def eligible_probability_summary(rows):
    result = {}
    for name in METHODS_RUN:
        events = [e for row in rows if row["method"] == name for e in row.get("decisions", [])
                  if e.get("probabilities") is not None and e.get("positive", 0) >= 2
                  and e.get("positive") == e.get("replies")]
        values = np.asarray([e["probabilities"][0] for e in events])
        entropies = [e.get("entropy") for e in events]
        result[name] = dict(predictions=len(events), link_probability={
            "min": float(values.min()) if len(values) else None,
            "max": float(values.max()) if len(values) else None,
            "mean": float(values.mean()) if len(values) else None,
            "median": float(np.median(values)) if len(values) else None,
            "p90": float(np.quantile(values, .9)) if len(values) else None},
            threshold_passed=int(sum(v >= .60 for v in values)),
            entropy_failed=int(sum(v > .75 for v in entropies)),
            both_passed=int(sum(v >= .60 and h <= .75 for v, h in zip(values, entropies))))
    return result


def operational(folder, models):
    names = dict(matched_local="M1_legacy_local", matched_dual="M2_legacy_dual",
                 matched_local_v2="M3_v2_local", matched_dual_v2="M4_v2_dual")
    methods = [next(m for m in METHODS if m.name == name) for name in METHODS_RUN]
    rows = []
    with (folder / "trials.jsonl").open("x", encoding="utf8", newline="\n") as stream:
        for seed in OPER:
            for case in CASES:
                for method in methods:
                    row = measure(seed, case, method, models.get(names.get(method.name), ()), False)
                    rows.append(row)
                    stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+"\n")
                    stream.flush()
            print("completed operational seed", seed, len(rows), flush=True)
    summarize_trials(folder, rows)
    return rows


def summarize_trials(folder, rows):
    overview = summary(rows)
    overview["by_scenario"] = {name: {case: aggregate([r for r in rows if r["method"] == name
                                                      and r["case"] == case]) for case in CASES}
                               for name in METHODS_RUN}
    overview["eligible_probability_summary"] = eligible_probability_summary(rows)
    eligible = [{"features": event["features"]} for row in rows if row["method"] == "matched_local"
                for event in row.get("decisions", []) if event.get("features") is not None
                and event.get("positive", 0) >= 2 and event.get("positive") == event.get("replies")]
    feature_path = folder / "operational_eligible_feature_summary.json"
    if eligible and not feature_path.exists():
        write(feature_path, feature_summary({"eligible": eligible}))
    write(folder / "operational_summary.json", overview)


def provenance():
    return dict(git_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                git_dirty=bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()),
                generated_at=datetime.now(timezone.utc).isoformat(),
                python=sys.version, numpy=np.__version__, platform=platform.platform(),
                experiment_type="revision11_2_development", data_source="seeded protocol simulation",
                measurement="virtual Raft events and held-out independent scoring ledger",
                training_seeds=TRAIN, validation_seeds=VALID,
                classification_seeds=TEST, operational_seeds=OPER,
                scenarios=SCENARIOS, operational_cases=CASES, methods=METHODS_RUN,
                classifier_seed=42, learner_lr=.05, encoder_reports_per_round=5,
                label_horizon_guarded_ms=3000, threshold=.60, entropy_limit=.75)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summarize-existing", action="store_true")
    parser.add_argument("--supplementary-labels", action="store_true")
    args = parser.parse_args()
    folder = args.output
    if args.supplementary_labels:
        supplementary_labels(folder)
        print("saved seed and peer label diagnostics", flush=True)
        return
    if args.summarize_existing:
        rows = [json.loads(line) for line in (folder / "trials.jsonl").open(encoding="utf8")]
        summarize_trials(folder, rows)
        print("summarized existing", len(rows), flush=True)
        return
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "configuration.json", provenance())
    historical_mismatches(folder)
    historical_timeline(folder)
    populations = {}
    for split, seeds in (("training", TRAIN), ("validation", VALID), ("test", TEST)):
        populations[split] = {policy: collect_split(seeds, policy) for policy in POLICIES}
        matched_population(*populations[split].values())
        write(folder / f"{split}_label_quality.json",
              {policy: label_summary(groups) for policy, groups in populations[split].items()})
        write(folder / f"{split}_feature_summary.json", feature_summary(populations[split]["legacy"]))
        print("collected", split, flush=True)
    data = populations["training"]
    supplementary_labels(folder, populations)
    validation = populations["validation"]["legacy"]
    testing = populations["test"]["legacy"]
    models, training = train_models(data, validation)
    write(folder / "training.json", training)
    evaluate_models(folder, models, validation, testing)
    operational(folder, models)
    print(folder, flush=True)


if __name__ == "__main__":
    main()
