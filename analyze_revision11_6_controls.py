"""Read-only simple-selection controls from the frozen 11.4 matched ledger."""
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
import json

import numpy as np


SOURCE = Path("results/revision11/11_4/matched_verified/raw_trials.jsonl")
TARGET = Path("results/revision11/11_6/simple_controls.json")
PAIRS = (("L_local_forward", "K_ungated_generic"),
         ("C_witness_relay", "M_evidence_matched"))


def compare(rows, candidate, control):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    blocks = sorted({(r["seed"], r["case"]) for r in rows})
    observations = []
    for seed, case in blocks:
        a, b = lookup[seed, case, candidate], lookup[seed, case, control]
        if a["schedule_id"] != b["schedule_id"]:
            raise ValueError("unmatched schedules")
        observations.append(dict(seed=seed, case=case,
            benefit_ms=b["recovery_ms"]-a["recovery_ms"],
            extra_bytes=a["traffic"]["total_bytes"]-b["traffic"]["total_bytes"]))
    seeds = sorted({r["seed"] for r in observations})
    seed_means = [mean(r["benefit_ms"] for r in observations if r["seed"] == s) for s in seeds]
    rng = np.random.default_rng(116)
    boots = [mean(rng.choice(seed_means, len(seeds), replace=True)) for _ in range(2000)]
    values = [r["benefit_ms"] for r in observations]
    return dict(blocks=len(blocks), seed_blocks=len(seeds),
        mean_benefit_ms=mean(values), median_benefit_ms=median(values),
        seed_block_95ci_ms=list(map(float, np.percentile(boots, (2.5, 97.5)))),
        practically_beneficial=sum(v > 40 for v in values),
        practically_harmful=sum(v < -40 for v in values),
        mean_extra_bytes=mean(r["extra_bytes"] for r in observations),
        seed_means_ms=dict(zip(seeds, seed_means, strict=True)))


def main():
    if TARGET.exists():
        raise SystemExit(f"refusing to overwrite {TARGET}")
    rows = [json.loads(line) for line in SOURCE.read_text(encoding="utf8").splitlines()]
    result = dict(source=str(SOURCE), source_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
                  note="5 seed blocks; whole-treatment comparisons, no new simulation",
                  comparisons={f"{a} vs {b}": compare(rows, a, b) for a, b in PAIRS})
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf8")
    print(TARGET)
    for name, value in result["comparisons"].items():
        print(name, value)


if __name__ == "__main__":
    main()
