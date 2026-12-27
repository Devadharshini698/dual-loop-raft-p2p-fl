"""Bounded, two-hop contribution forwarding through an existing Raft peer."""
from collections import Counter
from hashlib import sha256

from ..core.types import MessageType, Role
from .benchmark_wire import encode


def identity(command):
    return (command["job"], command["round"], command["base"], command["client"])


def digest(command):
    return sha256(encode(command)).hexdigest()


class ContributionRelay:
    def __init__(self, work):
        self.work = work
        self.first_direct = {}
        self.queried, self.attempted, self.confirmed = set(), set(), set()
        self.routes = {}
        self.client_routes = {}
        self.paths = {}
        self.committed_keys = set()
        self.counts = Counter()
        self.events = []

    def confirmed_key(self, peer):
        command = self.work.updates.get(peer)
        return command is not None and identity(command) in self.confirmed

    def direct(self, peer, leader, command):
        if not self.work.method.delivery_ack:
            return
        if self.work.updates.get(peer) != command:
            return
        key = identity(command)
        self.first_direct.setdefault(key, self.work.clock.now_ms)
        if self.work.method.relay_mode == "none" or key in self.queried:
            return
        node, now = self.work.nodes[peer], self.work.clock.now_ms
        if now - self.first_direct[key] < 80 or node.role is not Role.FOLLOWER:
            return
        if node.leader_id != leader or node.probes.seen_boot.get(leader) is None:
            return
        ungated = self.work.method.relay_mode in ("generic_ungated", "local")
        if not ungated:
            node.query_witnesses(leader, 3)
            if leader not in node.probes.requests:
                return
        request = node.probes.requests.get(leader)
        self.queried.add(key)
        self.counts["opportunities"] += 1
        context = (peer, leader, node.current_term, node.probes.seen_boot[leader],
                   None if ungated else request[0], key)
        self.work.clock.call_later(40, lambda: self.try_forward(context))

    def try_forward(self, context):
        peer, leader, term, boot, number, key = context
        work, now = self.work, self.work.clock.now_ms
        node = work.nodes[peer]
        if (key in self.attempted or key in self.confirmed or work.finished is not None
                or node.role is not Role.FOLLOWER or node.current_term != term
                or node.leader_id != leader or node.probes.seen_boot.get(leader) != boot):
            return self._event("ineligible_context", peer=peer)
        request = node.probes.requests.get(leader) if number is not None else None
        if number is not None and (not request or request[0] != number or now - request[3] > 80):
            return self._event("stale_probe", peer=peer)
        fresh = self.fresh(node, leader, boot, request[3], now) if request else []
        if number is not None and not fresh:
            return self._event("missing_fresh_witness", peer=peer)
        choices = sorted(p for p in node.peers if p != leader)
        mode = work.method.relay_mode
        if mode == "witness":
            witness = fresh[0][1]
        elif mode == "evidence_matched":
            witness = sorted(peer for _, peer in fresh)[0]
        elif mode == "local":
            witness = max(choices, key=lambda p: (node.peer_heard_map.get(p, float("-inf")), p))
        else:
            witness = choices[0]
        command = work.updates.get(peer)
        if command is None or identity(command) != key:
            return self._event("missing_contribution", peer=peer)
        self.attempted.add(key)
        self.client_routes[key] = witness
        self.counts["attempts"] += 1
        body = dict(study_kind="relay_first", leader=leader, leader_boot=boot,
                    original=peer, witness=witness, command=command, digest=digest(command))
        node.network.send(node._message(witness, MessageType.MODEL_SYNC, body))
        self._event("relay_attempt", peer=peer, witness=witness, leader=leader, key=key,
                    eligible=len(fresh), candidates=len(choices), mode=mode)

    def fresh(self, node, leader, boot, sent, now):
        window = 2 * node.heartbeat_interval_ms
        replies = node.probes.replies.get(leader, {})
        boots = node.probes.target_boots.get(leader, {})
        return sorted(((-heard, peer) for peer, heard in replies.items()
                       if sent-window <= heard <= now and now-heard <= window
                       and boots.get(peer) == boot))

    def handle(self, node, message):
        kind = message.payload.get("study_kind")
        if kind == "relay_first":
            self.first_hop(node, message)
        elif kind == "relay_second":
            self.second_hop(node, message)
        elif kind == "relay_ack_second":
            self.ack_witness(node, message)
        elif kind in ("receipt_ack", "relay_ack_first"):
            self.ack_client(node, message)

    def valid_contribution(self, message):
        body = message.payload
        command = body.get("command")
        if not isinstance(command, dict):
            return False
        try:
            return (command.get("client") == body.get("original")
                    and all(k in command for k in ("job", "round", "base", "client"))
                    and body.get("digest") == digest(command))
        except (TypeError, ValueError):
            return False

    def first_hop(self, node, message):
        body = message.payload
        leader = body.get("leader")
        if (node.node_id != body.get("witness") or node.node_id == leader
                or message.sender_id != body.get("original") or node.role is not Role.FOLLOWER
                or node.leader_id != leader or node.current_term != message.term
                or node.probes.seen_boot.get(leader) != body.get("leader_boot")
                or not self.valid_contribution(message)):
            return self._reject("first_hop_rejected", node.node_id)
        forward = dict(body, study_kind="relay_second")
        node.network.send(node._message(leader, MessageType.MODEL_SYNC, forward))
        self.counts["first_hop_delivered"] += 1
        self._event("first_hop_delivered", peer=body["original"], witness=node.node_id)

    def second_hop(self, node, message):
        body = message.payload
        if (node.role is not Role.LEADER or node.node_id != body.get("leader")
                or message.sender_id != body.get("witness") or node.current_term != message.term
                or node.boot_id != body.get("leader_boot") or not self.valid_contribution(message)):
            return self._reject("second_hop_rejected", node.node_id)
        self.counts["second_hop_delivered"] += 1
        self._event("second_hop_delivered", peer=body["original"], witness=message.sender_id)
        try:
            status = self.work.receive(node, body["command"], message.term, via=message.sender_id)
        except (ValueError, KeyError, TypeError):
            return self._reject("contribution_rejected", node.node_id)
        if status == "pending":
            self.counts["accepted_or_pending"] += 1

    def record_route(self, node, command, via):
        key = identity(command)
        paths = self.paths.setdefault(key, set())
        was_race = len(paths) > 1
        paths.add(via or "direct")
        if len(paths) > 1 and not was_race:
            self.counts["direct_relay_races"] += 1
        self.routes.setdefault((node.node_id, key), via)

    def committed(self, node, command, index):
        if not self.work.method.delivery_ack or command.get("type") != "fl_update":
            return
        key = identity(command)
        via = self.routes.get((node.node_id, key))
        if key not in self.committed_keys:
            self.committed_keys.add(key)
            self.counts["accepted_relayed" if via else "accepted_direct"] += 1
            self._event("committed_update", peer=command["client"], via=via, index=index)
        self.send_ack(node, command, index, via)

    def ack_committed(self, node, command, via):
        for index, entry in enumerate(node.log[:node.commit_index+1]):
            if entry.value == command:
                self.send_ack(node, command, index, via)
                return

    def send_ack(self, node, command, index, via):
        body = dict(study_kind="receipt_ack" if via is None else "relay_ack_second",
                    leader=node.node_id, original=command["client"], key=identity(command),
                    digest=digest(command), committed_index=index)
        node.network.send(node._message(via or command["client"], MessageType.MODEL_SYNC, body))
        self._event("ack_sent", peer=command["client"], via=via, index=index)

    def ack_witness(self, node, message):
        body = message.payload
        if (node.node_id == body.get("original") or message.sender_id != body.get("leader")
                or node.leader_id != message.sender_id or node.current_term != message.term):
            return self._reject("ack_witness_rejected", node.node_id)
        forward = dict(body, study_kind="relay_ack_first")
        node.network.send(node._message(body["original"], MessageType.MODEL_SYNC, forward))
        self._event("ack_forwarded", peer=body["original"], via=node.node_id)

    def ack_client(self, node, message):
        body = message.payload
        command = self.work.updates.get(node.node_id)
        expected = message.sender_id if body.get("study_kind") == "receipt_ack" else body.get("leader")
        route = self.client_routes.get(identity(command)) if command else None
        if (command is None or body.get("original") != node.node_id
                or expected != node.leader_id or message.term != node.current_term
                or (body.get("study_kind") == "relay_ack_first" and message.sender_id != route)
                or tuple(body.get("key", ())) != identity(command)
                or body.get("digest") != digest(command)):
            return self._reject("ack_client_rejected", node.node_id)
        self.confirmed.add(identity(command))
        self.counts["ack_delivered"] += 1
        self._event("ack_delivered", peer=node.node_id, via=message.sender_id)

    def _reject(self, reason, peer):
        self.counts[reason] += 1
        self._event(reason, peer=peer)

    def _event(self, kind, **fields):
        self.events.append(dict(kind=kind, at=self.work.clock.now_ms, **fields))

    def report(self):
        attempts = self.counts["attempts"]
        return dict(counts=dict(self.counts), attempts=attempts,
                    failed=max(0, attempts-self.counts["second_hop_delivered"]),
                    confirmed=len(self.confirmed), events=self.events)
