"""One fixed development intervention trial with observed post-restart evidence."""
import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from run_matched_policy_pilot import ROOT, event_rows, load_protocol, run_command
from run_native_intervention_pilot import trial_command, verify


STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d1"


def in_window(row, start, end):
    stamp = datetime.fromisoformat(row["utc"])
    return datetime.fromisoformat(start) <= stamp <= datetime.fromisoformat(end)


def evidence_check(run):
    marker = json.loads((run / "post-restoration-evidence.json").read_text(encoding="utf8"))
    rows = list(event_rows(run))
    window = [row for row in rows if in_window(row, marker["started_utc"], marker["ended_utc"])]
    drops = [row for row in window if row["event"] == "emulated_drop"
             and row.get("fault_id") == marker["id"]]
    if not drops:
        raise ValueError("post-restoration evidence outage caused no observed UDP drop")
    observer = marker["observer"]
    def view(key):
        return next((s for s in marker[key] if s["node_id"] == observer), None)
    return dict(observer=observer, delivered_drops=len(drops),
                labels=sum(r["event"] == "label_resolved" and r["node_id"] == observer
                           for r in window), before=view("pre_status"), after=view("post_status"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("standard", "witness", "local", "dual"), required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--duration-ms", type=int, default=300)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    protocol = load_protocol()
    if args.seed not in protocol["development_seeds"] or args.duration_ms != 300 or args.attempt < 1:
        parser.error("9.8D.1 uses the predeclared development seed and 300 ms outage")
    folder = STUDY / "runs" / "pilot" / f"seed-{args.seed}" / args.arm / f"attempt-{args.attempt}"
    folder.mkdir(parents=True, exist_ok=False)
    options = folder / "learning-options.json"
    options.write_text(json.dumps(dict(share_encoder=protocol["arms"][args.arm]["share_encoder"])),
                       encoding="utf8")
    scenario = folder / "scenario.json"
    scenario.write_text(json.dumps(dict(trigger="between_rounds", source="leader",
                                        target="first_follower", duration_ms=args.duration_ms,
                                        recovery="none")), encoding="utf8")
    command = trial_command(args.arm, "directional", args.seed, args.port, options,
                            scenario, protocol) + ["--post-restoration-evidence"]
    attempt = run_command(command, folder, 600)
    record = dict(arm=args.arm, seed=args.seed, duration_ms=args.duration_ms,
                  source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                        cwd=ROOT, text=True).strip(),
                  attempt=attempt, status="incomplete")
    try:
        if attempt["exit_code"] or not attempt["run"]:
            raise RuntimeError(f"native controller exited {attempt['exit_code']}")
        run = Path(attempt["run"])
        record["verification"] = verify(run, args.arm, "directional")
        record["post_restoration"] = evidence_check(run)
        record["status"] = "verified"
    except Exception as error:
        record["status"] = "failed"
        record["error"] = f"{type(error).__name__}: {error}"
    (folder / "trial.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print(json.dumps(dict(status=record["status"], run=attempt["run"],
                          error=record.get("error"))), flush=True)
    return 0 if record["status"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
