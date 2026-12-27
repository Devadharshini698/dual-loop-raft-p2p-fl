"""Native prequential learning on the Raft scheduler thread."""
from src.core.types import MessageType, Role
from src.fl.planner_gate import SafeRaftPlanner
from src.ml.fast_loop import FastLoopNodeEngine, SplitFailureClassifier
from src.ml.online import LearningOptions, OnlineLearner
from src.ml.calibration import temperature_scale
from src.ml.features import TelemetryExtractor
from src.ml.self_labeler import FailureLabel, ProtocolSelfLabeler
from src.ml.self_labeler_v2 import ProtocolSelfLabelerV2

from .encoder_exchange import EncoderExchange
from .learning_state import head, local_store, restore, save
from .native_encoder import INITIAL, digest
from .telemetry import NativeTelemetry


class PhysicalLearningLoop:
    def __init__(self, node, clock, logger, heartbeat_ms, horizon_ms=2000., *, config=None, model_seed=42):
        self.node, self.clock, self.logger = node, clock, logger
        self.heartbeat_ms = float(heartbeat_ms)
        self.features = TelemetryExtractor(heartbeat_interval_ms=heartbeat_ms)
        policy_version = getattr(config, "label_policy", "legacy")
        if policy_version not in ("legacy", "delayed-evidence-v2"):
            raise ValueError("unknown label policy")
        labeler = ProtocolSelfLabeler if policy_version == "legacy" else ProtocolSelfLabelerV2
        self.labeler = labeler(horizon_ms, require_confirmation=True,
                               coverage_weighting=getattr(config, "witness_weighting", True),
                               min_witnesses=getattr(config, "min_witnesses", 1))
        model = SplitFailureClassifier(seed=model_seed)
        if model_seed != 42:
            model.set_encoder_weights(SplitFailureClassifier().get_encoder_weights())
        self.fast_engine = FastLoopNodeEngine(model)
        self.policy = getattr(config, "recovery_policy", "ml")
        self.learner = OnlineLearner(self.fast_engine, LearningOptions(
            getattr(config, "class_weighting", False), getattr(config, "replay_per_class", 0)))
        self.share = getattr(config, "share_encoder", True)
        self.slow = getattr(config, "slow_observations", False)
        self.temperature = getattr(config, "temperature", 1.)
        self.thresholds = (getattr(config, "link_threshold", .60), getattr(config, "crash_threshold", .60))
        self.calibration = "uncalibrated" if self.temperature == 1. else "configured_temperature"
        self.planner = SafeRaftPlanner(heartbeat_ms, 0, 0)
        self.started_ms = clock.now_ms
        self.version, self.index = INITIAL, -1
        self.samples, self.confidence = 0, 0.
        self.last_update = None
        self.advisory = None
        self.available = True
        self._active = False
        self.draining = False
        self.telemetry = NativeTelemetry(self)
        self.store = local_store(node) if hasattr(node, "state_store") else None
        self.exchange = EncoderExchange(self)
        if self.store:
            self.run_safe(self._restore)
        self.restored_samples = self.fast_engine.trained_labels
        self.restored_replays = self.learner.replays

    def _restore(self):
        restore(self)
        self.exchange.reconcile()
        model = self.fast_engine.classifier
        self.event("learning_restored", index=self.index, head=digest(head(model)),
                   checksum=self.exchange.aggregator.checksum(model.get_encoder_weights()))

    def event(self, name, **fields):
        self.logger.write(name, self.clock.now_ms, version=self.version,
                          term=self.node.current_term, updates=self.fast_engine.trained_labels,
                          **fields)

    def run_safe(self, fn, *args):
        if self.available:
            try:
                fn(*args)
            except Exception as error:
                self.available = False
                self.event("learning_disabled", reason=str(error), error_type=type(error).__name__)

    def start(self):
        self._active = self.policy != "standard"
        if self._active:
            self._schedule()

    def _schedule(self):
        due = self.clock.now_ms + self.heartbeat_ms / 2
        self.clock.call_at(due, lambda: self._tick(due))

    def close(self):
        self._active = False

    def drain(self):
        self.draining = True
        self.event("learning_draining", pending=len(self.labeler.pending_suspicions))

    def status(self):
        engine = self.fast_engine
        age = None if self.last_update is None else self.clock.now_ms - self.last_update
        fresh = age is not None and 0 <= age <= 30 * self.labeler.horizon_ms
        return dict(classifier_ready=engine.is_ready and self.available, learning_draining=self.draining,
                    learning_available=self.available, model_version=self.version,
                    model_fresh=fresh, model_age_ms=round(age, 3) if age is not None else None,
                    encoder_index=self.index, local_updates=engine.trained_labels,
                    class_counts=engine.class_counts.tolist(), calibration=self.calibration,
                    temperature=self.temperature, replay_updates=self.learner.replays,
                    drift_detected=engine.drift_detected, drift_score=round(engine.drift_score, 6),
                    pending_suspicions=len(self.labeler.pending_suspicions),
                    resolved_labels=len(self.labeler.resolved), training_labels=engine.trained_labels,
                    inherited_pretrained_samples=0, restored_cumulative_samples=self.restored_samples,
                    new_online_labels=engine.trained_labels-self.restored_samples,
                    online_gradient_updates=engine.trained_labels-self.restored_samples,
                    replay_gradient_updates=self.learner.replays-self.restored_replays,
                    encoder_aggregation_attempts=self.exchange.aggregation_attempts,
                    committed_encoder_versions=self.exchange.committed_versions,
                    installed_encoder_versions=self.exchange.installed_versions,
                    final_cumulative_samples=engine.trained_labels)

    def _tick(self, due):
        if self._active:
            self.run_safe(self._step, due)
            self._schedule()

    def _step(self, due):
        if self.draining:
            self.exchange.reconcile()
            return
        now = self.clock.now_ms
        if self.share:
            self.exchange.tick()
        for resolved in self.labeler.expire(now):
            self._train_and_log(resolved)
        self._observe_silence(now, max(0., now - due))

    def sent(self, message, now):
        self.telemetry.sent(message, now)

    def arrived(self, message, now):
        self.telemetry.arrived = now

    def observe_message(self, message):
        if not self.draining:
            self.telemetry.receive(message)

    def _observe_silence(self, now, lag=None):
        if now - self.started_ms < 3 * self.heartbeat_ms:
            return
        node = self.node
        targets = node.peers if node.role.name == "LEADER" else [node.leader_id]
        for peer in targets:
            if not peer or peer in self.telemetry.gaps:
                continue
            heard = self.telemetry.last.get(peer)
            if heard is None and not self.store:
                heard = node.peer_heard_map.get(peer)
            grace = 2 if node.role.name == "LEADER" else 1.5
            if heard is None or now - heard <= max(grace * self.heartbeat_ms, self.heartbeat_ms + 50):
                continue
            self.telemetry.gaps.add(peer)
            vector = self.features.observe(peer, now, received=False, rtt_ms=None,
                                           term_delta=None, log_lag_delta=None,
                                           local_health_lag_ms=lag, track_missing=True)
            self._suspect(now, peer, vector, heard)

    def _suspect(self, now, peer, vector, heard):
        node = self.node
        count = min(3, len(node.peers) - 1)
        self.labeler.suspect(now, peer, vector, node.peer_boot_ids.get(peer, 0),
                             node.peer_log_indices.get(peer, -1), self.heartbeat_ms, max(1, count))
        self.event("observation", peer_id=peer, received=False, last_contact_ms=heard,
                   features=vector.tolist(), available=self.features.availability(peer))
        self._predict(peer, vector, False)
        node.query_witnesses(peer, count)

    def _predict(self, peer, vector, confirmed):
        if self.policy == "witness":
            self._predict_witness(peer, vector, confirmed)
            return
        node, engine = self.node, self.fast_engine
        model = engine.classifier
        raw = model.predict_proba(vector)
        probs = temperature_scale([raw], self.temperature)[0]
        entropy = model.predictive_entropy(probs)
        age = None if self.last_update is None else self.clock.now_ms - self.last_update
        fresh = age is not None and 0 <= age <= 30 * self.labeler.horizon_ms
        reason = self._prediction_reason(peer, confirmed, probs)
        decision = self.planner.plan(probs, engine.is_ready, entropy, node.current_term,
                                     witness_alive=confirmed, abstain_reason=reason,
                                     thresholds=self.thresholds)
        eligible, timeout = self._advice_timeout(peer, confirmed, decision)
        remaining = timeout - (self.clock.now_ms - self.telemetry.last[peer]) if eligible else 0.
        applied = remaining >= 1.
        if applied:
            node.schedule_follower_timeout(peer, node.current_term, remaining)
            self.advisory = (node._election_epoch, peer, node.current_term)
        self.event("prediction" if confirmed else "suspicion_started", peer_id=peer,
                   started_ms=self.labeler.pending_suspicions[peer].started_ms,
                   available=self.features.availability(peer),
                   features=vector.tolist(), prediction=probs.tolist(), entropy=entropy,
                   classifier_ready=engine.is_ready, model_fresh=fresh,
                   model_age_ms=round(age, 3) if age is not None else None,
                   prior_updates=engine.trained_labels,
                   counts=engine.class_counts.tolist(), calibration=self.calibration,
                   raw_prediction=raw.tolist(), temperature=self.temperature,
                   thresholds=self.thresholds,
                   planner=decision.mode, fallback_reason="expired" if eligible and not applied
                   else decision.fallback_reason,
                   timer_applied=applied, timeout_ms=timeout,
                   installed_remaining_ms=remaining if applied else None,
                   advice_epoch=node._election_epoch if applied else None,
                   recovery_policy=self.policy,
                   head=digest(head(model)), checksum=self.exchange.aggregator.checksum(
                       model.get_encoder_weights()))

    def _prediction_reason(self, peer, confirmed, probs):
        node = self.node
        if not confirmed:
            return "ambiguous_silence"
        if probs[1] >= self.thresholds[1]:
            return "contradictory_evidence"
        if self.last_update is None or self.clock.now_ms - self.last_update > 30 * self.labeler.horizon_ms:
            return "stale_model"
        if node.role is not Role.FOLLOWER or node.leader_id != peer:
            return "leadership_changed"
        if not all(self.features.availability(peer)[:2]):
            return "insufficient_history"
        return None

    def _predict_witness(self, peer, vector, confirmed):
        node = self.node
        eligible = confirmed and node.role is Role.FOLLOWER and node.leader_id == peer
        remaining = 375. - (self.clock.now_ms - self.telemetry.last[peer]) if eligible else 0.
        applied = remaining >= 1.
        if applied:
            node.schedule_follower_timeout(peer, node.current_term, remaining)
        self.event("prediction" if confirmed else "suspicion_started", peer_id=peer,
                   started_ms=self.labeler.pending_suspicions[peer].started_ms,
                   available=self.features.availability(peer), features=vector.tolist(),
                   prediction=None, entropy=None, classifier_ready=False,
                   model_fresh=None, model_age_ms=None,
                   prior_updates=0, counts=[0, 0, 0], calibration="not_used",
                   planner="witness", fallback_reason=None if applied else "no_fresh_positive_witness",
                   timer_applied=applied, timeout_ms=375. if eligible else 0.,
                   installed_remaining_ms=remaining if applied else None,
                   advice_epoch=node._election_epoch if applied else None,
                   recovery_policy=self.policy, head=None, checksum=None)

    def _advice_timeout(self, peer, confirmed, decision):
        if self.policy == "witness":
            node = self.node
            return confirmed and node.role is Role.FOLLOWER and node.leader_id == peer, 375.
        return self.policy == "ml" and confirmed and decision.mode == "likely_link", decision.timeout_ms

    def witness(self, message):
        if self.draining:
            return
        body = message.payload
        peer = body["target"]
        pending = self.labeler.pending_suspicions.get(peer)
        if not pending:
            return
        now = self.clock.now_ms
        sent = self.node.probes.requests[peer][3]
        # The contact must postdate our last direct observation even at maximum transit delay.
        alive = (body["target_alive"] and body["target_boot_id"] == pending.known_boot_id
                 and body["age_ms"] + now - sent <= 2 * self.heartbeat_ms
                 and sent - body["age_ms"] > self.telemetry.last[peer])
        self.event("witness_observed", peer_id=peer, source=message.sender_id, alive=alive,
                   probe_id=body["probe_id"], age_ms=body["age_ms"], boot=body["target_boot_id"])
        self.labeler.observe_witness(now, peer, message.sender_id, True, alive,
                                     body["target_boot_id"], defer=True,
                                     age_ms=body["age_ms"] + now - sent if alive else 0.)
        matching = sum(w.target_alive and w.age_ms + now - w.timestamp_ms <= 2 * self.heartbeat_ms
                       for w in pending.witnesses.values())
        if matching < self.labeler.min_witnesses or matching != len(pending.witnesses):
            return
        if now > pending.started_ms + self.labeler.horizon_ms:
            return
        vector = self.features.observe_witnesses(peer, matching, pending.expected_witnesses)
        self._predict(peer, vector, True)
        resolved = self.labeler.resolve_witnesses(now, peer)
        if resolved:
            self._train_and_log(resolved)

    def invalidate_advice(self):
        node = self.node
        if self.policy == "ml" and self.advisory and self.advisory[0] == node._election_epoch:
            _, leader, term = self.advisory
            if node.role is Role.FOLLOWER and node.leader_id == leader and node.current_term == term:
                node._reset_election_timer()
                self.event("advice_invalidated", peer_id=leader, reason="new_encoder")
        self.advisory = None

    def election_started(self):
        self.event("election_timeout", leader=self.node.leader_id, epoch=self.node._election_epoch)

    def _train_and_log(self, resolved):
        trained = resolved.label is not FailureLabel.UNRESOLVED and self.policy == "ml"
        engine = self.fast_engine
        model = engine.classifier
        before = self.exchange.aggregator.checksum(model.get_encoder_weights())
        loss = None
        if trained:
            loss = self.learner.train(resolved.features, int(resolved.label), resolved.confidence_weight)
            self.samples += 1
            self.confidence += resolved.confidence_weight
            self.last_update = self.clock.now_ms
            if self.store:
                save(self)
        self.event("label_resolved", peer_id=resolved.peer_id, label=resolved.label.name,
                   confidence=resolved.confidence_weight, trained=trained, loss=loss,
                   replay_updates=self.learner.replays,
                   features=resolved.features.tolist(), started_ms=resolved.started_ms,
                   resolved_ms=resolved.resolved_ms, counts=engine.class_counts.tolist(),
                   drift_detected=engine.drift_detected, drift=engine.drift_score,
                   encoder_before=before, encoder_after=self.exchange.aggregator.checksum(
                       model.get_encoder_weights()), head=digest(head(model)))
