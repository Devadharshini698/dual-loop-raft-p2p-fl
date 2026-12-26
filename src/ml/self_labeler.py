"""Delayed protocol-evidence labels for crash-versus-link discrimination."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

import numpy as np


class FailureLabel(IntEnum):
    UNRESOLVED = -1
    LINK_FAILURE = 0
    CRASH = 1
    HEALTHY_SLOW = 2


@dataclass(slots=True)
class WitnessEvidence:
    reachable: bool
    target_alive: bool
    boot_id: int | None
    timestamp_ms: float
    age_ms: float = 0.


@dataclass(slots=True)
class PendingSuspicion:
    started_ms: float
    peer_id: str
    features: np.ndarray
    known_boot_id: int
    known_log_index: int
    heartbeat_interval_ms: float
    expected_witnesses: int
    witnesses: dict[str, WitnessEvidence] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class ResolvedLabel:
    started_ms: float
    resolved_ms: float
    peer_id: str
    features: np.ndarray
    label: FailureLabel
    confidence_weight: float


@dataclass(slots=True, frozen=True)
class LabelQuality:
    evaluated: int
    correct: int
    noise_rate: float

    @property
    def agreement(self) -> float:
        return 1.0 - self.noise_rate


class ProtocolSelfLabeler:
    """Freeze suspicions and resolve them from later protocol evidence."""

    def __init__(self, horizon_ms: float = 2_000.0, *, require_confirmation: bool = False,
                 coverage_weighting: bool = True, min_witnesses: int = 1) -> None:
        if not np.isfinite(horizon_ms) or horizon_ms <= 0:
            raise ValueError("horizon must be positive")
        self.horizon_ms = float(horizon_ms)
        self.require_confirmation = require_confirmation
        if type(min_witnesses) is not int or min_witnesses < 1:
            raise ValueError("invalid witness requirement")
        self.coverage_weighting = coverage_weighting
        self.min_witnesses = min_witnesses
        self.pending_suspicions: dict[str, PendingSuspicion] = {}
        self.resolved: list[ResolvedLabel] = []
        self.training_labels: list[ResolvedLabel] = []

    def suspect(self, timestamp_ms: float, peer_id: str, features: np.ndarray,
                known_boot_id: int, known_log_index: int = -1,
                heartbeat_interval_ms: float = 100.0,
                expected_witnesses: int = 3) -> None:
        if peer_id in self.pending_suspicions:
            raise ValueError(f"suspicion already pending for {peer_id}")
        vector = np.asarray(features, dtype=np.float64)
        settings = (timestamp_ms, heartbeat_interval_ms)
        if (not peer_id or vector.shape != (10,) or not np.all(np.isfinite(vector))
                or not all(np.isfinite(settings)) or heartbeat_interval_ms <= 0
                or known_boot_id < 0 or known_log_index < -1 or expected_witnesses < 1):
            raise ValueError("invalid suspicion snapshot")
        vector = vector.copy()
        vector.setflags(write=False)
        self.pending_suspicions[peer_id] = PendingSuspicion(
            float(timestamp_ms), peer_id, vector, known_boot_id,
            known_log_index, float(heartbeat_interval_ms), expected_witnesses)

    def observe_direct(self, timestamp_ms: float, peer_id: str, boot_id: int,
                       log_index: int, heartbeat_delay_ms: float | None = None,
                       local_health_lag_ms: float = 0.0,
                       jitter_ms: float = 0.0) -> ResolvedLabel | None:
        pending = self.pending_suspicions.get(peer_id)
        if pending is None or timestamp_ms > pending.started_ms + self.horizon_ms:
            return None
        values = (timestamp_ms, local_health_lag_ms, jitter_ms)
        if (not all(np.isfinite(values)) or timestamp_ms < pending.started_ms
                or local_health_lag_ms < 0 or jitter_ms < 0 or boot_id < 0
                or log_index < -1):
            raise ValueError("invalid direct protocol evidence")
        if heartbeat_delay_ms is not None and (not np.isfinite(heartbeat_delay_ms)
                                               or heartbeat_delay_ms < 0):
            raise ValueError("heartbeat delay must be non-negative")
        if boot_id > pending.known_boot_id:
            return self._finish(pending, timestamp_ms, FailureLabel.CRASH, 1.0)
        if boot_id != pending.known_boot_id or log_index < pending.known_log_index:
            return None
        delay = heartbeat_delay_ms if heartbeat_delay_ms is not None else timestamp_ms - pending.started_ms
        interval = pending.heartbeat_interval_ms
        slowdown = local_health_lag_ms >= 0.25 * interval or jitter_ms >= 0.1 * interval
        label = (FailureLabel.HEALTHY_SLOW
                 if interval < delay <= 1.5 * interval and slowdown
                 else FailureLabel.LINK_FAILURE)
        confidence = self._confidence(1.0, timestamp_ms - pending.started_ms, direct=True)
        return self._finish(pending, timestamp_ms, label, confidence)

    def observe_witness(self, timestamp_ms: float, peer_id: str, witness_id: str,
                        reachable: bool, target_alive: bool,
                        boot_id: int | None, *, age_ms: float = 0.,
                        defer: bool = False) -> ResolvedLabel | None:
        pending = self.pending_suspicions.get(peer_id)
        if pending is None or timestamp_ms > pending.started_ms + self.horizon_ms:
            return None
        if (not witness_id or not np.isfinite(timestamp_ms)
                or timestamp_ms < pending.started_ms or (target_alive and not reachable)
                or (target_alive and boot_id is None) or (boot_id is not None and boot_id < 0)):
            raise ValueError("invalid witness protocol evidence")
        if any(timestamp_ms < item.timestamp_ms for item in pending.witnesses.values()):
            raise ValueError("out-of-order witness evidence")
        if not np.isfinite(age_ms) or age_ms < 0:
            raise ValueError("invalid evidence age")
        if age_ms > 2 * pending.heartbeat_interval_ms:
            return None
        pending.witnesses[witness_id] = WitnessEvidence(
            reachable, target_alive, boot_id, float(timestamp_ms), float(age_ms))
        if defer:
            return None
        return self.resolve_witnesses(timestamp_ms, peer_id)

    def resolve_witnesses(self, timestamp_ms, peer_id):
        pending = self.pending_suspicions.get(peer_id)
        if pending is None or not pending.started_ms <= timestamp_ms <= pending.started_ms + self.horizon_ms:
            return None
        window = 2 * pending.heartbeat_interval_ms
        recent = [w for w in pending.witnesses.values()
                  if 0 <= timestamp_ms - w.timestamp_ms <= window]
        matching = [item for item in recent
                    if item.reachable and item.target_alive
                    and item.boot_id == pending.known_boot_id
                    and item.age_ms + timestamp_ms - item.timestamp_ms <= window]
        if len(matching) < self.min_witnesses:
            return None
        reachable_count = sum(item.reachable for item in recent)
        agreement = len(matching) / max(1, reachable_count)
        if self.require_confirmation and agreement < 1:
            return None
        confidence = self._confidence(agreement, timestamp_ms - pending.started_ms)
        if self.coverage_weighting:
            coverage = min(1., len(matching) / pending.expected_witnesses)
            age = max(w.age_ms + timestamp_ms - w.timestamp_ms for w in matching)
            health = 1 - .5 * np.clip(pending.features[9], 0., 1.)
            # Shared routes can make several reports correlated. This is a training weight.
            support = min(.85, coverage) * (1 - .5 * age / window) * health
            confidence = float(.1 + (confidence - .1) * support)
        return self._finish(pending, timestamp_ms, FailureLabel.LINK_FAILURE, confidence)

    def expire(self, timestamp_ms: float) -> list[ResolvedLabel]:
        if not np.isfinite(timestamp_ms):
            raise ValueError("expiration timestamp must be finite")
        expired = [item for item in self.pending_suspicions.values()
                   if timestamp_ms >= item.started_ms + self.horizon_ms]
        results = []
        for pending in expired:
            cutoff = pending.started_ms + self.horizon_ms - 2 * pending.heartbeat_interval_ms
            reachable = [item for item in pending.witnesses.values()
                         if item.reachable and item.timestamp_ms >= cutoff]
            complete = len(pending.witnesses) >= pending.expected_witnesses
            all_answered = len(reachable) >= pending.expected_witnesses
            all_failed = complete and all_answered and all(
                not item.target_alive for item in reachable)
            label = FailureLabel.CRASH if all_failed and not self.require_confirmation else FailureLabel.UNRESOLVED
            agreement = len(reachable) / max(1, pending.expected_witnesses)
            confidence = self._confidence(agreement, self.horizon_ms)
            results.append(self._finish(pending, timestamp_ms, label, confidence))
        return results

    def _confidence(self, agreement: float, latency_ms: float,
                    direct: bool = False) -> float:
        freshness = 1.0 - min(1.0, max(0.0, latency_ms) / self.horizon_ms)
        value = 0.1 + 0.6 * np.clip(agreement, 0.0, 1.0) + 0.3 * freshness
        if direct:
            value = max(value, 0.8)
        return float(np.clip(value, 0.1, 1.0))

    def _finish(self, pending: PendingSuspicion, resolved_ms: float,
                label: FailureLabel, confidence: float) -> ResolvedLabel:
        features = pending.features.copy()
        features.setflags(write=False)
        result = ResolvedLabel(pending.started_ms, float(resolved_ms), pending.peer_id,
                               features, label, confidence)
        self.pending_suspicions.pop(pending.peer_id, None)
        self.resolved.append(result)
        if label is not FailureLabel.UNRESOLVED:
            self.training_labels.append(result)
        return result


def __getattr__(name):
    # Compatibility for callers of the original scoring API.
    if name == "LabelQualityEvaluator":
        from src.label_quality import LabelQualityEvaluator
        return LabelQualityEvaluator
    raise AttributeError(name)
