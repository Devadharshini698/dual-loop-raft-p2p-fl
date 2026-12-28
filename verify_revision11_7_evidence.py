"""Check frozen phase ledgers, source snapshots and contribution identities."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json


ROOT = Path("results/revision11/11_7")
PHASES = ("pilot", "pilot_instrumented", "representative", "stability", "targeted")


def lines(path):
    return [json.loads(row) for row in path.read_text(encoding="utf8").splitlines()]


def source_at_run(name, phase):
    current = Path(name)
    if phase in ("representative", "pilot_instrumented") and current.name in (
            "multiround_trial.py", "multiround_workload.py"):
        return ROOT / "representative/source_at_run" / current.name
    return current


def verify_phase(phase):
    root = ROOT / phase
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    checks = json.loads((root / "checksums.json").read_text(encoding="utf8"))
    bad = [name for name,digest in checks.items()
           if sha256((root / name).read_bytes()).hexdigest() != digest]
    for name,digest in manifest.get("source_hashes", {}).items():
        if sha256(source_at_run(name, phase).read_bytes()).hexdigest() != digest:
            bad.append(name)
    trials = lines(root / "raw_trials.jsonl")
    expected = len(manifest["seeds"])*len(manifest["cases"])*len(manifest["arms"])
    if len(trials) != expected:
        bad.append("trial_count")
    contributions = lines(root / "contributions.jsonl")
    grouped = defaultdict(dict)
    repeats, conflicts = 0, 0
    for row in contributions:
        group = (row["seed"], row["case"], row["method"], row["round"])
        key = tuple(row["key"])
        if key in grouped[group]:
            repeats += 1
            conflicts += grouped[group][key] != row["payload_digest"]
        grouped[group].setdefault(key, row["payload_digest"])
    complete = sum(row["status"] == "complete" for row in trials)
    return dict(phase=phase, expected_sessions=expected, actual_sessions=len(trials),
                complete_sessions=complete, unique_contributions=sum(map(len,grouped.values())),
                repeated_log_records=repeats,
                conflicting_payloads=conflicts, mismatches=bad)


def main():
    target = ROOT / "evidence_verification.json"
    if target.exists():
        raise SystemExit(f"refusing to overwrite {target}")
    records = [verify_phase(phase) for phase in PHASES]
    if any(row["mismatches"] or row["conflicting_payloads"] for row in records):
        raise SystemExit(f"evidence verification failed: {records}")
    target.write_text(json.dumps(records,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print(target,[(r["phase"],r["actual_sessions"],r["complete_sessions"],
                   r["repeated_log_records"]) for r in records])


if __name__ == "__main__":
    main()
