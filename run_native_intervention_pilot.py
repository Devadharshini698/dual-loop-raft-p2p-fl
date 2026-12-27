"""Bounded development pilot for native directed loss and leader replacement."""
import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from run_matched_policy_pilot import ROOT, event_rows, load_protocol, run_command


STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d"


def event_time(row):
    return datetime.fromisoformat(row["utc"]).timestamp()


def trial_command(arm, case, seed, port, options, scenario, protocol):
    settings = protocol["arms"][arm]
    command = [sys.executable, str(ROOT / "run_loopback_flower_resume.py"),
               "--raft-manifests", "--recovery-policy", settings["recovery_policy"],
               "--peer-seed", str(seed), "--application-seed",
               str(seed + protocol["application_seed_offset"]),
               "--port", str(port), "--learning-options", str(options)]
    if settings["learn_cycles"]:
        command += ["--learn-cycles", str(settings["learn_cycles"])]
    command += ["--scenario", str(scenario)] if case == "directional" else ["--replace-between-rounds"]
    return command


def window_summary(run, case):
    marker_name = "directional-fault.json" if case == "directional" else "between-round-fault.json"
    marker = json.loads((run / marker_name).read_text(encoding="utf8"))
    start = datetime.fromisoformat(marker["started_utc"]).timestamp()
    end_name = "post_window_utc" if case == "directional" else "successor_utc"
    end = datetime.fromisoformat(marker[end_name]).timestamp()
    rows = list(event_rows(run))
    window = [row for row in rows if start <= event_time(row) <= end]
    names = ("emulated_drop", "suspicion_started", "prediction", "witness_observed",
             "witness_reply", "election_timeout", "leader_elected", "advice_invalidated")
    observed = [{key: value for key, value in row.items() if key in (
        "event", "utc", "node_id", "peer_id", "source", "alive", "planner", "fallback_reason",
        "classifier_ready", "counts", "prediction", "entropy", "timer_applied", "timeout_ms",
        "installed_remaining_ms", "advice_epoch", "fault_id", "target", "term", "version")}
        for row in window if row["event"] in names]
    drops = [row for row in window if row["event"] == "emulated_drop"
             and row.get("fault_id") == marker.get("id")]
    observer = marker.get("to")
    return dict(marker=marker, window_events=observed, delivered_drops=len(drops),
                observer_suspicions=sum(row["event"] == "suspicion_started"
                                        and row.get("node_id") == observer for row in window),
                positive_witnesses=sum(row["event"] == "witness_observed" and row.get("alive")
                                       and row.get("node_id") == observer for row in window),
                applied_advice=sum(row["event"] in ("prediction", "suspicion_started")
                                   and row.get("timer_applied", False) for row in window),
                observer_election_timeouts=sum(row["event"] == "election_timeout"
                                               and row.get("node_id") == observer for row in window),
                leader_elections=sum(row["event"] == "leader_elected" for row in window),
                scenario_read_failures=sum(row["event"] == "scenario_read_failure" for row in rows))


def verify(run, arm, case):
    from verify_loopback_recovery import verify as verify_model, verify_between_round
    from verify_native_learning import verify as verify_learning
    result = verify_between_round(run) if case == "crash" else verify_model(run)
    summary = window_summary(run, case)
    if case == "directional" and not summary["delivered_drops"]:
        raise ValueError("scheduled directional fault caused no observed UDP drop")
    if summary["scenario_read_failures"]:
        raise ValueError("native peer could not read the fault scenario")
    rows = list(event_rows(run))
    labels = [row for row in rows if row["event"] == "label_resolved"]
    predictions = [row for row in rows if row["event"] in ("prediction", "suspicion_started")]
    if arm == "standard" and (predictions or any(row.get("trained") for row in labels)):
        raise ValueError("standard policy performed learning work")
    if arm == "witness" and (any(row.get("prediction") is not None for row in predictions)
                             or any(row.get("trained") for row in labels)):
        raise ValueError("witness rule performed ML inference or training")
    if arm in ("standard", "witness", "local") and any(
            row["event"] == "encoder_installed" for row in rows):
        raise ValueError("non-sharing treatment installed a shared encoder")
    replay = verify_learning(run) if arm in ("local", "dual") else None
    return dict(model=result, learning_replay=replay, decision=summary,
                training_labels=sum(row.get("trained", False) for row in labels),
                class_counts={name: sum(row.get("label") == name for row in labels)
                              for name in ("LINK_FAILURE", "CRASH", "HEALTHY_SLOW", "UNRESOLVED")},
                encoder_installs=sum(row["event"] == "encoder_installed" for row in rows))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("standard", "witness", "local", "dual"), required=True)
    parser.add_argument("--case", choices=("directional", "crash"), required=True)
    parser.add_argument("--duration-ms", type=int)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--port", type=int, default=22500)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    protocol = load_protocol()
    if args.seed not in protocol["development_seeds"]:
        parser.error("pilot is restricted to predeclared development seeds")
    if args.case == "directional" and args.duration_ms not in (100, 150, 225, 300, 450, 600):
        parser.error("duration is outside the predeclared development grid")
    if args.case == "crash" and args.duration_ms is not None:
        parser.error("leader crash has no fixed outage duration")
    name = f"duration-{args.duration_ms}" if args.case == "directional" else "replacement"
    folder = (STUDY / "runs" / "development" / f"seed-{args.seed}" / args.case /
              name / args.arm / f"attempt-{args.attempt}")
    folder.mkdir(parents=True, exist_ok=False)
    options = folder / "learning-options.json"
    options.write_text(json.dumps({"share_encoder": protocol["arms"][args.arm]["share_encoder"]}))
    scenario = folder / "scenario.json"
    if args.case == "directional":
        scenario.write_text(json.dumps(dict(trigger="between_rounds", source="leader",
                                            target="first_follower", duration_ms=args.duration_ms,
                                            recovery="none")))
    command = trial_command(args.arm, args.case, args.seed, args.port, options, scenario, protocol)
    attempt = run_command(command, folder, 600)
    report = dict(arm=args.arm, case=args.case, duration_ms=args.duration_ms, seed=args.seed,
                  protocol="matched-policy-9.8c/protocol.json", attempt=attempt, status="incomplete")
    try:
        if attempt["exit_code"] or not attempt["run"]:
            raise RuntimeError(f"native trial exited {attempt['exit_code']}")
        report["verification"] = verify(Path(attempt["run"]), args.arm, args.case)
        report["status"] = "verified"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = f"{type(error).__name__}: {error}"
    (folder / "trial.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(dict(status=report["status"], run=attempt["run"], error=report.get("error"))))
    return 0 if report["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
