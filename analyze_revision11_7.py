"""Seed-clustered descriptions of frozen multi-round simulator ledgers."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean, median
import argparse
import json

import numpy as np


PAIRS = (("I_conventional_generic", "H_conventional"),
         ("E_generic_relay", "A_direct"),
         ("J_conventional_witness", "I_conventional_generic"),
         ("I_conventional_generic", "E_generic_relay"),
         ("D_relay_timeout", "I_conventional_generic"))
MARGIN_MS = 40


def load(root):
    path = root / "raw_trials.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    return rows, manifest, sha256(path.read_bytes()).hexdigest()


def check_rounds(row):
    records = row.get("workload", {}).get("round_records", [])
    expected = row.get("workload", {}).get("expected_digests", [])
    errors = []
    for index, record in enumerate(records):
        chosen = {}
        for item in record["accepted"]:
            key = tuple(item["key"])
            if key in chosen and chosen[key] != item["payload_digest"]:
                errors.append(f"round_{index+1}_conflicting_committed_payload")
            chosen.setdefault(key, item["payload_digest"])
        identities = list(chosen)
        if (record["round"] != index + 1 or len(identities) != 5
                or record["unique_contributors"] != 5):
            errors.append(f"round_{index+1}_contribution_identity")
        if record.get("conflicting_log_entries", 0):
            errors.append(f"round_{index+1}_conflicting_log_entries")
        if any(key[:3] != ("training", index+1, record["base_digest"]) for key in identities):
            errors.append(f"round_{index+1}_wrong_base_or_session")
        if record["model_digest"] != expected[index]:
            errors.append(f"round_{index+1}_model")
        if index and record["base_digest"] != records[index-1]["model_digest"]:
            errors.append(f"round_{index+1}_base_progression")
    if row.get("status") == "complete" and len(records) != row["rounds_intended"]:
        errors.append("incomplete_marked_complete")
    if row.get("workload", {}).get("duplicate_applications", 0):
        errors.append("duplicate_application")
    if row.get("prefix_consistent") is False:
        errors.append("prefix_conflict")
    return errors


def method_summary(rows, name):
    own = [r for r in rows if r["method"] == name]
    complete = [r for r in own if r["status"] == "complete"]
    sessions = [r["session_ms"] for r in complete]
    rounds = [round for r in own for round in r.get("workload", {}).get("round_records", [])]
    durations = [round["checkpoint_ms"]-round["start_ms"] for round in rounds]
    categories = Counter()
    for r in own:
        categories.update(r.get("bytes_by_kind", {}))
    return dict(attempted=len(own), statuses=dict(Counter(r["status"] for r in own)),
                rounds_intended=sum(r.get("rounds_intended", 0) for r in own),
                rounds_completed=len(rounds),
                mean_session_ms=mean(sessions) if sessions else None,
                median_session_ms=median(sessions) if sessions else None,
                p95_session_ms=float(np.percentile(sessions, 95)) if sessions else None,
                max_session_ms=max(sessions) if sessions else None,
                mean_round_ms=mean(durations) if durations else None,
                p95_round_ms=float(np.percentile(durations, 95)) if durations else None,
                mean_bytes=mean(r["traffic"]["total_bytes"] for r in own if "traffic" in r),
                bytes_by_kind=dict(categories),
                direct_retry_bytes=sum(r.get("direct_retry_bytes", 0) for r in own),
                mean_elections=mean(r["elections"] for r in own if "elections" in r),
                mean_handovers=mean(r["handovers"] for r in own if "handovers" in r),
                final_accuracy=[r["workload"]["accuracy"] for r in complete])


def matched_blocks(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["seed"], row["case"]), []).append(row)
    errors = []
    for (seed, case), block in groups.items():
        schedules = {r.get("logical_schedule_id") for r in block}
        bases = {records[0].get("base_digest") if records else None for r in block
                 for records in [r.get("workload", {}).get("round_records", [])]}
        references = {tuple(r.get("workload", {}).get("expected_digests", ())) for r in block}
        if len(schedules) != 1 or len(bases) != 1 or len(references) != 1:
            errors.append(dict(seed=seed, case=case, schedules=len(schedules),
                               bases=len(bases), references=len(references)))
    return errors


def compare(rows, seeds, cases, candidate, control, rounds):
    lookup = {(r["seed"], r["case"], r["method"]): r for r in rows}
    pairs, missing = [], []
    ceiling = rounds * 1800 + 1000
    for seed in seeds:
        for case in cases:
            a, b = lookup[seed, case, candidate], lookup[seed, case, control]
            if a.get("logical_schedule_id") != b.get("logical_schedule_id"):
                missing.append(dict(seed=seed, case=case, reason="unmatched_schedule"))
                continue
            if "traffic" not in a or "traffic" not in b:
                missing.append(dict(seed=seed, case=case, reason="execution_error"))
                continue
            a_time = a["session_ms"] if a["status"] == "complete" else ceiling
            b_time = b["session_ms"] if b["status"] == "complete" else ceiling
            pairs.append(dict(seed=seed, case=case, benefit_ms=b_time-a_time,
                              both_complete=a["status"] == b["status"] == "complete",
                              candidate_status=a["status"], control_status=b["status"],
                              extra_bytes=a["traffic"]["total_bytes"]-b["traffic"]["total_bytes"],
                              candidate_rounds=a["rounds_completed"],
                              control_rounds=b["rounds_completed"]))
    values = [p["benefit_ms"] for p in pairs]
    blocks = {seed:mean(p["benefit_ms"] for p in pairs if p["seed"] == seed)
              for seed in seeds if any(p["seed"] == seed for p in pairs)}
    rng = np.random.default_rng(117)
    seed_values = list(blocks.values())
    boots = [mean(rng.choice(seed_values, len(seed_values), replace=True))
             for _ in range(4000)] if seed_values else []
    return dict(pairs=len(pairs), both_complete=sum(p["both_complete"] for p in pairs),
                missing=missing, mean_benefit_ms=mean(values) if values else None,
                median_benefit_ms=median(values) if values else None,
                seed_block_95ci_ms=list(map(float, np.percentile(boots, [2.5, 97.5]))) if boots else None,
                improved=sum(x > MARGIN_MS for x in values),
                unchanged=sum(-MARGIN_MS <= x <= MARGIN_MS for x in values),
                degraded=sum(x < -MARGIN_MS for x in values),
                worst_degradation_ms=max(0, -min(values)) if values else None,
                mean_extra_bytes=mean(p["extra_bytes"] for p in pairs) if pairs else None,
                seed_means_ms=blocks, leave_one_seed_out_ms={str(s):mean(v for k,v in blocks.items() if k != s)
                    for s in blocks} if len(blocks) > 1 else {}, observations=pairs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("pilot", "pilot_instrumented", "representative",
                                          "stability", "targeted"))
    parser.add_argument("--name", default="analysis.json")
    args = parser.parse_args()
    root = Path("results/revision11/11_7") / args.phase
    output = root / args.name
    if output.exists():
        raise SystemExit(f"refusing to overwrite {output}")
    rows, manifest, digest = load(root)
    names = [arm["name"] for arm in manifest["arms"]]
    errors = [dict(seed=r["seed"], case=r["case"], method=r["method"], errors=check_rounds(r))
              for r in rows if check_rounds(r)]
    pairs = {f"{a} vs {b}":compare(rows, manifest["seeds"], manifest["cases"], a, b,
                                   manifest["rounds"]) for a,b in PAIRS if a in names and b in names}
    repeats = sum(len(record["accepted"])-len({tuple(x["key"]) for x in record["accepted"]})
                  + record.get("repeated_log_entries", 0)
                  for row in rows for record in row.get("workload", {}).get("round_records", []))
    result = dict(raw_sha256=digest, sessions=len(rows), independent_seeds=len(manifest["seeds"]),
                  repeated_committed_log_entries=repeats,
                  recorder_note="initial representative accepted array contains all log entries; identical repeated keys are not duplicate model applications",
                  integrity_errors=errors, matched_block_errors=matched_blocks(rows),
                  methods={name:method_summary(rows,name) for name in names},
                  comparisons=pairs)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8")
    print(output, 'sessions', len(rows), 'integrity_errors', len(errors))


if __name__ == "__main__":
    main()
