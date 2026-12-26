"""Paired virtual-time recovery trials with real simulated votes and FedAvg."""
from .recovery_trace import Trace, CountedNetwork, witness_budget

import numpy as np

from .core.clock_network import VirtualClock
from .core.raft_node import RaftNode, Role
from .core.streams import generator, stream_seed
from .core.types import FaultEvent, FaultType, MessageType, Message
from .fl.p2p_fl_task import P2PFLTask, make_non_iid_shards
from .fl.planner_gate import ProvisionalLeaderGate, SafeRaftPlanner
from .fl.recovery import begin_recovery
from .fl.update_receipts import ReplicatedUpdates
from .ml.features import TelemetryExtractor
from .recovery_training import fit_recovery_classifier, observed_examples


POLICIES = ("current_gate", "fixed_buffer", "work_aware")
CLASSIFIER_POLICIES = (*POLICIES, "witness_history")


class RecoveryTrial:
    def __init__(self, trace, policy, model=None):
        if policy not in CLASSIFIER_POLICIES or trace.fault not in ("crash", "link"):
            raise ValueError("unknown replay policy or fault")
        self.trace, self.policy = trace, policy
        self.clock = VirtualClock()
        self.net = CountedNetwork(self.clock, trace.seed)
        ids = [str(i) for i in range(5)]
        links = generator(trace.seed, "link_profiles")
        for source in ids:
            for target in ids:
                if source != target:
                    self.net.set_link(source, target, trace.hop_ms + int(links.integers(-2, 8)))
        self.nodes = {i: RaftNode(i, [p for p in ids if p != i], self.clock, self.net,
                                  generator(trace.seed, "election", i),
                                  heartbeat_interval_ms=40) for i in ids}
        self.sessions = {i: ReplicatedUpdates(n, self.fresh_task()) for i, n in self.nodes.items()}
        for node in self.nodes.values():
            node.start()
        self.clock.advance_to(1500)
        self.original = next(n for n in self.nodes.values() if n.role is Role.LEADER)
        self.observer = next(n for n in self.nodes.values() if n is not self.original)
        self.model = model
        self.telemetry = TelemetryExtractor(heartbeat_interval_ms=40)
        self.samples = []
        self.probe_at = None
        self.replies = {}
        self.witness_rtt = None
        self.last_direct = None
        self.last_boot = None
        self.net.receivers[self.observer.node_id] = self.observe
        self.register_updates()
        self.gate = ProvisionalLeaderGate(SafeRaftPlanner(40, 2*trace.hop_ms, 2, stream_seed(trace.seed, "planner")))
        client_task = self.fresh_task()
        self.batch = [client_task.receipts.prepare(c) for c in client_task.clients]
        for item in self.batch:
            client_task.receipts.apply(item)
        self.expected_model = client_task.receipts.version
        self.buffered = False
        self.finished = None
        self.duplicates_applied = None
        self.accepted_retries = 0
        self.handovers = set()

    def fresh_task(self):
        clients, test = make_non_iid_shards(num_peers=4, samples_per_peer=12, seed=stream_seed(self.trace.seed, "workload"))
        return P2PFLTask(clients, test)

    def observe(self, message):
        term = self.observer.current_term
        self.observer.receive(message)
        now = self.clock.now_ms
        target = self.original.node_id
        if message.term >= term and message.sender_id == target and message.msg_type in (MessageType.HEARTBEAT, MessageType.MODEL_SYNC):
            self.last_direct, self.last_boot = now, message.boot_id
            self.telemetry.observe(target, now)
            if hasattr(self, "labeler"):
                self.labeler.observe_direct(now, target, message.boot_id, message.log_index)
        if (message.msg_type is MessageType.WITNESS_RESP and self.probe_at is not None
                and message.payload.get("target") == target
                and message.payload.get("probe_id") == self.current_probe
                and message.sender_id in self.observer.probes.replies.get(target, {})
                and message.sender_id not in self.replies):
            self.replies[message.sender_id] = self.observer.probes.replies[target][message.sender_id]
            if now - self.probe_at <= 45:
                self.samples.append(now - self.probe_at)

    def probe(self):
        self.replies.clear()
        self.probe_at = self.clock.now_ms
        self.observer.query_witnesses(self.original.node_id)
        self.current_probe = self.observer.probes.number

    def preflight(self):
        for when in (1500, 1545, 1590):
            self.clock.advance_to(when)
            self.probe()
            self.clock.advance_to(when + 45)
            self.samples.extend([45.0] * (3 - len(self.replies)))
        self.witness_rtt = float(np.percentile(self.samples, 90))

    def decision_features(self):
        target = self.original.node_id
        cutoff = self.last_direct
        return self.telemetry.observe(
            target, self.clock.now_ms, received=False,
            witnesses_alive=sum(heard > cutoff for heard in self.replies.values()),
            witnesses_queried=3,
        )

    def training_vectors(self):
        return [self.features]

    def interrupt(self):
        # First receipt committed before the interruption, but its client missed the ACK.
        session = self.sessions[self.original.node_id]
        session.submit(self.batch[0])
        self.preflight()
        self.clock.advance_to(1640)
        session.sync()
        if session.book.applied_count != 1:
            raise RuntimeError("missing pre-interruption committed receipt")
        self.start = self.clock.now_ms
        self.net.elections = set()
        self.net.probes = 0
        self.record_start = len(self.net.records)
        self.net.election_times.clear()
        end = self.start + self.trace.outage_ms
        peers = (self.original.node_id, self.observer.node_id)
        if self.trace.fault == "crash":
            event = FaultEvent(self.start, self.start + 5000, FaultType.NODE_CRASH, peers[:1])
        else:
            event = FaultEvent(self.start, end, FaultType.LINK_DROP, peers)
        self.net.add_fault(event)
        self.fault_end = event.end_time
        self.detect_silence()
        self.ready_at = self.clock.now_ms + self.trace.training_ms
        self.decide()

    def detect_silence(self):
        # The timer is anchored to the last delivered heartbeat, never to fault onset.
        interval = self.observer.heartbeat_interval_ms
        while self.clock.now_ms - self.last_direct < 2 * interval:
            self.clock.advance_to(self.last_direct + 2 * interval)
        self.suspected_at = self.clock.now_ms
        self.probe()
        self.clock.advance_to(self.suspected_at + 20)

    def decide(self):
        self.features = self.decision_features()
        if self.model is None:
            raise ValueError("a trained classifier is required for recovery decisions")
        probs = self.model.predict_proba(self.features)
        entropy = self.model.predictive_entropy(probs)
        self.diagnostics = dict(entropy=entropy, link_probability=float(probs[0]),
                                crash_probability=float(probs[1]),
                                witness_replies=len(self.replies))
        self.predicted = ("link", "crash", "healthy_slow")[int(np.argmax(probs))]
        self.initial_prediction = self.predicted
        budget = witness_budget(self.policy, self.trace, self.witness_rtt)
        decision = begin_recovery(self.observer, self.gate, probs, getattr(self.model, "is_ready", False),
                                  entropy, budget, evidence=bool(self.fresh_witnesses()))
        self.mode = decision.mode
        self.diagnostics["fallback_reason"] = decision.fallback_reason
        self.wait = decision.witness_wait_ms
        if budget is not None and decision.mode != "fallback":
            self.gate.state.activate(self.observer.current_term)

    def fresh_witnesses(self):
        return self.observer.probes.fresh(self.original.node_id, self.last_direct, self.last_boot)

    def register_updates(self):
        for node in self.nodes.values():
            receive = self.net.receivers[node.node_id]
            self.net.receivers[node.node_id] = self.receive_updates(receive)

    def receive_updates(self, receive):
        def accept(message):
            if message.payload.get("study_kind") == "client_batch":
                self.deliver(message.receiver_id, message.term, message.payload["batch"])
            else:
                receive(message)
        return accept

    def deliver(self, target, term, batch):
        node = self.nodes[target]
        if node.role is not Role.LEADER or node.current_term != term:
            return
        session = self.sessions[target]
        for update in batch:
            status = session.submit(update)
            self.accepted_retries += int(status in ("closed", "duplicate"))

    def dispatch(self):
        target = self.observer.leader_id
        state = self.gate.state
        # Buffer on local evidence. The transport alone decides whether a send arrives.
        if not target or (target == self.original.node_id and self.clock.now_ms - self.last_direct >= 80):
            if state.active and not self.buffered:
                for item in self.batch:
                    state.buffer_update(item["client"], item, state.term)
                self.buffered = True
            return
        term = self.observer.current_term
        queued = state.handover(term) if self.buffered and state.active else []
        batch = [item for _, item in queued] or self.batch
        self.net.send(Message(self.observer.node_id, target, term, MessageType.MODEL_SYNC,
                              payload={"study_kind": "client_batch", "batch": batch}))

    def inspect(self):
        for i, node in self.nodes.items():
            if node.role is not Role.LEADER or i in self.net.crashed:
                continue
            if self.trace.fault == "link" and i != self.original.node_id and self.clock.now_ms < self.fault_end:
                self.handovers.add(node.current_term)
            session = self.sessions[i]
            session.sync()
            if self.finished is None and session.book.round_id == 2:
                if session.book.version != self.expected_model:
                    raise AssertionError("recovered model differs from uninterrupted FedAvg")
                self.duplicates_applied = session.book.applied_count - len(self.batch)
                self.finished = self.clock.now_ms - self.start

    def run(self):
        self.interrupt()
        first = self.clock.now_ms
        for offset in range(0, 1561, 5):
            if first + offset > self.start + 1560:
                break
            self.clock.advance_to(first + offset)
            self.inspect()
            if self.finished is None and self.clock.now_ms >= self.ready_at and offset % 20 == 0:
                self.dispatch()
        self.clock.advance_to(self.start + 1560)
        self.inspect()
        return dict(policy=self.policy, seed=self.trace.seed, fault=self.trace.fault,
                    schedule="fixed_initial_leader", fault_target=self.original.node_id,
                    outage_ms=self.fault_end-self.start, network=self.net.accounting(self.record_start),
                    initial_prediction=self.initial_prediction if hasattr(self, "initial_prediction") else self.predicted,
                    election_starts=len(self.net.elections),
                    elections_during_fault=sum(t < self.fault_end for t in self.net.election_times.values()),
                    training_ms=self.trace.training_ms, ready_ms=self.ready_at-self.start,
                    suspicion_ms=self.suspected_at-self.start, witness_wait_ms=self.wait,
                    completion_ms=self.finished, spurious_handovers=len(self.handovers),
                    probes=self.net.probes, duplicate_updates_applied=self.duplicates_applied,
                    known_retries_rejected=self.accepted_retries,
                    prediction=self.predicted, decision=self.mode,
                    witness_history_ms=self.witness_rtt, **self.diagnostics)
