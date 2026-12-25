"""Message-level heartbeat and indirect observations, with separate scoring truth."""
import numpy as np

from .core.clock_network import VirtualClock, SimNetwork
from .core.types import FaultEvent, FaultType, Message, MessageType
from .ml.features import TelemetryExtractor
from .ml.self_labeler import ProtocolSelfLabeler

SCENARIOS = ("latency", "jitter", "burst", "asymmetric", "partition", "crash",
             "restart", "correlated", "churn", "topology", "isolation", "leader_partition")
WITNESSES = ("a", "b", "c")


def schedule(net, scenario, start, end):
    event = FaultEvent
    target = ("leader", "observer")
    if scenario in ("crash", "restart", "correlated"):
        nodes = ("leader", "a", "b") if scenario == "correlated" else ("leader",)
        net.add_fault(event(start, end, FaultType.NODE_CRASH, nodes))
    elif scenario in ("partition","isolation","leader_partition"):
        isolated = "leader" if scenario == "leader_partition" else "observer"
        other = "observer" if isolated == "leader" else "leader"
        for peer in (other, *WITNESSES):
            net.add_fault(event(start, end, FaultType.LINK_DROP, (peer, isolated)))
    elif scenario == "churn":
        for i, node in enumerate(WITNESSES):
            net.add_fault(event(start+i*100, end+i*100, FaultType.NODE_CRASH, (node,)))
        net.add_fault(event(start, end, FaultType.LINK_DROP, target))
    elif scenario == "topology":
        for peer in ("observer", "a"):
            net.add_fault(event(start, end, FaultType.LINK_DROP, ("leader", peer)))
    elif scenario == "asymmetric":
        net.add_fault(event(start, end, FaultType.ASYMMETRIC_LOSS, target, {"loss_ratio": .8}))
    elif scenario == "burst":
        net.add_fault(event(start, end, FaultType.LINK_DROP, target))
    elif scenario in ("latency", "jitter"):
        delay = 180 if scenario == "latency" else 40
        net.add_fault(event(start, end, FaultType.LINK_DELAY, target, {"delay_ms": delay}))
    else:
        raise ValueError(scenario)


def stream(seed, scenario, *, guarded=False, plan=None):
    clock = VirtualClock()
    net = SimNetwork(clock, seed)
    latest, reports = {}, {}
    for peer in ("observer", *WITNESSES):
        net.register(peer, lambda msg, p=peer: receive(msg, p, clock, latest, reports))
    net.register("leader", lambda msg: None)
    probe = plan(net) if plan else None
    start = 4000
    duration = 12100 if scenario == "crash" else 650 if scenario == "restart" else 500
    if scenario in ("isolation","leader_partition"):
        duration = 2400
    if scenario == "extended_partition":
        schedule(net, "leader_partition", start, start+5000)
    for at in (() if plan or scenario == "extended_partition" else range(start, 15000, 3000)):
        schedule(net, scenario, at, at + duration)
        if scenario == "crash":
            break
    extractor = TelemetryExtractor()
    labeler = ProtocolSelfLabeler(3000, require_confirmation=True) if guarded else ProtocolSelfLabeler()
    samples = []
    for now in range(0, 16000, 100):
        clock.advance_to(now)
        if scenario == "jitter":
            net.set_link("leader", "observer", 65 if now >= start else 10, 45 if now >= start else 0)
        if scenario == "topology":
            net.set_link("leader", "observer", 45 if (now//3000)%2 else 10)
        for peer in ("observer", *WITNESSES):
            net.send(Message("leader", peer, 1, MessageType.HEARTBEAT, net.boot_ids["leader"]))
        clock.advance_to(now+55)
        probe_if_needed(probe, latest, now)
        reports.clear()
        for peer in WITNESSES:
            net.send(Message(peer, "observer", 1, MessageType.WITNESS_RESP,
                             payload={"seen": latest.get(peer)}))
        clock.advance_to(now+90)
        new_gap = not samples or samples[-1]["received"]
        sample = observe(now, latest, reports, extractor, labeler, new_gap)
        record_probe(sample, probe, latest, now)
        sample["down"] = "leader" in net.crashed
        samples.append(sample)
    return samples, labeler.resolved, len(labeler.pending_suspicions)


def record_probe(sample, probe, latest, now):
    if probe:
        sample["confirmed"] = probe.confirmed == now
        sample["alternate_boot"] = probe.boot_id
        sample["direct_boot"] = latest.get("observer", (-1, None))[1]


def probe_if_needed(probe, latest, now):
    if probe is None:
        return
    if latest.get("observer", (-1000,))[0] <= now-10:
        probe.request(now)
    else:
        probe.reset_gap()


def receive(msg, peer, clock, latest, reports):
    if msg.msg_type == MessageType.HEARTBEAT:
        latest[peer] = (clock.now_ms, msg.boot_id)
    else:
        reports[msg.sender_id] = msg.payload["seen"]


def observe(now, latest, reports, extractor, labeler, new_gap):
    seen, boot = latest.get("observer", (-1000, 0))
    received = seen > now - 10
    alive = sum(bool(value and value[0] >= now-45) for value in reports.values())
    vector = extractor.observe("leader", now+90, received=received, witnesses_alive=alive,
                               witnesses_queried=3)
    labeler.expire(now+90)
    if received:
        labeler.observe_direct(now+90, "leader", boot, 0)
    else:
        if new_gap:
            labeler.suspect(now+90, "leader", vector, boot, expected_witnesses=3)
        for peer, value in reports.items():
            fresh = bool(value and value[0] >= now-45)
            labeler.observe_witness(now+90, "leader", peer, True, fresh,
                                    value[1] if fresh else None)
    return dict(time=now+90, seen=seen, replies=len(reports), alive=alive, received=received, vector=vector)
