"""Matched recovery comparison. Only the observer's local observations feed the new model."""
import numpy as np

from .core.types import Role
from .fl.recovery import begin_recovery
from .recovery_replay import RecoveryTrial, Trace, fit_recovery_classifier


class EvidenceTrial(RecoveryTrial):
    """Use previously zero RTT slots for response fraction and freshest age."""

    def decision_features(self):
        now = self.clock.now_ms
        target = self.original.node_id
        last = self.observer.peer_heard_map[target]
        newest = max(self.replies.values(), default=-np.inf)
        vector = self.telemetry.vector(target)
        vector[2] = len(self.replies) / 3
        vector[3] = min(1., (now - newest) / 160)
        vector[5] = min(1., (now - last) / 160)
        vector[8] = sum(t > last + 20 for t in self.replies.values()) / 3
        return vector

    def decide(self):
        self.initial = self.decision_features()
        self.last_contact_age_ms = self.clock.now_ms - max(self.replies.values()) if self.replies else None
        self.anchor = self.observer.peer_heard_map[self.original.node_id]
        self.term = self.observer.current_term
        self.rechecked = False
        super().decide()
        if self.mode == "fallback":
            self.clock.call_later(25, self.refresh)

    def valid(self):
        return (self.observer.current_term == self.term and self.observer.role is Role.FOLLOWER
                and self.observer.leader_id == self.original.node_id
                and self.observer.peer_heard_map[self.original.node_id] == self.anchor)

    def refresh(self):
        if self.valid():
            self.probe()
            self.clock.call_later(min(45, self.witness_rtt + 5), self.recheck)

    def recheck(self):
        if not self.valid():
            return
        self.rechecked = True
        self.last_contact_age_ms = self.clock.now_ms - max(self.replies.values()) if self.replies else None
        self.features = self.decision_features()
        probs = self.model.predict_proba(self.features)
        entropy = self.model.predictive_entropy(probs)
        self.predicted = ("link", "crash", "healthy_slow")[int(probs.argmax())]
        self.diagnostics.update(link_probability=float(probs[0]), crash_probability=float(probs[1]),
                                entropy=entropy, witness_replies=len(self.replies))
        if entropy > .75 or max(probs[:2]) < .60 or len(self.replies) < 2:
            return
        confirmed = bool(self.fresh_witnesses())
        decision = begin_recovery(self.observer, self.gate, probs, getattr(self.model, "is_ready", False),
                                  entropy, evidence=confirmed)
        self.mode = decision.mode
        self.diagnostics["fallback_reason"] = decision.fallback_reason

class TrainingTrial(EvidenceTrial):
    def training_vectors(self):
        return [self.initial, self.features]

    def decide(self):
        self.initial = self.decision_features()
        self.clock.advance_to(self.clock.now_ms + 25)
        self.probe()
        self.clock.advance_to(self.clock.now_ms + min(45, self.witness_rtt + 5))
        self.features = self.decision_features()


def paired_trials(seeds):
    seeds = tuple(seeds)
    if set(seeds) & set(range(24)):
        raise ValueError("evaluation seeds overlap recovery training")
    for name, trial_type, trainer in [('Original', RecoveryTrial, RecoveryTrial),
                                      ('Recheck', EvidenceTrial, TrainingTrial)]:
        model = fit_recovery_classifier(trainer)
        for seed in seeds:
            for fault in ('link', 'crash'):
                for early in (False, True):
                    trial = trial_type(Trace.generate(seed, fault, early), 'current_gate', model)
                    row = trial.run()
                    row.update(version=name, rechecked=getattr(trial, 'rechecked', False),
                               last_contact_age_ms=getattr(trial, "last_contact_age_ms", None))
                    yield row
