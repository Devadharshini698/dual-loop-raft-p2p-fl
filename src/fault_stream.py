"""Message-level heartbeat and indirect observations, with separate scoring truth."""
from types import MappingProxyType

from .core.clock_network import VirtualClock, SimNetwork
from .core.types import FaultEvent, FaultType, Message, MessageType
from .ml.features import TelemetryExtractor
from .ml.self_labeler import FailureLabel, ProtocolSelfLabeler
from .ml.self_labeler_v2 import ProtocolSelfLabelerV2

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


def stream(seed, scenario, *, guarded=False, plan=None, end_ms=16000, audit=None,
           label_options=None, label_policy="legacy"):
    """Return visible frames, resolved evidence, pending count and a separate scoring ledger."""
    clock = VirtualClock()
    net = SimNetwork(clock, seed)
    evidence = PulseEvidence(net)
    latest, reports = evidence.latest, evidence.reports
    probe = plan(net) if plan else None
    setup(net, scenario, plan)
    start = 4000
    extractor = TelemetryExtractor()
    if label_policy not in ("legacy", "delayed-evidence-v2"):
        raise ValueError("unknown label policy")
    kind = ProtocolSelfLabeler if label_policy == "legacy" else ProtocolSelfLabelerV2
    labeler = kind(3000 if guarded else 2000, require_confirmation=guarded,
                   **(label_options or {}))
    samples, truth = [], []
    last_direct = None
    for now in range(0, end_ms, 100):
        clock.advance_to(now)
        truth.append(scoring_state(net, now))
        if scenario == "jitter":
            net.set_link("leader", "observer", 65 if now >= start else 10, 45 if now >= start else 0)
        if scenario == "topology":
            net.set_link("leader", "observer", 45 if (now//3000)%2 else 10)
        evidence.heartbeat(now)
        clock.advance_to(now+55)
        probe_if_needed(probe, latest, now)
        evidence.request(now)
        clock.advance_to(now+90)
        new_gap = not samples or samples[-1]["received"]
        sample = observe(now, latest, reports, extractor, labeler, new_gap, last_direct)
        if sample["received"]:
            last_direct = sample["seen"]
        record_probe(sample, probe, latest, now)
        sample["vector"].setflags(write=False)
        samples.append(MappingProxyType(sample))
    if audit is not None:
        audit.update(network=net, pending=tuple(labeler.pending_suspicions.values()))
    return samples, labeler.resolved, len(labeler.pending_suspicions), tuple(truth)


def setup(net, scenario, plan):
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


def scoring_state(net, now):
    """Scoring only. Evaluate the injected condition at the heartbeat send instant."""
    if "leader" in net.crashed:
        return FailureLabel.CRASH
    for fault in net.active_faults(now):
        if not {"leader", "observer"} <= set(fault.target_nodes):
            continue
        if fault.fault_type == FaultType.LINK_DROP or (
                fault.fault_type == FaultType.ASYMMETRIC_LOSS
                and fault.target_nodes[:2] == ("leader", "observer")
                and fault.params.get("loss_ratio", 1.) > 0):
            return FailureLabel.LINK_FAILURE

    return FailureLabel.HEALTHY_SLOW


def record_probe(sample, probe, latest, now):
    if probe:
        sample["confirmed"] = probe.confirmed == now
        sample["alternate_boot"] = probe.boot_id
        sample["direct_boot"] = latest.get("observer", (-1, None))[1]


def probe_if_needed(probe, latest, now):
    if probe is None:
        return
    if latest.get("observer", (-1000, 0, -1))[2] != now:
        probe.request(now)
    else:
        probe.reset_gap()


class PulseEvidence:
    """Track only the newest delivered heartbeat and correlated replies for this pulse."""
    def __init__(self, net):
        self.net = net
        self.latest, self.reports = {}, {}
        self.pulse = None
        for peer in ("observer", *WITNESSES):
            net.register(peer, self.receive)
        net.register("leader", lambda msg: None)

    def heartbeat(self, now):
        for peer in ("observer", *WITNESSES):
            self.net.send(Message("leader", peer, 1, MessageType.HEARTBEAT,
                                  self.net.boot_ids["leader"], payload={"pulse": now}))

    def request(self, now):
        self.reports.clear()
        self.pulse = now
        for peer in WITNESSES:
            self.net.send(Message("observer", peer, 1, MessageType.WITNESS_REQ,
                                  payload={"pulse": now, "target": "leader"}))

    def receive(self, msg):
        pulse = msg.payload.get("pulse")
        peer = msg.receiver_id
        now = self.net.clock.now_ms
        if msg.msg_type == MessageType.HEARTBEAT:
            previous = self.latest.get(peer, (-1, -1, -1))
            if (msg.sender_id == "leader" and type(pulse) is int and 0 <= pulse <= now
                    and (msg.boot_id, pulse) > previous[1:]):
                self.latest[peer] = (now, msg.boot_id, pulse)
        elif msg.msg_type == MessageType.WITNESS_REQ and msg.sender_id == "observer":
            if msg.payload.get("target") != "leader" or peer not in WITNESSES or pulse != self.pulse:
                return
            payload = {**msg.payload, "seen": self.latest.get(peer)}
            self.net.send(Message(peer, "observer", 1, MessageType.WITNESS_RESP,
                                  self.net.boot_ids[peer], payload=payload))
        elif (msg.msg_type == MessageType.WITNESS_RESP and type(pulse) is int and peer == "observer"
              and msg.sender_id in WITNESSES and msg.payload.get("target") == "leader"
              and pulse == self.pulse and now <= pulse+90):
            value = msg.payload.get("seen")
            if value is None or (isinstance(value, tuple) and len(value) == 3
                                 and all(isinstance(v, (int, float)) for v in value)
                                 and value[2] <= value[0] <= now and value[2] <= pulse):
                self.reports.setdefault(msg.sender_id, value)


def observe(now, latest, reports, extractor, labeler, new_gap, last_direct):
    seen, boot, pulse = latest.get("observer", (-1000, 0, -1))
    received = pulse == now
    alive = sum(bool(value and value[2] == now) for value in reports.values())
    vector = extractor.observe("leader", now+90, received=received, witnesses_alive=alive,
                               witnesses_queried=3)
    if received:
        interval = seen - last_direct if last_direct is not None else None
        jitter = abs(interval - 100) if interval is not None else 0
        # A late heartbeat can arrive before the next sampling deadline.
        if new_gap and interval is not None and 110 <= interval <= 150:
            labeler.suspect(now+90, "leader", vector, boot)
        labeler.observe_direct(now+90, "leader", boot, 0, heartbeat_delay_ms=interval,
                               jitter_ms=jitter)
    else:
        if new_gap:
            labeler.suspect(now+90, "leader", vector, boot, expected_witnesses=3)
        pending = labeler.pending_suspicions.get("leader")
        if pending is not None:
            pending.witnesses.clear()
        for peer, value in reports.items():
            fresh = bool(value and value[2] == now)
            labeler.observe_witness(now+90, "leader", peer, True, fresh,
                                    value[1] if fresh else None, defer=True,
                                    age_ms=now+90-value[0] if fresh else 0.)
        labeler.resolve_witnesses(now+90, "leader")
    labeler.expire(now+90)
    return dict(time=now+90, sent_at=now, seen=seen, direct_boot=boot, pulse=pulse,
                replies=len(reports), alive=alive, received=received, vector=vector,
                witness_reports=tuple(sorted(reports.items())))
