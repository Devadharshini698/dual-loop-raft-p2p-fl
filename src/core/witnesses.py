"""Correlate simulated witness evidence to a single observer, target and probe."""
from .streams import generator
from .types import MessageType
from .raft_validation import parse_timestamp


class WitnessRounds:
    def __init__(self, node):
        self.node = node
        self.rng = generator(getattr(node.network, "seed", 0), "witness_choice", node.node_id)
        self.number = 0
        self.requests = {}
        self.replies = {}
        self.seen_boot = {}
        self.target_boots = {}

    def query(self, target, k):
        node = self.node
        candidates = [peer for peer in node.peers if peer != target]
        if not candidates or k < 1:
            return False
        count = min(k, len(candidates))
        chosen = [str(peer) for peer in self.rng.choice(candidates, size=count, replace=False)]
        now = node.clock.now_ms
        threshold = now - 2 * node.heartbeat_interval_ms
        old = self.requests.get(target)
        previous = self.replies.get(target, {}) if self._current(old, threshold) else {}
        votes = sum(peer in previous and previous[peer] >= threshold for peer in chosen)
        self.number += 1
        self.requests[target] = (self.number, node.current_term, node.boot_id, now, set(chosen))
        self.replies[target] = {}
        self.target_boots[target] = {}
        for peer in chosen:
            body = {"target": target, "probe_id": self.number}
            node.network.send(node._message(peer, MessageType.WITNESS_REQ, body))
        return votes >= count // 2 + 1

    def accept(self, message):
        node = self.node
        target = message.payload.get("target")
        if not isinstance(target, str) or target not in self.requests:
            return False
        number, term, boot, sent, expected = self.requests[target]
        now = node.clock.now_ms
        heard = parse_timestamp(message.payload, "last_heard")
        if (type(message.payload.get("probe_id")) is not int or message.payload.get("probe_id") != number
                or term != node.current_term or message.payload.get("observer_boot", boot) != boot
                or boot != node.boot_id or message.term != term or message.sender_id not in expected
                or now - sent > 2 * node.heartbeat_interval_ms or heard is None or heard > now):
            return False
        expected.remove(message.sender_id)
        self.replies[target][message.sender_id] = heard
        self.target_boots[target][message.sender_id] = message.payload.get("target_boot_id")
        return True

    def fresh(self, target, last_direct, boot):
        now = self.node.clock.now_ms
        window = 2 * self.node.heartbeat_interval_ms
        if not self._current(self.requests.get(target), now - window):
            return set()
        return {peer for peer, heard in self.replies.get(target, {}).items()
                if last_direct < heard <= now and now - heard <= window
                and self.target_boots[target].get(peer) == boot}

    def _current(self, request, threshold):
        return (request is not None and request[1:3] == (self.node.current_term, self.node.boot_id)
                and request[3] >= threshold)

    def clear(self):
        self.requests.clear()
        self.replies.clear()
        self.target_boots.clear()


def witness_reply(node, message):
    target = message.payload.get("target")
    if not isinstance(target, str) or target not in node.peers:
        return
    heard = node.peer_heard_map.get(target, float("-inf"))
    payload = {"target": target, "last_heard": heard, "probe_id": message.payload.get("probe_id"),
               "observer_boot": message.boot_id, "target_boot_id": node.probes.seen_boot.get(target)}
    node.network.send(node._message(message.sender_id, MessageType.WITNESS_RESP, payload))
