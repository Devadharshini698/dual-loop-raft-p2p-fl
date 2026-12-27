"""Conservative delayed labels; positive witnesses alone never prove a link fault."""
import numpy as np

from .self_labeler import FailureLabel, ProtocolSelfLabeler


class ProtocolSelfLabelerV2(ProtocolSelfLabeler):
    """Version 2 waits for a direct return or boot change before training."""

    policy_version = "delayed-evidence-v2"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._confirmed_rounds = {}

    def suspect(self, timestamp_ms, peer_id, features, known_boot_id, *args, **kwargs):
        super().suspect(timestamp_ms, peer_id, features, known_boot_id, *args, **kwargs)
        self._confirmed_rounds[peer_id] = (None, 0)

    def resolve_witnesses(self, timestamp_ms, peer_id):
        pending = self.pending_suspicions.get(peer_id)
        if pending is None:
            return None
        window = 2 * pending.heartbeat_interval_ms
        matching = [w for w in pending.witnesses.values() if w.reachable and w.target_alive
                    and w.boot_id == pending.known_boot_id
                    and 0 <= w.age_ms + timestamp_ms-w.timestamp_ms <= window]
        if len(matching) >= max(2, self.min_witnesses) and len(matching) == len(pending.witnesses):
            last, count = self._confirmed_rounds.get(peer_id, (None, 0))
            if last != timestamp_ms:
                self._confirmed_rounds[peer_id] = (timestamp_ms, count + 1)
        return None

    def observe_direct(self, timestamp_ms, peer_id, boot_id, log_index,
                       heartbeat_delay_ms=None, local_health_lag_ms=0., jitter_ms=0.):
        pending = self.pending_suspicions.get(peer_id)
        if pending is None or timestamp_ms > pending.started_ms + self.horizon_ms:
            return None
        if (timestamp_ms < pending.started_ms or boot_id < 0 or log_index < -1
                or not all(np.isfinite(v) and v >= 0 for v in
                           (timestamp_ms, local_health_lag_ms, jitter_ms))
                or (heartbeat_delay_ms is not None and
                    (not np.isfinite(heartbeat_delay_ms) or heartbeat_delay_ms < 0))):
            raise ValueError("invalid direct evidence")
        if boot_id > pending.known_boot_id:
            return self._finish(pending, timestamp_ms, FailureLabel.CRASH, 1.)
        if boot_id != pending.known_boot_id or log_index < pending.known_log_index:
            return None
        elapsed = timestamp_ms - pending.started_ms
        interval = pending.heartbeat_interval_ms
        confirmed_rounds = self._confirmed_rounds.get(peer_id, (None, 0))[1]
        mild = (heartbeat_delay_ms is not None and interval < heartbeat_delay_ms <= 1.5 * interval
                and (local_health_lag_ms >= .25 * interval or jitter_ms >= .1 * interval))
        if elapsed <= 2.5 * interval:
            label = FailureLabel.HEALTHY_SLOW if mild else FailureLabel.UNRESOLVED
            return self._finish(pending, timestamp_ms, label, .5 if mild else .1)
        if confirmed_rounds >= 2 and local_health_lag_ms < .25 * interval:
            return self._finish(pending, timestamp_ms, FailureLabel.LINK_FAILURE, .5)
        return self._finish(pending, timestamp_ms, FailureLabel.UNRESOLVED, .1)

    def _finish(self, pending, resolved_ms, label, confidence):
        self._confirmed_rounds.pop(pending.peer_id, None)
        return super()._finish(pending, resolved_ms, label, confidence)
