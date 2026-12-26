"""Rolling, normalized telemetry features for peer failure discrimination."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

import numpy as np


@dataclass(slots=True)
class _Event:
    inter_arrival_ms: float | None
    rtt_ms: float | None
    received: bool
    missed_run: int
    term_delta: int | None
    log_lag_delta: int | None
    witness_fraction: float | None
    local_health_lag_ms: float | None


class TelemetryExtractor:
    """Use only current and previous observations with fixed protocol scales.

    No evaluation-set statistics or fault annotations enter normalization.
    """

    def __init__(self, window_size: int = 20, heartbeat_interval_ms: float = 100.0,
                 log_lag_scale: float = 20.0) -> None:
        scales = (heartbeat_interval_ms, log_lag_scale)
        if (window_size < 2 or not all(np.isfinite(scales))
                or heartbeat_interval_ms <= 0 or log_lag_scale <= 0):
            raise ValueError("invalid telemetry normalization settings")
        self.window_size = window_size
        self.heartbeat_interval_ms = float(heartbeat_interval_ms)
        self.log_lag_scale = float(log_lag_scale)
        self._events: dict[str, deque[_Event]] = defaultdict(
            lambda: deque(maxlen=self.window_size))
        self._last_received: dict[str, float] = {}
        self._last_observed: dict[str, float] = {}
        self._missed_runs: dict[str, int] = defaultdict(int)

    def observe(self, peer_id: str, timestamp_ms: float, *, received: bool = True,
                rtt_ms: float | None = 0.0, term_delta: int | None = 0, log_lag_delta: int | None = 0,
                witnesses_alive: int = 0, witnesses_queried: int = 0,
                local_health_lag_ms: float | None = 0.0,
                track_missing: bool = False, inter_arrival_ms: float | None = None) -> np.ndarray:
        numeric = [v for v in (rtt_ms, local_health_lag_ms) if v is not None]
        if not peer_id or not np.isfinite(timestamp_ms) or any(not np.isfinite(v) or v < 0 for v in numeric):
            raise ValueError("latencies must be non-negative")
        if (witnesses_alive < 0 or witnesses_queried < 0
                or witnesses_alive > witnesses_queried):
            raise ValueError("witness counts must satisfy 0 <= alive <= queried")
        last_observed = self._last_observed.get(peer_id)
        if last_observed is not None and timestamp_ms < last_observed:
            raise ValueError("peer timestamps must be monotonic")
        self._last_observed[peer_id] = float(timestamp_ms)
        previous = self._last_received.get(peer_id)
        interval = timestamp_ms - previous if received and previous is not None else None
        if inter_arrival_ms is not None:
            if not received or not np.isfinite(inter_arrival_ms) or inter_arrival_ms < 0:
                raise ValueError("invalid measured interval")
            interval = inter_arrival_ms
        if received:
            self._last_received[peer_id] = float(timestamp_ms)
            self._missed_runs[peer_id] = 0
        else:
            self._missed_runs[peer_id] += 1
        witness_fraction = (witnesses_alive / witnesses_queried
                            if witnesses_queried else None if track_missing else 0.0)
        event = _Event(interval, rtt_ms, received, self._missed_runs[peer_id],
                       None if term_delta is None else max(0, term_delta),
                       None if log_lag_delta is None else max(0, log_lag_delta),
                       witness_fraction, local_health_lag_ms)
        self._events[peer_id].append(event)
        return self.vector(peer_id)

    def vector(self, peer_id: str) -> np.ndarray:
        events = tuple(self._events.get(peer_id, ()))
        if not events:
            return np.zeros(10, dtype=np.float64)
        intervals = np.asarray([event.inter_arrival_ms for event in events
                                if event.inter_arrival_ms is not None], dtype=float)
        rtts = np.asarray([event.rtt_ms for event in events
                           if event.received and event.rtt_ms is not None], dtype=float)
        scale = self.heartbeat_interval_ms
        mean_interval = float(intervals.mean()) if intervals.size else 0.0
        std_interval = float(intervals.std()) if intervals.size else 0.0
        mean_rtt = float(rtts.mean()) if rtts.size else 0.0
        jitter = float(rtts.std()) if rtts.size else 0.0
        latest = events[-1]
        values = np.asarray([
            mean_interval / (2 * scale), std_interval / scale,
            mean_rtt / scale, jitter / scale,
            sum(not event.received for event in events) / len(events),
            latest.missed_run / self.window_size, (latest.term_delta or 0) / 5.0,
            (latest.log_lag_delta or 0) / self.log_lag_scale,
            latest.witness_fraction or 0.0, (latest.local_health_lag_ms or 0) / scale,
        ], dtype=np.float64)
        return np.clip(values, 0.0, 1.0)

    def observe_witnesses(self, peer_id: str, alive: int, queried: int) -> np.ndarray:
        """Attach a reply to the last observation without counting another heartbeat."""
        if not 0 <= alive <= queried or not queried:
            raise ValueError("invalid witness counts")
        self._events[peer_id][-1].witness_fraction = alive / queried
        return self.vector(peer_id)

    def availability(self, peer_id: str) -> list[bool]:
        events = self._events.get(peer_id)
        if not events:
            return [False] * 10
        intervals = sum(e.inter_arrival_ms is not None for e in events)
        rtts = sum(e.received and e.rtt_ms is not None for e in events)
        last = events[-1]
        return [intervals > 0, intervals > 1, rtts > 0, rtts > 1, True, True,
                last.term_delta is not None, last.log_lag_delta is not None,
                last.witness_fraction is not None, last.local_health_lag_ms is not None]

    def reset_peer(self, peer_id: str) -> None:
        self._events.pop(peer_id, None)
        self._last_received.pop(peer_id, None)
        self._last_observed.pop(peer_id, None)
        self._missed_runs.pop(peer_id, None)
