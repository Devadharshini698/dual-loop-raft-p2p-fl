"""Paired virtual-time recovery trials with real simulated votes and FedAvg."""
from .recovery_trace import Trace, CountedNetwork

import numpy as np

from .core.clock_network import VirtualClock
from .core.raft_node import RaftNode, Role
from .core.types import FaultEvent, FaultType, MessageType
from .fl.p2p_fl_task import P2PFLTask, make_non_iid_shards
from .fl.planner_gate import ProvisionalLeaderGate, SafeRaftPlanner, WitnessBudget
from .fl.recovery import begin_recovery
from .fl.update_receipts import ReplicatedUpdates
from .ml.features import TelemetryExtractor
from .ml.fast_loop import SplitFailureClassifier


POLICIES = ("current_gate", "fixed_buffer", "work_aware")
CLASSIFIER_POLICIES = (*POLICIES, "witness_history")


class RecoveryTrial:
    def __init__(self, trace, policy, model=None):
        if policy not in CLASSIFIER_POLICIES or trace.fault not in ("crash", "link"):
            raise ValueError("unknown replay policy or fault")
        self.trace, self.policy = trace, policy
        self.clock = VirtualClock()
        self.net = CountedNetwork(self.clock, trace.seed)
        self.net.default_link.mean_ms = trace.hop_ms
        ids = [str(i) for i in range(5)]
        links = np.random.default_rng(trace.seed)
        for source in ids:
            for target in ids:
                if source != target:
                    self.net.set_link(source, target, trace.hop_ms + int(links.integers(-2, 8)))
        self.nodes = {i: RaftNode(i, [p for p in ids if p != i], self.clock, self.net,
                                  np.random.default_rng(trace.seed * 10 + int(i)),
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
        if model is not None:
            self.net.receivers[self.observer.node_id] = self.observe
        self.gate = ProvisionalLeaderGate(SafeRaftPlanner(40, 2*trace.hop_ms, 2, trace.seed))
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
        clients, test = make_non_iid_shards(num_peers=4, samples_per_peer=12, seed=self.trace.seed)
        return P2PFLTask(clients, test)

    def observe(self, message):
        self.observer.receive(message)
        now = self.clock.now_ms
        target = self.original.node_id
        if message.sender_id == target and message.msg_type is MessageType.HEARTBEAT:
            self.telemetry.observe(target, now)
        if (message.msg_type is MessageType.WITNESS_RESP and self.probe_at is not None
                and message.payload.get("target") == target):
            self.replies[message.sender_id] = message.payload["last_heard"]
            self.samples.append(now - self.probe_at)

    def probe(self):
        self.replies.clear()
        self.probe_at = self.clock.now_ms
        self.observer.query_witnesses(self.original.node_id)

    def preflight(self):
        for when in (1500, 1545, 1590):
            self.clock.advance_to(when)
            self.probe()
            self.clock.advance_to(when + 45)
            self.samples.extend([45.0] * (3 - len(self.replies)))
        self.witness_rtt = float(np.percentile(self.samples, 90))

    def decision_features(self):
        target = self.original.node_id
        cutoff = self.start
        return self.telemetry.observe(
            target, self.clock.now_ms, received=False,
            witnesses_alive=sum(heard >= cutoff for heard in self.replies.values()),
            witnesses_queried=3,
        )

    def training_vectors(self):
        return [self.features]

    def interrupt(self):
        # First receipt committed before the interruption, but its client missed the ACK.
        session = self.sessions[self.original.node_id]
        session.submit(self.batch[0])
        if self.model is not None:
            self.preflight()
        self.clock.advance_to(1640)
        session.sync()
        if session.book.applied_count != 1:
            raise RuntimeError("missing pre-interruption committed receipt")
        self.start = self.clock.now_ms
        self.net.elections = set()
        end = self.start + self.trace.outage_ms
        peers = (self.original.node_id, self.observer.node_id)
        if self.trace.fault == "crash":
            event = FaultEvent(self.start, self.start + 5000, FaultType.NODE_CRASH, peers[:1])
        else:
            event = FaultEvent(self.start, end, FaultType.LINK_DROP, peers)
        self.net.add_fault(event)
        if self.model is not None:
            self.clock.advance_to(self.start + 40)
            self.probe()
        self.clock.advance_to(self.start + 60)
        self.ready_at = self.clock.now_ms + self.trace.training_ms
        self.decide()

    def decide(self):
        probs = np.array([.85, .10, .05] if self.trace.likely_link else [.10, .85, .05])
        entropy = .47
        if self.model is not None:
            self.features = self.decision_features()
            probs = self.model.predict_proba(self.features)
            entropy = self.model.predictive_entropy(probs)
        self.diagnostics = dict(entropy=entropy, link_probability=float(probs[0]),
                                crash_probability=float(probs[1]),
                                witness_replies=len(self.replies) if self.model is not None else None)
        self.predicted = ("link", "crash", "healthy_slow")[int(np.argmax(probs))]
        budget = None
        if self.policy != "current_gate":
            estimate = self.trace.remaining_estimate_ms if self.policy != "fixed_buffer" else None
            history = self.witness_rtt if self.policy == "witness_history" else None
            budget = WitnessBudget(estimate, witness_rtt_ms=history)
        decision = begin_recovery(self.observer, self.gate, probs, True, entropy, budget)
        self.mode = decision.mode
        self.diagnostics["fallback_reason"] = decision.fallback_reason
        self.wait = decision.witness_wait_ms
        if budget is not None:
            self.gate.state.activate(self.observer.current_term)

    def reachable(self, target):
        if not target or target in self.net.crashed:
            return False
        edge = {self.observer.node_id, target}
        return not any(f.fault_type is FaultType.LINK_DROP and edge == set(f.target_nodes)
                       for f in self.net.active_faults())

    def deliver(self, target, term, batch):
        node = self.nodes[target]
        if not self.reachable(target) or node.role is not Role.LEADER or node.current_term != term:
            return
        session = self.sessions[target]
        for update in batch:
            status = session.submit(update)
            self.accepted_retries += int(status in ("closed", "duplicate"))

    def dispatch(self):
        target = self.observer.leader_id
        state = self.gate.state
        if not self.reachable(target):
            if state.active and not self.buffered:
                for item in self.batch:
                    state.buffer_update(item["client"], item, state.term)
                self.buffered = True
            return
        term = self.observer.current_term
        queued = state.handover(term) if self.buffered and state.active else []
        batch = [item for _, item in queued] or self.batch
        self.clock.call_later(self.trace.hop_ms, lambda: self.deliver(target, term, batch))

    def inspect(self):
        for i, node in self.nodes.items():
            if node.role is not Role.LEADER or i in self.net.crashed:
                continue
            if self.trace.fault == "link" and i != self.original.node_id:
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
        for elapsed in range(60, 1561, 5):
            self.clock.advance_to(self.start + elapsed)
            self.inspect()
            if self.finished is None and self.clock.now_ms >= self.ready_at and elapsed % 20 == 0:
                self.dispatch()
        return dict(policy=self.policy, seed=self.trace.seed, fault=self.trace.fault,
                    election_starts=len(self.net.elections),
                    training_ms=self.trace.training_ms, witness_wait_ms=self.wait,
                    completion_ms=self.finished, spurious_handovers=len(self.handovers),
                    probes=self.net.probes, duplicate_updates_applied=self.duplicates_applied,
                    known_retries_rejected=self.accepted_retries,
                    prediction=self.predicted, decision=self.mode,
                    witness_history_ms=self.witness_rtt, **self.diagnostics)


def fit_recovery_classifier(trial_type=RecoveryTrial):
    """Fit on simulator fault labels from a seed range reserved for training."""
    model = SplitFailureClassifier(seed=17, default_lr=.1)
    examples = []
    for seed in range(24):
        for label, fault in enumerate(("link", "crash")):
            trial = trial_type(Trace.generate(seed, fault, False), "current_gate", model)
            trial.interrupt()
            examples.extend((vector, label) for vector in trial.training_vectors())
    for _ in range(30):
        for features, label in examples:
            model.partial_fit(features, label, 1.0)
    return model
