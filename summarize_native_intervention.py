"""Derive the 9.8D development summary from retained native trial artifacts."""
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

from run_matched_policy_pilot import event_rows


ROOT = Path(__file__).resolve().parent
STUDY = ROOT / "results/experiments/native_validation/intervention-9.8d"
ARMS = ("standard", "witness", "local", "dual")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trial_row(path):
    data = json.loads(path.read_text(encoding="utf8"))
    row = dict(arm=data["arm"], status=data["status"], trial_sha256=sha256(path),
               trial_path=path.relative_to(STUDY).as_posix(),
               run_id=Path(data["attempt"]["run"]).name if data["attempt"]["run"] else None)
    if data["status"] != "verified":
        row["error"] = data.get("error")
        return row
    item = data["verification"]
    outage, crash, learning = item["outage"], item["crash"], item["sampled_learning"]
    elapsed = (datetime.fromisoformat(crash["successor_utc"]) -
               datetime.fromisoformat(crash["started_utc"])).total_seconds()
    observer = outage["to"]
    pre = next((s for s in outage["pre_fault_status"] if s["node_id"] == observer), {})
    row.update(dict(delivered_drops=item["delivered_drops"],
                    observer_suspicions=item["observer_suspicions"],
                    positive_witnesses=item["positive_witnesses"],
                    installed_outage_advice=item["outage_applied"],
                    outage_election_timeouts=item["outage_elections"],
                    crash_election_timeouts=item["crash_elections"],
                    outage_leader_changed=outage["from"] != outage["leader_after_window"],
                    leader_crash_failover_seconds=elapsed,
                    observer_ready_before_outage=pre.get("classifier_ready"),
                    observer_class_counts_before_outage=pre.get("class_counts"),
                    training_updates=learning["local_updates"],
                    resolved_label_counts=learning["label_counts"],
                    encoder_installs=learning["encoder_installs"],
                    sampled_cpu_ms=learning["sampled_peer_cpu_ms"],
                    sampled_udp_payload_bytes=learning["sampled_udp_payload_bytes"],
                    raft_committed_prefix_length=item["committed_prefix_length"],
                    flower_completed_rounds=None))
    return row


def decision_ledger(paths):
    trials = []
    for arm, path in paths:
        trial = json.loads(path.read_text(encoding="utf8"))
        if trial["status"] != "verified":
            continue
        run = Path(trial["attempt"]["run"])
        markers = (("directional_loss", "outage", "started_utc", "post_window_utc"),
                   ("leader_crash", "crash", "started_utc", "successor_utc"))
        rows = sorted(event_rows(run), key=lambda row: row["utc"])
        phases = []
        for phase, key, begin, finish in markers:
            fault = trial["verification"][key]
            low, high = (datetime.fromisoformat(fault[name]).timestamp() for name in (begin, finish))
            during = [row for row in rows if low <= datetime.fromisoformat(row["utc"]).timestamp() <= high]
            episodes = []
            for index, suspicion in enumerate(row for row in during if row["event"] == "suspicion_started"):
                observer, target = suspicion["node_id"], suspicion["peer_id"]
                started = suspicion["started_ms"]
                later = [row["utc"] for row in during if row["event"] == "suspicion_started" and
                         row.get("node_id") == observer and row.get("peer_id") == target and
                         row["utc"] > suspicion["utc"]]
                cutoff = min(later) if later else None
                follow = [row for row in during if row.get("node_id") == observer and
                          row.get("peer_id") == target and row.get("started_ms") == started and
                          row["event"] in ("suspicion_started", "prediction", "label_resolved")]
                witness = [row for row in during if row["event"] == "witness_observed" and
                           row.get("node_id") == observer and row.get("peer_id") == target and
                           row["utc"] >= suspicion["utc"] and (cutoff is None or row["utc"] < cutoff)]
                heartbeats = [row for row in rows if row["event"] == "observation" and
                              row.get("node_id") == observer and row.get("peer_id") == target and
                              row.get("received") and row["utc"] >= suspicion["utc"] and
                              (cutoff is None or row["utc"] < cutoff)]
                elections = [row for row in during if row["event"] == "election_timeout" and
                             row.get("node_id") == observer and row["utc"] >= suspicion["utc"]]
                episodes.append(dict(id=f"{arm}-{phase}-{index+1:03}", observer=observer,
                                     target=target, local_boot_id=suspicion["boot_id"],
                                     term=suspicion["term"], started_ms=started,
                                     fault_id=fault.get("id"),
                                     decisions=[{k: row.get(k) for k in (
                                         "utc", "event", "version", "available", "classifier_ready",
                                         "counts", "prediction", "entropy", "planner", "fallback_reason",
                                         "timeout_ms", "installed_remaining_ms", "timer_applied",
                                         "advice_epoch")} for row in follow],
                                     witness_replies=[{k: row.get(k) for k in (
                                         "utc", "source", "alive", "probe_id", "age_ms", "boot")}
                                         for row in witness],
                                     first_direct_recontact_utc=heartbeats[0]["utc"] if heartbeats else None,
                                     direct_recontact_boot=heartbeats[0]["boot"] if heartbeats else None,
                                     first_election_timeout_utc=elections[0]["utc"] if elections else None,
                                     explicit_cancellation_observed=False,
                                     cancellation_logging_available=False))
            phases.append(dict(phase=phase, fault_id=fault.get("id"),
                               observed_drops=sum(row["event"] == "emulated_drop" and
                                                  row.get("fault_id") == fault.get("id") for row in during),
                               election_timeouts=sum(row["event"] == "election_timeout" for row in during),
                               episodes=episodes))
        trials.append(dict(arm=arm, run_id=run.name, phases=phases,
                           node_log_sha256={p.stem: sha256(p) for p in (run / "runs/demo").glob("node*.jsonl")}))
    output = STUDY / "pilot-decision-ledger.json"
    output.write_text(json.dumps(dict(schema=1, interpretation="observed events only; no causal estimate",
                                      trials=trials), indent=2), encoding="utf8")
    return output


def main():
    base = STUDY / "runs/development/seed-42/udp_mechanism/duration-300"
    rows = [trial_row(base / arm / "trial.json") for arm in ARMS]
    failed = []
    for path in sorted((STUDY / "runs/development/seed-42/directional/duration-300/standard").rglob("trial.json")):
        data = json.loads(path.read_text(encoding="utf8"))
        failed.append(dict(status=data["status"], error=data.get("error"),
                           trial_path=path.relative_to(STUDY).as_posix(),
                           trial_sha256=sha256(path),
                           run_id=Path(data["attempt"]["run"]).name
                           if data["attempt"]["run"] else None))
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    report = dict(schema=1, experiment_type="bounded_native_development_pilot",
                  baseline_commit=commit, peer_seed=42, application_seed=10042,
                  directional_duration_ms=300,
                  scope="single-host real UDP peers; Flower was not run in verified UDP trials",
                  methods="Direct event counts, status snapshots and committed-prefix verification; no causal estimate",
                  trials=rows, unsuccessful_flower_attempts=failed,
                  limitations=["one development seed and one duration executed",
                               "current-leader targeting causes different leader identities across arms",
                               "CPU and UDP counters include unequal learning warm-up",
                               "Flower TCP, peak memory and checkpoint recovery not measured in verified UDP trials"])
    output = STUDY / "pilot-summary.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf8")
    ledger = decision_ledger([(arm, base / arm / "trial.json") for arm in ARMS])
    print(output, "verified", sum(row["status"] == "verified" for row in rows),
          "failed Flower attempts", len(failed), "ledger", ledger)


if __name__ == "__main__":
    main()
