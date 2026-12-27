"""Run the frozen 9.8E single-host native evaluation one seed block at a time."""
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

from experiment_artifacts import provenance
from native_eval_metrics import analyze
from run_matched_policy_pilot import ROOT, run_command
from run_native_intervention_pilot import verify


STUDY = ROOT / "results/experiments/native_validation/native-matched-9.8e"


def protocol():
    data = json.loads((STUDY / "protocol.json").read_text(encoding="utf8"))
    if data["evaluation_seeds"] != [101, 102, 103, 104, 105]:
        raise ValueError("frozen evaluation seeds changed")
    return data


def plan_rows(spec):
    rows = []
    for block, seed in enumerate(spec["evaluation_seeds"]):
        for position, scenario in enumerate(spec["scenario_order_by_seed"][str(seed)]):
            order = spec["arm_orders"][block]
            arms = order if scenario == "directional" else list(reversed(order))
            for slot, arm in enumerate(arms):
                rows.append(dict(seed=seed, scenario=scenario, arm=arm,
                                 port=32000 + 4000 * block + 1500 * position + 300 * slot,
                                 sequence=len(rows)))
    return rows


def current_sources():
    record = provenance("native_matched_9_8e", [], {}, "native source", "SHA-256")
    return record["source_sha256"]


def freeze(spec):
    rows = plan_rows(spec)
    if len(rows) != 40 or len({(r["seed"], r["scenario"], r["arm"]) for r in rows}) != 40:
        raise ValueError("invalid 40-trial plan")
    target = STUDY / "plan.json"
    if target.exists():
        if json.loads(target.read_text(encoding="utf8")) != rows:
            raise ValueError("frozen trial plan differs")
    else:
        target.write_text(json.dumps(rows, indent=2), encoding="utf8")
    source = STUDY / "source-freeze.json"
    hashes = current_sources()
    if source.exists():
        if json.loads(source.read_text(encoding="utf8")) != hashes:
            raise ValueError("source changed after evaluation freeze")
    else:
        source.write_text(json.dumps(hashes, indent=2), encoding="utf8")
    return rows


def command_for(row, spec, folder):
    arm, scenario = row["arm"], row["scenario"]
    settings = spec["arms"][arm]
    options = folder / "learning-options.json"
    options.write_text(json.dumps(dict(share_encoder=settings["share_encoder"])), encoding="utf8")
    command = [sys.executable, str(ROOT / "run_loopback_flower_resume.py"),
               "--raft-manifests", "--recovery-policy", settings["recovery_policy"],
               "--peer-seed", str(row["seed"]), "--application-seed",
               str(row["seed"] + spec["application_seed_offset"]),
               "--port", str(row["port"]), "--learning-options", str(options),
               "--learn-cycles", "60", "--matched-preconditioning"]
    if scenario == "directional":
        fault = spec["scenarios"][scenario]
        scenario_file = folder / "scenario.json"
        scenario_file.write_text(json.dumps(dict(trigger=fault["trigger"], source="leader",
                                                target=fault["target"],
                                                duration_ms=fault["duration_ms"],
                                                recovery="none")), encoding="utf8")
        command += ["--scenario", str(scenario_file)]
    else:
        command.append("--replace-between-rounds")
    return command


def run_trial(row, spec):
    folder = STUDY / "runs" / f"seed-{row['seed']}" / row["scenario"] / row["arm"] / "attempt-1"
    if folder.exists():
        record = folder / "trial.json"
        if not record.exists():
            raise RuntimeError(f"incomplete existing attempt: {folder}")
        return json.loads(record.read_text(encoding="utf8"))
    folder.mkdir(parents=True, exist_ok=False)
    command = command_for(row, spec, folder)
    attempt = run_command(command, folder, spec["trial_timeout_seconds"])
    record = dict(**row, attempt=attempt, status="incomplete",
                  protocol_sha256=hashlib.sha256((STUDY / "protocol.json").read_bytes()).hexdigest(),
                  python=sys.version.split()[0], executable=sys.executable,
                  platform=platform.platform())
    try:
        if attempt["exit_code"] or not attempt["run"]:
            raise RuntimeError(f"native controller exited {attempt['exit_code']}")
        run = Path(attempt["run"])
        proof = verify(run, row["arm"], row["scenario"])
        record["verification"] = proof
        record["measured"] = analyze(run, row["scenario"], proof)
        if record["measured"]["warmup"]["explicit_restarts"] != 21:
            raise ValueError("unequal final warm-up restart exposure")
        record["status"] = "verified"
    except Exception as error:
        record["status"] = "failed"
        record["error"] = f"{type(error).__name__}: {error}"
    (folder / "trial.json").write_text(json.dumps(record, indent=2), encoding="utf8")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    spec = protocol()
    if Path(sys.prefix).name != ".venv":
        parser.error("run 9.8E only with the project .venv interpreter")
    rows = freeze(spec)
    if args.plan_only:
        print(f"frozen {len(rows)} trials; no evaluation run opened", flush=True)
        return 0
    if args.seed not in spec["evaluation_seeds"]:
        parser.error("select one frozen evaluation seed block")
    for row in (r for r in rows if r["seed"] == args.seed):
        result = run_trial(row, spec)
        print(row["sequence"], row["scenario"], row["arm"], result["status"],
              result.get("error", ""), flush=True)
        if result["attempt"]["exit_code"] == -1 or (result["attempt"]["run"] and
                not (Path(result["attempt"]["run"]) / "processes.json").exists()):
            print("controller cleanup unverified; stop this batch before another trial", flush=True)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
