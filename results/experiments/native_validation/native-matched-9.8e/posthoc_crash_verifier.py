"""Posthoc measurement correction; never changes an original trial verdict.

The frozen verifier expects an active peer process to have its initial name.
Matched preconditioning can restart that peer as nodeN-learn-K. The recorded
PID and exit code, rather than that display name, identify the stopped process.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

import verify_loopback_recovery as recovery
from run_native_intervention_pilot import verify
from native_eval_metrics import analyze


def require(condition, message):
    if not condition:
        raise ValueError(message)


def corrected_between_round(root):
    marker = json.loads((root / "between-round-fault.json").read_text())
    old = marker["old_leader"]
    require(marker["committed_round"] == 1 and old != marker["new_leader"],
            "invalid between-round marker")
    processes = json.loads((root / "processes.json").read_text())["processes"]
    matches = [p for p in processes if p["pid"] == marker["old_pid"]]
    require(len(matches) == 1, "stopped PID missing or ambiguous")
    process = matches[0]
    require(process["name"] == old or process["name"].startswith(old + "-learn-"),
            "stopped PID does not belong to old leader")
    require(process["exit_code"] == marker["old_exit_code"] != 0,
            "stopped PID exit code mismatch")
    require(any(p["name"] == old + "-between-round-restart" for p in processes),
            "old leader not restarted")
    terms = {}
    for path in (root / "runs/demo").glob("node*.jsonl"):
        for line in path.read_text(encoding="utf8").splitlines():
            event = json.loads(line)
            if event["event"] == "leader_elected":
                terms.setdefault(event["node_id"], []).append(event["term"])
    require(terms.get(old) and terms.get(marker["new_leader"]) and
            max(terms[marker["new_leader"]]) > min(terms[old]),
            "higher-term successor absent")
    evidence = json.loads((root / "matched_resume_evidence.json").read_text())
    require(evidence.get("matched") and evidence.get("between_round_replacement") == marker,
            "matched recovery evidence absent")
    return dict(recovery.verify(root), fault_delivered=True,
                between_round_replacement=marker, stopped_process_name=process["name"])


def audit(trial):
    original = json.loads(trial.read_text(encoding="utf8"))
    if original["scenario"] != "crash" or not original["attempt"].get("run"):
        return None
    if original["status"] == "failed" and original.get("error") != (
            "ValueError: old leader process was not stopped"):
        return None
    root = Path(original["attempt"]["run"])
    result = dict(original_status=original["status"], original_error=original.get("error"),
                  correction="PID and restart-aware process-name verification")
    try:
        proof = verify(root, original["arm"], "crash")
        result["status"] = "verified"
        result["verification"] = proof
        result["measured"] = analyze(root, "crash", proof)
    except Exception as error:
        result["status"] = "failed"
        result["error"] = f"{type(error).__name__}: {error}"
    target = trial.with_name("posthoc.json")
    target.write_text(json.dumps(result, indent=2), encoding="utf8")
    return target, result["status"]


def main():
    recovery.verify_between_round = corrected_between_round
    study = Path(__file__).resolve().parent
    for trial in sorted((study / "runs").rglob("trial.json")):
        outcome = audit(trial)
        if outcome:
            print(outcome[0].relative_to(study), outcome[1], flush=True)


if __name__ == "__main__":
    main()
