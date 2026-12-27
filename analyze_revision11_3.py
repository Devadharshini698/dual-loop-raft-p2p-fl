"""Recalculate relay categories and representative traces from raw trial ledgers."""
from collections import Counter
from pathlib import Path
from statistics import mean
import argparse
import json


ROOT = Path("results/revision11/11_3/matched_final")
CATEGORIES = ("WITNESS_REQ", "WITNESS_RESP", "client", "relay_first", "relay_second",
              "receipt_ack", "relay_ack_second", "relay_ack_first")


def read_rows():
    return [json.loads(line) for line in (ROOT / "raw_trials.jsonl").read_text(
        encoding="utf8").splitlines()]


def analysis(rows):
    result = {}
    for method in sorted({r["method"] for r in rows}):
        own = [r for r in rows if r["method"] == method]
        counts = sum((Counter(r["workload"]["relay"]["counts"]) for r in own), Counter())
        traffic = {k: mean(r["bytes_by_kind"].get(k, 0) for r in own) for k in CATEGORIES}
        ready = [v for r in own for v in r["workload"]["relay"]["readiness_to_commit_ms"]]
        result[method] = dict(counts=dict(counts), mean_category_bytes=traffic,
                              readiness_to_commit_mean_ms=mean(ready) if ready else None,
                              completed=sum(r["status"] == "complete" for r in own), trials=len(own),
                              exact_models=sum(r["workload"]["exact_model"] is True for r in own),
                              consistent_prefixes=sum(r["prefix_consistent"] for r in own))
    return result


def selected(rows):
    pairs = json.loads((ROOT / "paired.json").read_text(encoding="utf8"))
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    specs = (("beneficial_relay", "C_witness_relay vs A_direct", lambda v: v > 100),
             ("unnecessary_relay", "C_witness_relay vs A_direct", lambda v: v == 0),
             ("harmful_timeout", "B_timeout vs A_direct", lambda v: v < 0),
             ("witness_slower_than_generic", "C_witness_relay vs E_generic_relay", lambda v: v < 0))
    chosen = {}
    for name, comparison, predicate in specs:
        candidate, control = comparison.split(" vs ")
        observation = next((o for o in pairs[comparison]["observations"]
                            if predicate(o["difference_ms"])
                            and (name != "unnecessary_relay" or lookup[
                                (o["seed"], o["case"], candidate)]["workload"]["relay"]["attempts"] > 0)), None)
        if observation is None:
            chosen[name] = None
            continue
        seed, case = observation["seed"], observation["case"]
        chosen[name] = dict(seed=seed, case=case, difference_ms=observation["difference_ms"],
            candidate={k: lookup[(seed, case, candidate)][k] for k in
                       ("status", "recovery_ms", "leaders", "votes")},
            control={k: lookup[(seed, case, control)][k] for k in
                     ("status", "recovery_ms", "leaders", "votes")},
            relay_events=lookup[(seed, case, candidate)]["workload"]["relay"]["events"])
    failure = next((r for r in rows if r["method"] == "C_witness_relay"
                    and r["workload"]["relay"]["failed"] > 0), None)
    chosen["failed_relay"] = None if failure is None else dict(
        seed=failure["seed"], case=failure["case"], status=failure["status"],
        events=failure["workload"]["relay"]["events"])
    return chosen


def main():
    global ROOT
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--refine-traces", action="store_true")
    args = parser.parse_args()
    ROOT = args.root
    rows = read_rows()
    values = (("selected_traces_refined.json", selected(rows)),) if args.refine_traces else (
        ("analysis.json", analysis(rows)), ("selected_traces.json", selected(rows)))
    for name, value in values:
        target = ROOT / name
        if target.exists():
            raise SystemExit(f"refusing to overwrite {target}")
        target.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf8")


if __name__ == "__main__":
    main()
