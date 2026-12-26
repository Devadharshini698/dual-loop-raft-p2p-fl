"""Paired recovery under a common probe deadline and real simulated Raft actions."""
from dataclasses import dataclass
import numpy as np

from .core.types import Role
from .ml.calibration import temperature_scale
from .ml.fast_loop import SplitFailureClassifier
from .recovery_replay import RecoveryTrial, Trace


@dataclass(frozen=True, slots=True)
class Policy:
    name: str
    engines: tuple = ()
    temperature: float = 1.
    thresholds: tuple = (.60, .60)
    minimum: int = 2


class SelectiveTrial(RecoveryTrial):
    def __init__(self, trace, policy):
        super().__init__(trace, "current_gate")
        self.advice = policy
        self.initial_prediction = None

    def detect_silence(self):
        super().detect_silence()
        # The original replay used 20 ms. Every arm here gets the same bounded 45 ms.
        self.clock.advance_to(self.suspected_at + 45)

    def decide(self):
        self.features = self.decision_features()
        node = self.observer
        policy = self.advice
        fresh = len(self.fresh_witnesses())
        self.features[8] = fresh / 3
        matched = fresh >= policy.minimum and fresh == len(self.replies)
        self.mode, self.predicted, self.wait = "fallback", None, None
        self.diagnostics = dict(ready=None, fallback_reason="standard_raft", scores=None,
                                entropy=None, witness_replies=len(self.replies), positive=fresh,
                                peer=node.node_id, features=self.features.tolist(), applied=False,
                                observations={k: None if not np.isfinite(t) else t
                                              for k,t in self.replies.items()}, last_direct=self.last_direct)
        if policy.name == "standard":
            return
        if node.role != Role.FOLLOWER or node.leader_id != self.original.node_id:
            self.diagnostics["fallback_reason"] = "leadership_changed"
            return
        if policy.name == "witness":
            if matched:
                self.apply_link(self.gate.planner.plan(np.array([1., 0., 0.]), True, 0., node.current_term))
            else:
                self.diagnostics["fallback_reason"] = "ambiguous_silence"
            return
        self.classify(policy.engines[int(node.node_id)], matched)

    def classify(self, engine, matched):
        policy = self.advice
        raw = engine.classifier.predict_proba(self.features)
        probs = temperature_scale([raw], policy.temperature)[0]
        entropy = SplitFailureClassifier.predictive_entropy(probs)
        self.predicted = self.initial_prediction = ("link", "crash", "healthy_slow")[int(probs.argmax())]
        reason = None if matched else "ambiguous_silence"
        if matched and probs[1] >= policy.thresholds[1]:
            reason = "contradictory_evidence"
        result = self.gate.planner.plan(probs, engine.is_ready, entropy, self.observer.current_term,
                                        witness_alive=matched, abstain_reason=reason,
                                        thresholds=policy.thresholds)
        self.diagnostics.update(ready=engine.is_ready, raw=raw.tolist(), scores=probs.tolist(),
                                entropy=entropy, fallback_reason=result.fallback_reason)
        if result.mode == "likely_link":
            self.apply_link(result)

    def apply_link(self, decision):
        node = self.observer
        remaining = decision.timeout_ms - (self.clock.now_ms - self.last_direct)
        if remaining <= 0:
            self.diagnostics["fallback_reason"] = "expired_advice"
            return
        self.mode = decision.mode
        self.diagnostics.update(applied=True, fallback_reason=None, timeout_ms=decision.timeout_ms)
        node.schedule_follower_timeout(self.original.node_id, node.current_term, remaining)

    def run(self):
        row = super().run()
        row["method"] = self.advice.name
        row["stall_ms"] = None if self.finished is None else self.finished - row["ready_ms"]
        row["election_events"] = [dict(peer=peer, term=term, at=at)
                                  for (peer, term), at in self.net.election_times.items()]
        row["reference_digest"] = self.expected_model
        row["handovers"] = sorted(self.handovers)
        return row


def paired(seeds, policies):
    out = []
    for seed in seeds:
        for fault in ("link", "crash"):
            for early in (False, True):
                trace = Trace.generate(seed, fault, early)
                rows = [SelectiveTrial(trace, policy).run() for policy in policies]
                if any(row["features"] != rows[0]["features"] or row["fault_target"] != rows[0]["fault_target"]
                       for row in rows):
                    raise ValueError("unmatched operational observations")
                out.extend(rows)
    return out


def cost(row):
    """Milliseconds of recovery plus explicit costs for unnecessary replacement and failure."""
    if row["completion_ms"] is None:
        return 3120 + 250 * row["spurious_handovers"]
    return row["completion_ms"] + 250 * row["spurious_handovers"]


def select_link_threshold(rows, engines, temperature, *, split, seeds, forbidden):
    if split != "validation" or not seeds or set(seeds) & set(forbidden):
        raise ValueError("invalid recovery validation split")
    if set(seeds) != {r["seed"] for r in rows}:
        raise ValueError("invalid recovery inputs")
    candidates = []
    for threshold in (.60, .70, .80, .90, 1.):
        losses, actions = [], 0
        for baseline, link in zip(rows[::2], rows[1::2], strict=True):
            if baseline["method"] != "standard" or link["method"] != "witness":
                raise ValueError("missing paired interventions")
            engine = engines[int(baseline["peer"])]
            raw = engine.classifier.predict_proba(np.asarray(baseline["features"]))
            p = temperature_scale([raw], temperature)[0]
            eligible = (link["applied"] and engine.is_ready and p[0] >= threshold
                        and SplitFailureClassifier.predictive_entropy(p) <= .75)
            actions += int(eligible)
            losses.append(cost(link if eligible else baseline))
        candidates.append(dict(threshold=threshold, cost_ms=float(np.mean(losses)), actions=actions))
    return min(candidates, key=lambda row: (row["cost_ms"], -row["threshold"]))["threshold"], candidates
