"""Run one matched native UDP mechanism trial; never call it a Flower recovery trial."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from run_matched_policy_pilot import ROOT, event_rows, learning_summary, load_protocol, run_command


STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d"


def elapsed_window(rows, start, end):
    low, high = (datetime.fromisoformat(value).timestamp() for value in (start, end))
    return [row for row in rows if low <= datetime.fromisoformat(row["utc"]).timestamp() <= high]


def summarize(run, arm):
    outage = json.loads((run / "directional-fault.json").read_text(encoding="utf8"))
    crash = json.loads((run / "leader-crash-fault.json").read_text(encoding="utf8"))
    rows = list(event_rows(run))
    impaired = elapsed_window(rows, outage["started_utc"], outage["post_window_utc"])
    failed = elapsed_window(rows, crash["started_utc"], crash["successor_utc"])
    drops = [row for row in impaired if row["event"] == "emulated_drop"
             and row.get("fault_id") == outage["id"]]
    if not drops or any(row["event"] == "scenario_read_failure" for row in rows):
        raise ValueError("directional outage was not delivered or scenario could not be read")
    if crash["old_leader"] == crash["new_leader"] or crash["old_exit_code"] == 0:
        raise ValueError("leader replacement was not observed")
    states = [json.loads(path.read_text()) for path in (run / "state").glob("node*.json")]
    prefixes = [state["log"][:state["commit_index"] + 1] for state in states]
    if len(states) != 5 or any(prefix != prefixes[0] for prefix in prefixes):
        raise ValueError("committed Raft prefixes diverged")
    learned = learning_summary(run)
    if arm == "standard" and (learned["local_updates"] or learned["predictions"]):
        raise ValueError("standard arm performed learning work")
    if arm == "witness" and (learned["local_updates"] or any(
            row.get("prediction") is not None for row in rows
            if row["event"] in ("prediction", "suspicion_started"))):
        raise ValueError("witness arm performed ML work")
    if arm in ("standard", "witness", "local") and learned["encoder_installs"]:
        raise ValueError("non-sharing arm installed an encoder")
    if arm in ("local", "dual"):
        from verify_native_learning import verify
        replay = verify(run)
    else:
        replay = None
    def decisions(window):
        selected = [row for row in window if row["event"] in
                    ("suspicion_started", "prediction", "witness_observed", "election_timeout",
                     "leader_elected", "advice_invalidated")]
        return [{key: value for key, value in row.items() if key in (
            "utc", "node_id", "event", "peer_id", "source", "alive", "term", "version",
            "prediction", "entropy", "classifier_ready", "counts", "planner", "fallback_reason",
            "timer_applied", "timeout_ms", "installed_remaining_ms", "advice_epoch")}
            for row in selected]
    return dict(outage=outage, crash=crash, delivered_drops=len(drops),
                outage_decisions=decisions(impaired), crash_decisions=decisions(failed),
                observer_suspicions=sum(row["event"] == "suspicion_started" and
                                        row.get("node_id") == outage["to"] for row in impaired),
                positive_witnesses=sum(row["event"] == "witness_observed" and
                                       row.get("node_id") == outage["to"] and row.get("alive")
                                       for row in impaired),
                outage_applied=sum(row.get("timer_applied", False) for row in impaired
                                   if row["event"] in ("prediction", "suspicion_started")),
                outage_elections=sum(row["event"] == "election_timeout" for row in impaired),
                crash_elections=sum(row["event"] == "election_timeout" for row in failed),
                sampled_learning=learned, learning_replay=replay,
                committed_prefix_length=len(prefixes[0]), flower_completed_rounds=None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("standard", "witness", "local", "dual"), required=True)
    parser.add_argument("--duration-ms", type=int, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--port", type=int, default=24500)
    args = parser.parse_args()
    protocol = load_protocol()
    if args.seed not in protocol["development_seeds"] or args.duration_ms not in (100, 150, 225, 300, 450, 600):
        parser.error("only the frozen development seed and duration grid are allowed")
    folder = STUDY / "runs" / "development" / f"seed-{args.seed}" / "udp_mechanism" / f"duration-{args.duration_ms}" / args.arm
    folder.mkdir(parents=True, exist_ok=False)
    settings = protocol["arms"][args.arm]
    options = folder / "learning-options.json"
    options.write_text(json.dumps({"share_encoder": settings["share_encoder"]}), encoding="utf8")
    scenario = folder / "scenario.json"
    scenario.write_text(json.dumps(dict(trigger="after_learning", source="leader",
                                        target="first_follower", duration_ms=args.duration_ms,
                                        recovery="none")), encoding="utf8")
    command = [sys.executable, str(ROOT / "run_loopback_flower_resume.py"),
               "--udp-only", "--scenario", str(scenario), "--peer-seed", str(args.seed),
               "--recovery-policy", settings["recovery_policy"], "--port", str(args.port),
               "--learning-options", str(options)]
    if settings["learn_cycles"]:
        command += ["--learn-cycles", str(settings["learn_cycles"])]
    attempt = run_command(command, folder, 600)
    result = dict(arm=args.arm, duration_ms=args.duration_ms, seed=args.seed,
                  status="incomplete", attempt=attempt,
                  scope="single-host real UDP peers; no Flower process in this trial")
    try:
        if attempt["exit_code"] or not attempt["run"]:
            raise RuntimeError(f"native process exited {attempt['exit_code']}")
        result["verification"] = summarize(Path(attempt["run"]), args.arm)
        result["status"] = "verified"
    except Exception as error:
        result["status"] = "failed"
        result["error"] = f"{type(error).__name__}: {error}"
    (folder / "trial.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    print(json.dumps(dict(status=result["status"], run=attempt["run"], error=result.get("error"))))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
