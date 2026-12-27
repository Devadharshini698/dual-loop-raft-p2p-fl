"""Small deterministic Raft state machine with witness metadata."""

from __future__ import annotations

from typing import Any

import numpy as np

from .clock_network import SimNetwork, VirtualClock
from .election_timing import election_timeout, heartbeat_allowed
from .incremental_replication import IncrementalReplication, merge_full_log, receive_append, log_payload, should_send_heartbeat, ensure_current_term_entry
from .raft_validation import parse_int, record_witness, valid_message
from .witnesses import WitnessRounds, witness_reply
from .streams import generator
from . import consensus_variants as variants
from .types import LogEntry, Message, MessageType, Role, TimeoutPlanner


class RaftNode(variants.RaftElection):
    """Raft safety core; timing advice affects election scheduling only."""

    def __init__(self, node_id: str, peers: list[str], clock: VirtualClock,
                 network: SimNetwork, rng: np.random.Generator | None = None,
                 timeout_planner: TimeoutPlanner | None = None,
                 heartbeat_interval_ms: float = 100.0, *, incremental: bool = True,
                 pre_vote: bool = False, check_quorum: bool = False) -> None:
        if not node_id or node_id in peers or len(set(peers)) != len(peers):
            raise ValueError("node membership must contain unique peers and exclude self")
        if heartbeat_interval_ms <= 0:
            raise ValueError("heartbeat_interval_ms must be positive")
        self.node_id, self.peers = node_id, tuple(peers)
        self.clock, self.network = clock, network
        self.rng = rng if rng is not None else generator(getattr(network, "seed", 0), "election", node_id)
        self.timeout_planner = timeout_planner
        self.heartbeat_interval_ms = heartbeat_interval_ms
        self.role, self.current_term = Role.FOLLOWER, 0
        self.voted_for: str | None = None
        self.leader_id: str | None = None
        self.boot_id = network.boot_ids.get(node_id, 0)
        self.log: list[LogEntry] = []
        self.commit_index = -1
        self.peer_heard_map: dict[str, float] = {}
        self.witness_maps: dict[str, dict[str, float]] = {}
        self.probes = WitnessRounds(self)
        self._votes: set[str] = set()
        self._acks: dict[int, set[str]] = {}
        self._election_epoch = 0
        self._heartbeat_epoch = 0
        self.pre_vote, self.check_quorum = pre_vote, check_quorum
        self.quorum_window_ms = max(300., 3 * heartbeat_interval_ms)
        self._pre_vote_round, self._pre_vote_term = 0, 0
        self._pre_votes: set[str] = set()
        self._leader_contact_ms = float("-inf")
        self._leader_since_ms = 0.
        self._quorum_acks: dict[str, float] = {}
        self.pre_vote_attempts, self.pre_vote_successes, self.quorum_stepdowns = 0, 0, 0
        self.protocol_events = []
        self.quorum_observations: list[tuple[float, int]] = []
        self.replication = IncrementalReplication() if incremental else None
        self.stagger_retries = False
        self.stop_crashed_heartbeats = False
        self.coalesce_heartbeats = False
        network.register(node_id, self.receive, self.on_reboot)

    @property
    def majority(self) -> int:
        return (len(self.peers) + 1) // 2 + 1

    def start(self) -> None:
        self._reset_election_timer()

    def receive(self, message: Message) -> None:
        if not valid_message(message, self.node_id, self.peers):
            return
        if message.msg_type is MessageType.WITNESS_RESP and isinstance(self.network, SimNetwork):
            if not self.probes.accept(message):
                return
        if (message.term > self.current_term and message.msg_type not in
                (MessageType.WITNESS_REQ, MessageType.PRE_VOTE_REQ, MessageType.PRE_VOTE_RESP)):
            self._become_follower(message.term)
        if message.term < self.current_term and message.msg_type in (MessageType.HEARTBEAT, MessageType.MODEL_SYNC):
            return
        self.peer_heard_map[message.sender_id] = self.clock.now_ms
        self.probes.seen_boot[message.sender_id] = message.boot_id
        self.witness_maps[message.sender_id] = dict(message.peer_heard_map)
        handlers = {
            MessageType.HEARTBEAT: self._on_heartbeat,
            MessageType.HEARTBEAT_ACK: self._on_heartbeat_ack,
            MessageType.VOTE_REQ: self._on_vote_request,
            MessageType.VOTE_RESP: self._on_vote_response,
            MessageType.PRE_VOTE_REQ: lambda msg: variants.on_pre_vote_request(self, msg),
            MessageType.PRE_VOTE_RESP: lambda msg: variants.on_pre_vote_response(self, msg),
            MessageType.WITNESS_REQ: self._on_witness_request,
            MessageType.WITNESS_RESP: self._on_witness_response,
            MessageType.MODEL_SYNC: self._on_model_sync,
        }
        handlers[message.msg_type](message)
        if message.msg_type in (MessageType.HEARTBEAT, MessageType.MODEL_SYNC):
            variants.note_leader_contact(self, message)

    def propose(self, value: Any) -> int:
        if self.role is not Role.LEADER:
            raise RuntimeError("only the leader can propose")
        self.log.append(LogEntry(self.current_term, value))
        index = len(self.log) - 1
        self._acks[index] = {self.node_id}
        if self.majority == 1:
            self.commit_index = index
        self._broadcast_log()
        return index

    def query_witnesses(self, target_peer_id: str, k: int = 3) -> bool:
        return self.probes.query(target_peer_id, k)

    def on_reboot(self, boot_id: int) -> None:
        self.boot_id = boot_id
        self.role, self.leader_id = Role.FOLLOWER, None
        self._votes.clear()
        self._pre_vote_round += 1
        self._pre_votes.clear()
        self.peer_heard_map.clear()
        self.witness_maps.clear()
        self.probes.clear()
        self.probes.seen_boot.clear()
        self._reset_election_timer()

    def schedule_follower_timeout(self, leader_id: str, term: int, delay_ms: float) -> None:
        """Apply one advisory timer only while the suspected leadership still matches."""
        if self.role is Role.FOLLOWER and self.current_term == term and self.leader_id == leader_id:
            self._reset_election_timer(delay_ms)

    def _reset_election_timer(self, timeout: float | None = None) -> None:
        self._election_epoch += 1
        epoch = self._election_epoch
        if timeout is None:
            timeout = election_timeout(self)
        timeout = max(1.0, float(timeout))
        self.clock.call_later(timeout, lambda e=epoch: self._on_election_timeout(e))

    def _on_election_timeout(self, epoch: int) -> None:
        if epoch != self._election_epoch or self.node_id in self.network.crashed:
            return
        if self.role is Role.LEADER:
            return
        if self.pre_vote:
            variants.start_pre_vote(self)
        else:
            variants.begin_election(self)

    def _become_leader(self) -> None:
        self.role, self.leader_id = Role.LEADER, self.node_id
        self._pre_vote_round += 1
        self._leader_since_ms = self.clock.now_ms
        self._quorum_acks.clear()
        self._acks.clear()
        if self.replication is not None:
            self.replication.reset(self.peers, len(self.log))
            ensure_current_term_entry(self)
        self._election_epoch += 1
        self._heartbeat_epoch += 1
        self._send_heartbeats(self._heartbeat_epoch)

    def _become_follower(self, term: int) -> None:
        self.probes.clear()
        self._pre_vote_round += 1
        self._pre_votes.clear()
        self.current_term, self.role = term, Role.FOLLOWER
        self.voted_for, self.leader_id = None, None
        self._votes.clear()
        self._heartbeat_epoch += 1
        self._reset_election_timer()

    def _send_heartbeats(self, epoch: int) -> None:
        if not heartbeat_allowed(self, epoch):
            return
        if not variants.check_majority_contact(self):
            return
        for peer in self.peers:
            if not should_send_heartbeat(self, peer):
                continue
            self.network.send(self._message(peer, MessageType.HEARTBEAT,
                                            log_payload(self.replication, peer, self.log, self.commit_index, self.clock.now_ms)))
        self.clock.call_later(self.heartbeat_interval_ms,
                              lambda e=epoch: self._send_heartbeats(e))

    def _on_heartbeat(self, message: Message) -> None:
        if message.term < self.current_term:
            return
        if self.replication is not None:
            if message.payload.get("replication") == 1:
                receive_append(self, message)
            return
        if self.role is not Role.FOLLOWER or self.leader_id != message.sender_id:
            self.role = Role.FOLLOWER
        self.leader_id = message.sender_id
        self._reset_election_timer()
        self._merge_leader_log(message)
        ack = self._message(message.sender_id, MessageType.HEARTBEAT_ACK,
                            {"match_index": len(self.log) - 1})
        self.network.send(ack)

    def _on_heartbeat_ack(self, message: Message) -> None:
        if self.role is not Role.LEADER or message.term != self.current_term:
            return
        if message.payload.get("replication") == 1:
            if self.replication is None:
                return
            correlated = message.payload.get("request") in self.replication.requests.get(message.sender_id, {})
            parsed = self.replication.acknowledge(message.sender_id, message.payload)
        elif self.replication is None:
            parsed = parse_int(message.payload, "match_index", -1, -1)
        else:
            return
        if parsed is None:
            if self.replication is not None and correlated:
                variants.note_quorum_ack(self, message.sender_id)
            return
        variants.note_quorum_ack(self, message.sender_id)
        match_index = min(parsed, len(self.log) - 1)
        for index in range(self.commit_index + 1, match_index + 1):
            self._acks.setdefault(index, {self.node_id}).add(message.sender_id)
            if len(self._acks[index]) >= self.majority and self.log[index].term == self.current_term:
                self.commit_index = index

    def _broadcast_log(self) -> None:
        for peer in self.peers:
            self.network.send(self._message(peer, MessageType.MODEL_SYNC,
                                            log_payload(self.replication, peer, self.log, self.commit_index, self.clock.now_ms)))

    def _on_model_sync(self, message: Message) -> None:
        self._on_heartbeat(message)

    def _merge_leader_log(self, message: Message) -> None:
        self.commit_index = merge_full_log(self.log, self.commit_index, message.payload)

    def _on_witness_request(self, message: Message) -> None:
        witness_reply(self, message)

    def _on_witness_response(self, message: Message) -> None:
        record_witness(self, message)

    def _message(self, target: str, kind: MessageType,
                 payload: dict[str, Any] | None = None) -> Message:
        last_term = self.log[-1].term if self.log else 0
        return Message(self.node_id, target, self.current_term, kind, self.boot_id,
                       len(self.log) - 1, last_term, dict(self.peer_heard_map), payload or {})
