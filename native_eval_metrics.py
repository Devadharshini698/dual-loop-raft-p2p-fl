"""Read measured native process events; never infer a policy benefit from a timer proposal."""
import json
from collections import Counter
from datetime import datetime

from run_matched_policy_pilot import event_rows


def stamp(value):
    return datetime.fromisoformat(value).timestamp()


def elapsed(start, end):
    return round(stamp(end) - stamp(start), 6) if end else None


def marker_for(run, scenario):
    name = "directional-fault.json" if scenario == "directional" else "between-round-fault.json"
    return json.loads((run / name).read_text(encoding="utf8"))


def warmup(run):
    path = run / "runs/demo/fault-events.jsonl"
    if not path.exists():
        return None
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
    finished = [r for r in rows if r["event"] == "learning_experiment_finished"]
    restarts = [r for r in rows if r["event"] == "process_restarted"]
    return dict(duration_ms=finished[-1]["monotonic_ms"] if finished else None,
                explicit_restarts=len(restarts),
                final_follower_restart=len(restarts) == 21)


def manifest_observation(run, rows, start):
    state = json.loads(next((run / "state").glob("node*.json")).read_text(encoding="utf8"))
    indices = [i for i, (_, value) in enumerate(state["log"])
               if isinstance(value, dict) and value.get("session") == "resume"
               and value.get("round") == 2 and value.get("type") == "flower_round"]
    if len(indices) != 1:
        return None
    observed = [r["utc"] for r in rows if r["event"] == "status"
                and r.get("commit_index", -1) >= indices[0] and stamp(r["utc"]) >= stamp(start)]
    return min(observed) if observed else None


def sampled_resources(rows):
    streams = {}
    for row in rows:
        if row["event"] == "status":
            streams[row["stream_id"]] = row
    traffic = Counter()
    for row in streams.values():
        traffic.update(row.get("udp_sent_payload_bytes", {}))
    return dict(peer_cpu_ms=sum(r.get("process_cpu_ms", 0) for r in streams.values()),
                udp_payload_bytes=dict(traffic), udp_payload_total=sum(traffic.values()),
                flower_tcp_bytes=None, peak_memory_bytes=None,
                measurement="last sampled cumulative counter per process incarnation")


def decision_metrics(rows, marker, scenario):
    end = marker["post_window_utc"] if scenario == "directional" else marker["successor_utc"]
    window = [r for r in rows if stamp(marker["started_utc"]) <= stamp(r["utc"]) <= stamp(end)]
    observer = marker.get("to")
    predictions = [r for r in window if r["event"] == "prediction"]
    candidates = [r for r in predictions if r.get("node_id") == observer] if observer else predictions
    reasons = Counter(r.get("fallback_reason") or "none" for r in candidates)
    return dict(predictions=len(candidates), ready=sum(r.get("classifier_ready", False) for r in candidates),
                fresh=sum(r.get("model_fresh") is True for r in candidates),
                eligible=sum(r.get("planner") == "likely_link" and not r.get("fallback_reason")
                             for r in candidates),
                proposed=sum(r.get("planner") == "likely_link" for r in candidates),
                installed=sum(r.get("timer_applied", False) for r in candidates),
                positive_witnesses=sum(r["event"] == "witness_observed" and r.get("alive")
                                       and (not observer or r.get("node_id") == observer) for r in window),
                fallback_reasons=dict(reasons),
                election_timeouts=sum(r["event"] == "election_timeout" for r in window),
                leader_elections=sum(r["event"] == "leader_elected" for r in window))


def analyze(run, scenario, verification):
    marker = marker_for(run, scenario)
    rows = list(event_rows(run))
    start = marker["started_utc"]
    pre = marker["pre_fault_status"]
    observer = marker.get("to") if scenario == "directional" else marker["old_leader"]
    selected = next((r for r in pre if r["node_id"] == observer), None)
    observed = manifest_observation(run, rows, start)
    fault = dict(started_utc=start, observer=observer, pre_fault_status=selected,
                 pre_fault_ready_peers=sum(r.get("classifier_ready", False) for r in pre),
                 pre_fault_fresh_peers=sum(r.get("model_fresh", False) for r in pre),
                 first_sampled_manifest_utc=observed,
                 fault_to_sampled_manifest_upper_s=elapsed(start, observed),
                 flower_completion_upper_s=round((run / "resume-second.log").stat().st_mtime -
                                                 stamp(start), 6),
                 **decision_metrics(rows, marker, scenario))
    if scenario == "directional":
        fault.update(delivered_drops=verification["decision"]["delivered_drops"],
                     live_leader_handover=marker["from"] != marker["leader_after_window"],
                     fault_to_successor_s=None, original_leader=marker["from"])
    else:
        fault.update(delivered_drops=None, live_leader_handover=None,
                     fault_to_successor_s=elapsed(start, marker["successor_utc"]),
                     original_leader=marker["old_leader"], successor=marker["new_leader"])
    return dict(fault=fault, warmup=warmup(run), resources=sampled_resources(rows),
                labels=verification["class_counts"], training_labels=verification["training_labels"],
                encoder_installs=verification["encoder_installs"], model=verification["model"])
