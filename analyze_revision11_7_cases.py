"""Descriptive case and round contrasts from completed multi-round ledgers."""
from hashlib import sha256
from pathlib import Path
from statistics import mean
import argparse
import json


PAIRS = (("I_conventional_generic", "H_conventional"),
         ("J_conventional_witness", "I_conventional_generic"))


def analyze(rows, first, second):
    lookup = {(r["seed"], r["case"], r["method"]):r for r in rows}
    seeds = sorted({r["seed"] for r in rows})
    cases = sorted({r["case"] for r in rows})
    result = {}
    for case in cases:
        observations = []
        for seed in seeds:
            a, b = lookup[seed, case, first], lookup[seed, case, second]
            if a["status"] != b["status"] or a["status"] != "complete":
                observations.append(dict(seed=seed, status="incomplete_pair"))
                continue
            per_round = []
            for candidate, control in zip(a["workload"]["round_records"],
                                          b["workload"]["round_records"], strict=True):
                a_ms = candidate["checkpoint_ms"] - candidate["start_ms"]
                b_ms = control["checkpoint_ms"] - control["start_ms"]
                per_round.append(b_ms-a_ms)
            observations.append(dict(seed=seed, status="complete",
                                     session_benefit_ms=b["session_ms"]-a["session_ms"],
                                     round_benefit_ms=per_round))
        valid = [x for x in observations if x["status"] == "complete"]
        result[case] = dict(observations=observations,
                            mean_session_benefit_ms=mean(x["session_benefit_ms"] for x in valid)
                                if valid else None,
                            mean_round_benefit_ms=[mean(x["round_benefit_ms"][i] for x in valid)
                                for i in range(len(valid[0]["round_benefit_ms"]))] if valid else [])
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("representative", "stability", "targeted"))
    args = parser.parse_args()
    root = Path("results/revision11/11_7") / args.phase
    source = root / "raw_trials.jsonl"
    target = root / "per_case_round.json"
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    rows = [json.loads(line) for line in source.read_text(encoding="utf8").splitlines()]
    names = {r["method"] for r in rows}
    result = dict(source_sha256=sha256(source.read_bytes()).hexdigest(),
                  caution="rounds within a session are not independent samples",
                  comparisons={f"{a} vs {b}":analyze(rows,a,b) for a,b in PAIRS
                               if a in names and b in names})
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(target)


if __name__ == "__main__":
    main()
