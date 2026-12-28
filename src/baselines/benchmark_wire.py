"""One byte accounting boundary for all benchmark messages."""
from collections import Counter
import json

from ..core.clock_network import VirtualClock
from ..core.raft_node import RaftNode
from ..core.streams import generator
from ..core.types import MessageType, Role
from ..recovery_trace import CountedNetwork
from .benchmark_config import HEARTBEAT, PEERS, profile


def encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf8")


def packet_size(message):
    body = message.payload.copy()
    if body.get("last_heard") == float("-inf"):
        body["last_heard"] = None
    packet = dict(sender=message.sender_id, receiver=message.receiver_id,
                  kind=message.msg_type.name, term=message.term, boot=message.boot_id,
                  index=message.log_index, log_term=message.log_term,
                  heard=message.peer_heard_map, payload=body)
    size = len(encode(packet)) + 28
    if message.msg_type is MessageType.ENCODER_REPORT:
        return 0, size, 0
    if body.get("study_kind") in ("client", "relay_first", "relay_second", "receipt_ack",
                                  "relay_ack_second", "relay_ack_first"):
        return 0, 0, size
    ml = sum(len(encode(entry)) for term, entry in body.get("entries", ())
             if isinstance(entry, dict) and entry.get("type") == "encoder_version")
    return size-ml, ml, 0


class Network(CountedNetwork):
    def __init__(self, clock, seed):
        super().__init__(clock, seed)
        self.elections = set()
        self.messages = Counter()
        self.sent = []
        self.category_bytes = Counter()
        self._seen_payloads = set()
        self._direct_keys = set()
        self.direct_retry_bytes = 0
        self.leaders = {}
        self.committed = {}

    def send(self, message):
        result = super().send(message)
        if self.records[-1].transmitted:
            protocol, ml, client = packet_size(message)
            self.messages[message.msg_type.name] += 1
            category = message.payload.get("study_kind", message.msg_type.name)
            self.category_bytes[category] += protocol + ml + client
            if category == "client":
                command = message.payload["command"]
                key = (message.sender_id, command["job"], command["round"],
                       command["base"], command["client"])
                if key in self._direct_keys:
                    self.direct_retry_bytes += client
                self._direct_keys.add(key)
            witness = message.msg_type in (MessageType.WITNESS_REQ, MessageType.WITNESS_RESP)
            body = message.payload
            entries = body.get("entries", ())
            retry_key = (message.sender_id, message.receiver_id, message.term,
                         message.msg_type.name, encode(entries)) if entries else None
            retry = retry_key in self._seen_payloads if retry_key is not None else False
            if retry_key is not None:
                self._seen_payloads.add(retry_key)
            self.sent.append((self.clock.now_ms, protocol, ml, client, witness, retry))
        return result

    def traffic(self, start=0):
        sums = [sum(row[i] for row in self.sent if row[0] >= start) for i in (1, 2, 3)]
        return dict(protocol_bytes=sums[0], ml_bytes=sums[1], application_bytes=sums[2],
                    total_bytes=sum(sums))

    def traffic_detail(self, start=0):
        rows = [row for row in self.sent if row[0] >= start]
        witness = sum(row[1] for row in rows if row[4])
        protocol = sum(row[1] for row in rows if not row[4])
        ml = sum(row[2] for row in rows)
        application = sum(row[3] for row in rows)
        return dict(protocol_bytes=protocol, witness_bytes=witness, ml_bytes=ml,
                    application_bytes=application, total_bytes=protocol+witness+ml+application,
                    repeated_entry_candidate_bytes=sum(sum(row[1:4]) for row in rows if row[5]))

    def verify(self, node):
        if node.role is Role.LEADER:
            old = self.leaders.setdefault(node.current_term, (node.node_id, self.clock.now_ms))
            if old[0] != node.node_id:
                raise AssertionError("two leaders in one term")
        for index in range(node.commit_index+1):
            previous = self.committed.setdefault(index, node.log[index])
            if previous != node.log[index]:
                raise AssertionError("committed-prefix conflict")


def cluster(seed, *, training=False, peers=PEERS, pre_vote=False, check_quorum=False):
    clock = VirtualClock()
    net = Network(clock, seed)
    for source in peers:
        for target in peers:
            if source != target:
                latency, jitter, loss = profile(seed, source, target)
                net.set_link(source, target, latency, jitter, 0. if training else loss)
    nodes = {i: RaftNode(i, [p for p in peers if p != i], clock, net,
                         generator(seed, "election", i), heartbeat_interval_ms=HEARTBEAT,
                         incremental=True, pre_vote=pre_vote, check_quorum=check_quorum) for i in peers}
    for node in nodes.values():
        node.replication.leader_barrier = True
        node.stop_crashed_heartbeats = True
        node.start()
    return net, nodes
