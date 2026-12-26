"""Use local UDP arrival times and matched AppendEntries acknowledgements."""
from collections import defaultdict

from src.core.types import MessageType, Role


class NativeTelemetry:
    def __init__(self, loop):
        self.loop = loop
        self.last, self.terms, self.requests = {}, {}, defaultdict(dict)
        self.gaps = set()
        self.arrived = None
        self.sequence = {}

    def sent(self, message, now):
        if message.msg_type is MessageType.HEARTBEAT and "request" in message.payload:
            requests = self.requests[message.receiver_id]
            requests[message.payload["request"]] = (message.term, now)
            if len(requests) > 64:
                del requests[next(iter(requests))]

    def receive(self, message):
        loop, node = self.loop, self.loop.node
        peer, body = message.sender_id, message.payload
        at = self.arrived if self.arrived is not None else loop.clock.now_ms
        self.arrived = None
        if message.term < node.current_term or message.msg_type not in (
                MessageType.HEARTBEAT, MessageType.HEARTBEAT_ACK):
            return
        sequence = body.get("request")
        if loop.store and (body.get("protocol") != 2 or type(sequence) is not int):
            return
        rtt = None
        if message.msg_type is MessageType.HEARTBEAT_ACK:
            request = self.requests[peer].pop(sequence, None)
            if not request or request[0] != message.term or node.role is not Role.LEADER:
                return
            rtt = at - request[1]
        order = (message.boot_id, message.term, sequence or 0)
        previous = self.sequence.get(peer, (-1, -1, -1))
        if order <= previous:
            return
        self.sequence[peer] = order
        self.observe(message, at, rtt, previous[0] == message.boot_id)

    def observe(self, message, at, rtt, same_boot):
        loop, node = self.loop, self.loop.node
        peer = message.sender_id
        now = loop.clock.now_ms
        interval = at - self.last[peer] if peer in self.last else None
        change = message.term - self.terms[peer] if peer in self.terms else None
        self.last[peer], self.terms[peer] = at, message.term
        self.gaps.discard(peer)
        # Window timestamps are local processing times. Raw socket arrival remains in the trace.
        lag = max(0., now - at)
        vector = loop.features.observe(peer, now, rtt_ms=rtt, term_delta=change,
                                       inter_arrival_ms=interval,
                                       log_lag_delta=max(0, len(node.log) - 1 - message.log_index),
                                       local_health_lag_ms=lag, track_missing=True)
        loop.event("observation", peer_id=peer, received=True, kind=message.msg_type.name,
                   boot=message.boot_id, arrival_ms=at, interval_ms=interval, rtt_ms=rtt,
                   lag_ms=lag, features=vector.tolist(), available=loop.features.availability(peer))
        if (loop.slow and same_boot and change == 0 and interval is not None
                and 1.1 * loop.heartbeat_ms <= interval <= 1.5 * loop.heartbeat_ms
                and peer not in loop.labeler.pending_suspicions):
            self.observe_slow(peer, message, vector, now)
        resolved = loop.labeler.observe_direct(now, peer, message.boot_id, message.log_index,
                                               heartbeat_delay_ms=interval, local_health_lag_ms=lag,
                                               jitter_ms=abs(interval - loop.heartbeat_ms)
                                               if interval is not None else 0.)
        if resolved:
            loop._train_and_log(resolved)

    def observe_slow(self, peer, message, vector, now):
        loop = self.loop
        loop.labeler.suspect(now, peer, vector, message.boot_id, message.log_index, loop.heartbeat_ms)
        loop._predict(peer, vector, False)
