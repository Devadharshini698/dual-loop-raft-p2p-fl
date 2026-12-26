"""Detector advice for a follower. No fault schedule or workload outcome is an input."""
from collections import deque
import numpy as np
from ..ml.calibration import temperature_scale

from .detectors import PhiAccrualDetector, SWIMLifeguardDetector
from .benchmark_config import HEARTBEAT
from ..core.types import MessageType, Role
from ..fl.planner_gate import SafeRaftPlanner
from ..ml.features import TelemetryExtractor
from ..ml.self_labeler import ProtocolSelfLabeler


class Monitor:
    def __init__(self, node, method, learner, work_remaining):
        self.node, self.method = node, method
        self.clock = node.clock
        self.learner = learner
        self.work_remaining = work_remaining
        self.phi = PhiAccrualDetector()
        self.health = SWIMLifeguardDetector()
        self.features = TelemetryExtractor(heartbeat_interval_ms=HEARTBEAT)
        self.labeler = ProtocolSelfLabeler(require_confirmation=True, min_witnesses=2)
        self.planner = SafeRaftPlanner(HEARTBEAT, 0, 0, max_timeout=375.)
        self.rtt = deque(maxlen=20)
        self.last = self.boot = self.target = None
        self.events = []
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
        if self.method.detector in ("standard", "rtt", "phi"):
            return
        if not self.method.witness:
            if self.method.detector == "ml":
                event = dict(peer=self.node.node_id, target=self.target, at=now, action=False)
                self.classify(event, False, set(), {})
                self.events.append(event)
            return
        self.node.query_witnesses(self.target)
        context = (self.node.current_term, self.target, self.last, self.node.probes.number)
        self.clock.call_later(40, lambda: self.decide(context))

    def decide(self, context):
        now, node = self.clock.now_ms, self.node
        term, target, last, request = context
        probe = node.probes.requests.get(target)
        if (node.role != Role.FOLLOWER or node.current_term != term or node.leader_id != target
                or self.last != last or not probe or probe[0] != request or now - probe[3] > 80):
            return
        fresh = node.probes.fresh(target, last, self.boot)
        replies = node.probes.replies[target]
        if not self.method.freshness:
            boots = node.probes.target_boots[target]
            fresh = {p for p, heard in replies.items() if heard > last and boots.get(p) == self.boot}
        minimum = min(2, len(node.peers)-1)
        evidence = len(fresh) >= minimum and (not self.method.agreement or len(fresh) == len(replies))
        event = dict(peer=node.node_id, target=target, at=now, last=last, term=term,
                     replies=len(replies), positive=len(fresh), lag=self.lag, action=False,
                     reason="ambiguous_silence", prediction=None, ready=None)
        self.events.append(event)
        kind = self.method.detector
        eligible = bool(fresh) if kind == "witness" else evidence
        if kind == "health":
            self.health.local_health_lag_ms = self.lag
            eligible = len(fresh) >= 2 or self.lag > 0
        if kind == "ml":
            eligible = self.classify(event, evidence, fresh, replies)
        if eligible:
            self.extend(event)

    def classify(self, event, evidence, fresh, replies):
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
        self.node.schedule_follower_timeout(self.target, self.node.current_term, remaining)
        event.update(action=True, reason=None, timeout_ms=duration)

    def train(self, resolved):
        if self.learner is not None and int(resolved.label) >= 0:
            self.learner.train(resolved.features, int(resolved.label), resolved.confidence_weight)
