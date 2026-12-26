"""Matched learning budgets and observed Raft recovery events."""
from dataclasses import asdict
from hashlib import sha256
import numpy as np

from .evaluation import macro_f1, predict
from .evaluation_protocol import derive_protocol_dataset
from .ml.fast_loop import FastLoopNodeEngine, SplitFailureClassifier
from .ml.slow_loop import EncoderReport, SlowFederatedAggregator
from .recovery_replay import RecoveryTrial, Trace, fit_recovery_classifier
from .core.types import Role


VARIANTS = {
    "FastLoopOnly": (True, False, False),
    "SlowLoopOnly": (False, True, False),
    "DualLoop_NoDriftWeighting": (True, True, False),
    "FullDualLoop": (True, True, True),
}


def transfer_data(seed):
    """Each peer sees 60 A and 40 B samples. Reserve B for evaluation."""
    peers = []
    for i in range(5):
        a = derive_protocol_dataset(60, "A", seed*32+i, rare=True).training()
        b = derive_protocol_dataset(40, "B", seed*32+i+5, rare=True).training()
        peers.append(tuple(np.concatenate(pair) for pair in zip(a, b)))
    test = derive_protocol_dataset(500, "B", seed*32+10, split="test", rare=True)
    return peers, (test.features, test.truth)


def train_variant(seed, peers, settings, recorded=None):
    adapt, share, weight = settings
    engines = [FastLoopNodeEngine(SplitFailureClassifier(seed=seed)) for _ in peers]
    aggregator = SlowFederatedAggregator()
    updates = 0
    for step in range(len(peers[0][0])):
        for engine, (vectors, labels) in zip(engines, peers, strict=True):
            x, y = vectors[step], int(labels[step])
            before = engine.classifier.predict_proba(x)
            if recorded is not None:
                recorded.append(before.tolist())
            if adapt:
                engine.train(x, y)
            else:
                engine.classifier.partial_fit(x, y, 1.0, engine.base_lr)
            updates += 1
        if share and (step+1) % 20 == 0:
            reports = [EncoderReport(str(i), e.classifier.get_encoder_weights(), 1.,
                                     e.drift_score if weight else 0., 20, np.zeros(2))
                       for i, e in enumerate(engines)]
            weights = aggregator.aggregate(reports)
            for engine in engines:
                engine.classifier.set_encoder_weights(weights)
    return engines, updates


def transfer_trials(seed, evidence=None):
    peers, (x, y) = transfer_data(seed)
    results = {}
    if evidence is not None:
        evidence.update(truth=y.tolist(), training_labels=[labels.tolist() for _, labels in peers])
    for name, settings in VARIANTS.items():
        online = []
        engines, updates = train_variant(seed, peers, settings, online)
        crash = y == 1
        predictions = np.stack([predict(e.classifier, x) for e in engines])
        hits = np.count_nonzero(predictions[:, crash] == 1)
        fresh = SplitFailureClassifier(seed=seed+7000)
        if settings[1]:
            fresh.set_encoder_weights(engines[0].classifier.get_encoder_weights())
        support = int(crash.sum()) * len(engines)
        cold = predict(fresh, x)
        if evidence is not None:
            evidence[name] = dict(peer_predictions=predictions.tolist(), cold_predictions=cold.tolist(), prequential=online)
        results[name] = dict(rare_crash_recall=hits/support if support else None,
                             cold_start_macro_f1=macro_f1(y, cold),
                             update_count=updates, crash_support_count=support,
                             crash_hit_count=hits, test_crash_count=int(crash.sum()),
                             false_crash_count=np.count_nonzero(predictions[:, ~crash] == 1))
    return results


class GateTrial(RecoveryTrial):
    """Use the same observed inputs for both arms. Only the gate differs."""
    def __init__(self, trace, model, gated):
        super().__init__(trace, "current_gate", model)
        self.gated = gated
        self.events = []
        self.leader_terms = set()
        for node in self.nodes.values():
            receiver = self.net.receivers[node.node_id]
            self.net.receivers[node.node_id] = self.observe_transition(node, receiver)

    def observe_transition(self, node, receive):
        def observe(message):
            before = node.commit_index, node.role, node.current_term
            receive(message)
            if (hasattr(self, "start") and node.role is Role.LEADER
                    and before != (node.commit_index, node.role, node.current_term)):
                self.inspect()
        return observe

    def decide(self):
        if self.gated:
            super().decide()
        else:
            self.features = self.decision_features()
            self.gate.state.activate(self.observer.current_term)
            self.mode = "fixed_timeout"
            self.predicted = self.wait = None
            self.diagnostics = dict(fallback_reason=None)
        self.events.append(dict(kind="decision", at=self.clock.now_ms, mode=self.mode,
                                provisional_active=self.gate.state.active,
                                leader=self.original.node_id, observer=self.observer.node_id,
                                features=self.features.tolist()))

    def dispatch(self):
        state = self.gate.state
        queued = len(state.buffered_updates)
        old_term = state.term
        super().dispatch()
        if queued and not state.active:
            term = self.observer.current_term
            kind = "buffer_release" if term in (old_term, old_term+1) else "buffer_discard"
            self.events.append(dict(kind=kind, at=self.clock.now_ms, term=term, count=queued))

    def inspect(self):
        before = self.finished
        super().inspect()
        for node in self.nodes.values():
            if node.role is not Role.LEADER or node.node_id in self.net.crashed:
                continue
            if node.current_term not in self.leader_terms:
                self.leader_terms.add(node.current_term)
                kind = "link_leader_change" if node.current_term in self.handovers else "leader_observed"
                self.events.append(dict(kind=kind, at=self.clock.now_ms, term=node.current_term,
                                        leader=node.node_id))
            if before is None and self.finished is not None and self.sessions[node.node_id].book.round_id == 2:
                self.events.append(dict(kind="committed_round", at=self.clock.now_ms,
                                        digest=self.sessions[node.node_id].book.version,
                                        leader=node.node_id, commit_index=node.commit_index))
                before = self.finished

    def measure(self):
        row = self.run()
        completed = next((e["at"] for e in self.events if e["kind"] == "committed_round"), None)
        trace = asdict(self.trace)
        row.update(trace=trace, events=self.events, ready_ms=self.ready_at,
                   election_requests=sorted(self.net.elections), reference_digest=self.expected_model,
                   election_events=[dict(candidate=k[0], term=k[1], at=t)
                                    for k,t in sorted(self.net.election_times.items())],
                   policy="gated" if self.gated else "fixed_timeout",
                   fault_ms=self.start, observation_end_ms=self.clock.now_ms,
                   stall_ms=None if completed is None else completed-self.ready_at,
                   transfers=sum(e["kind"] == "buffer_release" for e in self.events),
                   feature_digest=sha256(self.features.tobytes()).hexdigest())
        return row


def recovery_trials(seed):
    model = fit_recovery_classifier()
    traces = [Trace.generate(1000+seed*4+i, fault, early)
              for i in range(4) for fault in ("link", "crash") for early in (False, True)]
    return {name: [GateTrial(trace, model, gated).measure() for trace in traces]
            for name, gated in (("FixedTimeout + ProvisionalLeader", False),
                                ("Classifier + GatedProvisionalLeader", True))}
