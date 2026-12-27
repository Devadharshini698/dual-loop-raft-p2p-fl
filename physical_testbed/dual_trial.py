"""Run real process interruptions and bounded directed UDP outages."""
import json
import time

from .store import EvidenceLogger, replace_file


def exercise(run, nodes, cycles, launch, stop, status, wait_for, *, final_restart="versioned"):
    log = EvidenceLogger(run / "runs/demo/fault-events.jsonl", "demo", "controller")
    start = time.monotonic()

    def record(event, **fields):
        log.write(event, (time.monotonic() - start) * 1000, **fields)

    def agreed():
        if any(n["process"].poll() is not None for n in nodes):
            raise RuntimeError("peer exited outside a scheduled interruption")
        views = status()
        if len(views) != len(nodes):
            return None
        leaders = [v for v in views if v["role"] == "LEADER"]
        if len(leaders) != 1:
            return None
        leader = leaders[0]
        if all(v["leader_id"] == leader["node_id"] and v["term"] == leader["term"]
               and v["model_version"] == leader["model_version"] for v in views):
            return leader

    for i in range(cycles):
        leader = wait_for(agreed, 'no common leadership and encoder', timeout=12)
        source = leader["node_id"]
        peers = [n for n in nodes if n["node_id"] != source]
        if i % 3 == 2:
            victim = (next(n for n in nodes if n["node_id"] == source)
                      if i % 9 == 8 else peers[i % len(peers)])
            restart(victim, i, launch, stop, status, wait_for, record)
        else:
            # Keep a majority that can still exchange direct heartbeats.
            targets = [peers[(i + j) % len(peers)]["node_id"] for j in range(2)]
            outage(run, source, targets, record, i)
        time.sleep(.6)
    leader = wait_for(agreed, "cluster did not converge", timeout=15)
    if final_restart == "always" or leader["model_version"] != "initial":
        follower = next(n for n in nodes if n["node_id"] != leader["node_id"])
        restart(follower, cycles, launch, stop, status, wait_for, record)
    wait_for(agreed, "cluster did not converge after restart", timeout=15)
    time.sleep(.8)
    record("learning_experiment_finished", cycles=cycles, peers=status())


def outage(run, source, targets, record, cycle):
    temporary = run / "outage.tmp"
    start = time.monotonic_ns()
    event = {"id": f"learning-{cycle}", "start": start,
             "end": start + 260_000_000, "from": source, "to": targets}
    temporary.write_text(json.dumps(event))
    replace_file(temporary, run / "outage.json")
    record("outage_started", **event)
    time.sleep(.26)
    record("outage_ended", **event)


def finish_udp_trial(run, status, wait_for):
    """Quiesce new reports while existing Raft traffic delivers the committed prefix."""
    (run / "drain-learning").touch()
    def drained():
        views = status()
        if len(views) != 5 or not all(v["learning_draining"] and v["learning_available"] for v in views):
            return False
        return (len({v["committed_checksum"] for v in views}) == 1
                and len({v["model_version"] for v in views}) == 1
                and all(v["commit_index"] == v["log_length"] - 1 for v in views))
    wait_for(drained, "peers did not drain their committed log", timeout=15)


def restart(victim, index, launch, stop, status, wait_for, record):
    peer = victim["node_id"]
    before = next(s for s in status() if s["node_id"] == peer)
    stop(victim)
    record("process_killed", peer=peer, boot=before["boot_id"], term=before["term"])
    if before["role"] == "LEADER":
        successor = wait_for(lambda: next((s for s in status()
            if s["node_id"] != peer and s["role"] == "LEADER" and s["term"] > before["term"]), None),
            "no replacement leader", timeout=10)
        record("successor_observed", peer=successor["node_id"], term=successor["term"])
    else:
        time.sleep(.35)
    launch(victim, f"-learn-{index}")
    updated = wait_for(lambda: next((s for s in status()
        if s["node_id"] == peer and s["boot_id"] > before["boot_id"]), None),
        "peer did not restart", timeout=10)
    record("process_restarted", peer=peer, boot=updated["boot_id"],
           version=updated["model_version"], updates=updated["local_updates"])
