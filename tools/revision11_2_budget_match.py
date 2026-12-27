"""Supplementary legacy versus V2 learning on identical resolved candidates."""
import argparse
import json
from pathlib import Path

import numpy as np

from run_revision11_2 import TRAIN, VALID, TEST, collect_split, extended_metrics, key, predict
from src.baselines.benchmark_config import METHODS
from src.baselines.benchmark_training import fit


def collect():
    old = collect_split(TRAIN, "legacy")
    revised = collect_split(TRAIN, "delayed-evidence-v2")
    matched = {}
    for seed in TRAIN:
        original = {key(row): row for row in old[seed]}
        if set(original) != {key(row) for row in revised[seed]}:
            raise ValueError("label policies changed candidate identities")
        if any(original[key(row)]["features"] != row["features"] for row in revised[seed]):
            raise ValueError("label policies changed candidate features")
        matched[seed] = [original[key(row)] for row in revised[seed] if row["label"] >= 0]
        if any(row["label"] < 0 for row in matched[seed]):
            raise ValueError("legacy candidate missing resolved label")
    return matched, revised


def blocks(groups):
    return [[groups[TRAIN[10*peer+step]] for step in range(10)] for peer in range(5)]


def score(models, groups):
    per_seed, all_truth, all_prob = {}, [], []
    for seed, rows in groups.items():
        probabilities = predict(models, rows, seed % 5)
        truth = [row["truth"] for row in rows]
        per_seed[seed] = extended_metrics(truth, probabilities)
        all_truth.extend(truth)
        all_prob.extend(probabilities.tolist())
    return dict(pooled=extended_metrics(all_truth, all_prob), per_seed=per_seed)


def run(folder):
    old, revised = collect()
    validation = list(collect_split(VALID, "legacy").values())[:5]
    testing = collect_split(TEST, "legacy")
    output = dict(training_candidates=sum(len(rows) for rows in old.values()),
                  matched_seed_blocks=list(TRAIN), heldout_seed_blocks=list(TEST),
                  method="Same V2-resolved candidate identities and chronological blocks; legacy or V2 labels")
    for policy, groups in (("legacy", old), ("v2", revised)):
        for method_name in ("matched_local", "matched_dual"):
            method = next(item for item in METHODS if item.name == method_name)
            models, details = fit(method, blocks(groups), validation)
            name = f"{policy}_{method_name}"
            output[name] = dict(**score(models, testing), installs=len(details["installs"]),
                                trained_counts=details["counts"], traffic=details["traffic"])
    pairs = {}
    for method_name in ("matched_local", "matched_dual"):
        a, b = (output[f"{policy}_{method_name}"]["per_seed"] for policy in ("legacy", "v2"))
        differences = np.asarray([b[seed]["macro_f1"]-a[seed]["macro_f1"] for seed in TEST])
        half = 1.96*float(differences.std(ddof=1))/np.sqrt(len(differences))
        pairs[method_name] = dict(mean=float(differences.mean()),
                                  approximate_95_ci=[float(differences.mean()-half),
                                                     float(differences.mean()+half)],
                                  per_seed=differences.tolist())
    output["paired_v2_minus_legacy"] = pairs
    with (folder / "budget_matched.json").open("x", encoding="utf8") as stream:
        json.dump(output, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)


if __name__ == "__main__":
    main()
