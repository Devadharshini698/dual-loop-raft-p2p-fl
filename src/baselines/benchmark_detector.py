"""Detector advice for a follower. No fault schedule or workload outcome is an input."""
from collections import deque
import numpy as np
from ..ml.calibration import temperature_scale

from .detectors import PhiAccrualDetector, SWIMLifeguardDetector
from .benchmark_config import HEARTBEAT, witness_eligibility
from ..core.types import MessageType, Role
from ..fl.planner_gate import SafeRaftPlanner
from ..ml.features import TelemetryExtractor
from ..ml.self_labeler import ProtocolSelfLabeler
from ..ml.self_labeler_v2 import ProtocolSelfLabelerV2


class Monitor:
    def __init__(self, node, method, learner, work_remaining):
        self.node, self.method = node, method
        self.clock = node.clock
        self.learner = learner
        self.work_remaining = work_remaining
        self.phi = PhiAccrualDetector()
        self.health = SWIMLifeguardDetector()
        self.features = TelemetryExtractor(heartbeat_interval_ms=HEARTBEAT)
        kind = ProtocolSelfLabeler if method.label_policy == "legacy" else ProtocolSelfLabelerV2
        if method.label_policy not in ("legacy", "delayed-evidence-v2"):
            raise ValueError("unknown label policy")
        self.labeler = kind(require_confirmation=True, min_witnesses=2)
        self.planner = SafeRaftPlanner(HEARTBEAT, 0, 0, max_timeout=375.)
        self.rtt = deque(maxlen=20)
        self.last = self.boot = self.target = None
        self.events = []
        self.funnel = []
        self.active_trace = None
        self.gap = False
        self.lag = 0.
        self.lag_at = None
        self.request = None
        self.sequence = 0
        self.enabled = False

    def ping(self, target):
        self.sequence += 1
        self.request = self.sequence, target, self.node.current_term, self.clock.now_ms
        self.node.network.send(self.node._message(target, MessageType.MODEL_SYNC,
                               dict(study_kind="ping", number=self.sequence)))

    def echo(self, message):
        node = self.node
        number = message.payload["number"]
        if message.payload["study_kind"] == "ping":
            node.network.send(node._message(message.sender_id, MessageType.MODEL_SYNC,
                              dict(study_kind="pong", number=number)))
        elif self.request and self.request[:3] == (number, message.sender_id, message.term):
            self.rtt.append(self.clock.now_ms - self.request[3])
            self.request = None

    def contact(self, msg, lag):
        node, now = self.node, self.clock.now_ms
        if (msg.msg_type not in (MessageType.HEARTBEAT, MessageType.MODEL_SYNC)
                or msg.payload.get("replication") != 1 or node.role is not Role.FOLLOWER
                or node.leader_id != msg.sender_id or msg.term != node.current_term):
            return
        if self.target != msg.sender_id:
            self.phi = PhiAccrualDetector()
            self.rtt.clear()
        self.target, self.boot, self.last = msg.sender_id, msg.boot_id, now
        if self.gap and self.active_trace is not None:
            self.active_trace["contact_restored_at"] = now
            self.active_trace["intervention_superseded"] = bool(self.active_trace.get("installed"))
        self.gap = False
        self.features.observe(self.target, now, rtt_ms=None, local_health_lag_ms=lag, track_missing=True)
        self.phi.observe_heartbeat(now)
        self.health.observe_heartbeat(now, local_health_lag_ms=lag)
        resolved = self.labeler.observe_direct(now, self.target, msg.boot_id, msg.log_index)
        if resolved:
            self.train(resolved)
        if self.enabled and self.method.detector == "rtt":
            self.ping(self.target)
        if self.enabled:
            self.timing()

    def timing(self):
        kind = self.method.detector
        if kind == "rtt" and len(self.rtt) >= 2:
            timeout = HEARTBEAT + 2*np.mean(self.rtt) + 4*np.std(self.rtt)
        elif kind == "phi" and len(self.phi.intervals) >= 2:
            timeout = next((d for d in range(150, 376, 5) if self.phi.should_suspect(self.last+d)), 375)
        elif kind == "health":
            timeout = self.health.timeout_ms
        else:
            return
        self.node.schedule_follower_timeout(self.target, self.node.current_term,
                                            float(np.clip(timeout, 150., 375.)))

    def observe_dispatch(self, lag):
        self.lag, self.lag_at = lag, self.clock.now_ms

    def tick(self):
        self.enabled = True
        now = self.clock.now_ms
        if self.lag_at is not None and now - self.lag_at > 2 * HEARTBEAT:
            self.lag = 0.
        for result in self.labeler.expire(now):
            self.train(result)
        if self.last is None or self.gap or now - self.last < 2*HEARTBEAT:
            return
        if self.node.role != Role.FOLLOWER or self.target != self.node.leader_id:
            return
        self.gap = True
        trace = dict(peer=self.node.node_id, target=self.target, suspicion_at=now,
                     query=False, replies=0, positive=0, minimum_passed=False,
                     agreement_passed=False, model_initialized=self.learner is not None,
                     model_ready=False, model_fresh=None, prediction=False,
                     confidence_passed=False, entropy_passed=False,
                     planner_approved=False, requested=False, installed=False,
                     reason=None)
        self.funnel.append(trace)
        self.active_trace = trace
        if self.method.detector in ("standard", "rtt", "phi"):
            trace["reason"] = "no_advisory_policy"
            return
        if not self.method.witness:
            trace["reason"] = "witness_disabled"
            if self.method.detector == "ml":
                event = dict(peer=self.node.node_id, target=self.target, at=now, action=False)
                self.classify(event, False, set(), {})
                self.events.append(event)
            return
        self.node.query_witnesses(self.target)
        trace["query"] = True
        context = (self.node.current_term, self.target, self.last, self.node.probes.number, trace)
        self.clock.call_later(40, lambda: self.decide(context))

    def decide(self, context):
        now, node = self.clock.now_ms, self.node
        term, target, last, request, trace = context
        probe = node.probes.requests.get(target)
        if (node.role != Role.FOLLOWER or node.current_term != term or node.leader_id != target
                or self.last != last or not probe or probe[0] != request or now - probe[3] > 80):
            trace["reason"] = "expired_decision"
            return
        fresh = node.probes.fresh(target, last, self.boot)
        replies = node.probes.replies[target]
        if not self.method.freshness:
            boots = node.probes.target_boots[target]
            fresh = {p for p, heard in replies.items() if heard > last and boots.get(p) == self.boot}
        minimum, agreement, evidence = witness_eligibility(
            self.method, fresh, replies, len(node.peers) + 1)
        trace.update(replies=len(replies), positive=len(fresh), minimum_passed=minimum,
                     agreement_passed=agreement, eligible=evidence, decision_at=now,
                     reason=None if evidence else "insufficient_evidence")
        event = dict(peer=node.node_id, target=target, at=now, last=last, term=term,
                     replies=len(replies), positive=len(fresh), lag=self.lag, action=False,
                     reason="ambiguous_silence", prediction=None, ready=None)
        self.events.append(event)
        kind = self.method.detector
        eligible = evidence
        if kind == "health":
            self.health.local_health_lag_ms = self.lag
            eligible = len(fresh) >= 2 or self.lag > 0
        if kind == "ml":
            eligible = self.classify(event, evidence, fresh, replies, trace)
        if eligible:
            self.extend(event)
            trace.update(requested=True, installed=event["action"],
                         reason=event["reason"] if not event["action"] else None,
                         intervention_at=now if event["action"] else None)
        elif trace["reason"] is None:
            trace["reason"] = event["reason"] or "planner_rejected"

    def classify(self, event, evidence, fresh, replies, trace=None):
        peer, now = self.target, self.clock.now_ms
        engine = self.learner.engine
        vector = self.features.observe(peer, now, received=False, witnesses_alive=len(fresh),
                                       witnesses_queried=3, local_health_lag_ms=self.lag, rtt_ms=None)
        raw = engine.classifier.predict_proba(vector)
        p = temperature_scale([raw], self.method.temperature)[0] if self.method.temperature != 1. else raw
        entropy = engine.classifier.predictive_entropy(p)
        reason = None if evidence else "ambiguous_silence"
        if evidence and p[1] >= .60:
            reason = "contradictory_evidence"
        decision = self.planner.plan(p, engine.is_ready, entropy, self.node.current_term,
                                     abstain_reason=reason, thresholds=(self.method.threshold, .60))
        event.update(features=vector.tolist(), probabilities=p.tolist(), entropy=entropy,
                     prediction=int(p.argmax()), ready=engine.is_ready, reason=decision.fallback_reason)
        if trace is not None:
            trace.update(model_ready=engine.is_ready, model_fresh=None, prediction=True,
                         predicted_class=int(p.argmax()), probabilities=p.tolist(), entropy=entropy,
                         link_threshold_passed=bool(p[0] >= self.method.threshold),
                         crash_threshold_passed=bool(p[1] >= .60),
                         confidence_passed=bool(p[0] >= self.method.threshold or p[1] >= .60),
                         entropy_passed=bool(entropy <= .75), contradictory=reason is not None,
                         planner_approved=decision.mode == "likely_link",
                         reason=decision.fallback_reason or ("planner_rejected" if decision.mode != "likely_link" else None))
        if peer not in self.labeler.pending_suspicions:
            self.labeler.suspect(now, peer, vector, self.boot, heartbeat_interval_ms=HEARTBEAT)
            for sender, heard in replies.items():
                alive = sender in fresh
                self.labeler.observe_witness(now, peer, sender, True, alive, self.boot if alive else None,
                                             age_ms=now-heard if alive else 0., defer=True)
            result = self.labeler.resolve_witnesses(now, peer)
            if result:
                self.train(result)
        return decision.mode == "likely_link"

    def extend(self, event):
        if not self.method.bounded_advice:
            event["reason"] = "advice_disabled"
            return
        duration = 375.
        if self.method.detector == "health" and event["positive"] < 2:
            duration = min(375., self.health.timeout_ms)
        if self.method.workload:
            duration = min(duration, max(150., self.clock.now_ms-self.last + self.work_remaining() + 80))
        remaining = duration - (self.clock.now_ms - self.last)
        if remaining < 1.:
            event["reason"] = "expired"
            return
        epoch = self.node._election_epoch
        self.node.schedule_follower_timeout(self.target, self.node.current_term, remaining)
        installed = self.node._election_epoch != epoch
        event.update(action=installed, reason=None if installed else "expired_decision",
                     timeout_ms=duration)

    def train(self, resolved):
        if self.learner is not None and int(resolved.label) >= 0:
            self.learner.train(resolved.features, int(resolved.label), resolved.confidence_weight)
