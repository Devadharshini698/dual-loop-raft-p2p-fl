"""Run one preserved-configuration native Flower health gate, without fault injection."""
import argparse
import json
import subprocess
from pathlib import Path

from run_matched_policy_pilot import ROOT, load_protocol, run_command, trial_command


STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d1"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=("standard", "witness", "local", "dual"), required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--scenario-present", action="store_true",
                        help="load the predeclared fault file but exit before injecting it")
    args = parser.parse_args()
    protocol = load_protocol()
    if args.seed not in protocol["development_seeds"] or args.attempt < 1:
        parser.error("use a predeclared development seed and positive attempt number")
    mode = "scenario-present" if args.scenario_present else "plain"
    folder = STUDY / "runs" / f"seed-{args.seed}" / mode / args.arm / f"attempt-{args.attempt}"
    folder.mkdir(parents=True, exist_ok=False)
    settings = protocol["arms"][args.arm]
    options = folder / "learning-options.json"
    options.write_text(json.dumps({"share_encoder": settings["share_encoder"]}), encoding="utf8")
    command = trial_command(protocol, args.arm, args.seed, "healthy", args.port, options)
    if args.scenario_present:
        scenario = folder / "scenario.json"
        scenario.write_text(json.dumps(dict(trigger="between_rounds", source="leader",
                                            target="first_follower", duration_ms=300,
                                            recovery="none")), encoding="utf8")
        command += ["--scenario", str(scenario)]
    attempt = run_command(command, folder, 600)
    record = dict(arm=args.arm, seed=args.seed, application_seed=args.seed + 10000,
                  reference_protocol="matched-policy-9.8c/protocol.json",
                  reference_commit=subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                            cwd=ROOT, text=True).strip(),
                  attempt=attempt, status="incomplete")
    try:
        if attempt["exit_code"] or not attempt["run"]:
            raise RuntimeError(f"native controller exited {attempt['exit_code']}")
        run = Path(attempt["run"])
        from verify_loopback_recovery import audit_healthy
        record["healthy_verification"] = audit_healthy(run)
        if args.arm in ("local", "dual"):
            from verify_native_learning import verify
            record["learning_replay"] = verify(run)
        record["status"] = "verified"
    except Exception as error:
        record["status"] = "failed"
        record["error"] = f"{type(error).__name__}: {error}"
    (folder / "trial.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    print(json.dumps(dict(status=record["status"], run=attempt["run"], error=record.get("error"))))
    return 0 if record["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
