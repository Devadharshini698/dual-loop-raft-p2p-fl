"""Bounded AppendEntries batches for homogeneous physical clusters.

Log compaction/snapshot installation are intentionally not implied by batching.
"""
import json
from src.core.raft_node import RaftNode, Role
from src.core.types import LogEntry, MessageType
from .transport import encode_message


class IncrementalRaftNode(RaftNode):
    batch_entries = 16
    max_entry_bytes = 32_000

    def __init__(self, *args, **kwargs):
        self._next_index = {}
        self._match_index = {}
        self._requests = {}
        self._request_sequence = 0
        kwargs["incremental"] = False
        super().__init__(*args, **kwargs)

    def _persist(self):
        """Override in the durable physical adapter before acknowledgement."""

    def propose(self, value):
        self.validate_proposal(value)
        return super().propose(value)

    def validate_proposal(self, value):
        encoded = json.dumps(value, allow_nan=False, ensure_ascii=True).encode()
        if len(encoded) > self.max_entry_bytes:
            raise ValueError('proposal exceeds 32000-byte entry limit')

    def _become_leader(self):
        self._acks.clear()
        self._next_index = dict.fromkeys(self.peers, 0)
        self._match_index = dict.fromkeys(self.peers, -1)
        self._requests.clear()
        super()._become_leader()

    def _send_heartbeats(self, epoch):
        if epoch != self._heartbeat_epoch or self.role is not Role.LEADER:
            return
        self._broadcast_log()
        self.clock.call_later(self.heartbeat_interval_ms,
                              lambda: self._send_heartbeats(epoch))

    def _broadcast_log(self):
        for peer in self.peers:
            self._send_append(peer)

    def _send_append(self, peer):
        start = self._next_index.get(peer, 0)
        entries = self.log[start:start + self.batch_entries]
        self._request_sequence += 1
        sequence = self._request_sequence
        body = dict(protocol=2, request=sequence, prev_index=start - 1,
                    prev_term=self.log[start - 1].term if start else 0,
                    leader_commit=self.commit_index)
        while True:
            body['entries'] = [(entry.term, entry.value) for entry in entries]
            message = self._message(peer, MessageType.HEARTBEAT, body)
            try:
                encode_message(message)
                break
            except ValueError:
                if not entries:
                    raise
                entries = entries[:-1]
        requests = self._requests.setdefault(peer, {})
        requests[sequence] = (start, start + len(entries) - 1)
        while len(requests) > 64:
            del requests[next(iter(requests))]
        self.network.send(message)

    def _on_heartbeat(self, message):
        body = message.payload
        if message.term < self.current_term or body.get('protocol') != 2:
            return
        self.role, self.leader_id = Role.FOLLOWER, message.sender_id
        self._reset_election_timer()
        matched = self._append_batch(body)
        if matched is not None:
            self._persist()
        reply = dict(protocol=2, request=body.get('request'), success=matched is not None,
                     match_index=matched if matched is not None else -1)
        floor = getattr(self.log, 'base', -1)
        reply.update(compacted_index=floor, compacted_term=self.log[floor].term if floor >= 0 else 0)
        self.network.send(self._message(message.sender_id, MessageType.HEARTBEAT_ACK, reply))

    def _append_batch(self, body):
        prev, term, commit = (body.get(key) for key in ('prev_index', 'prev_term', 'leader_commit'))
        if any(type(value) is not int for value in (prev, term, commit)):
            return None
        if prev < -1 or prev >= len(self.log) or term < 0 or commit < -1:
            return None
        if (prev == -1 and term != 0) or (prev >= 0 and self.log[prev].term != term):
            return None
        raw = body.get('entries')
        if not isinstance(raw, list) or len(raw) > self.batch_entries:
            return None
        if any(not isinstance(e, (list, tuple)) or len(e) != 2
               or type(e[0]) is not int or e[0] < 0 for e in raw):
            return None
        entries = [LogEntry(e[0], e[1]) for e in raw]
        for offset, entry in enumerate(entries):
            index = prev + 1 + offset
            if index < len(self.log) and self.log[index] != entry and index <= self.commit_index:
                return None
        for offset, entry in enumerate(entries):
            index = prev + 1 + offset
            if index == len(self.log) or self.log[index] != entry:
                self.log[index:] = entries[offset:]
                break
        matched = prev + len(entries)
        self.commit_index = max(self.commit_index, min(commit, matched))
        return matched

    def _on_heartbeat_ack(self, message):
        if self.role is not Role.LEADER or message.term != self.current_term:
            return
        body, peer = message.payload, message.sender_id
        sequence = body.get('request')
        if body.get('protocol') != 2 or type(sequence) is not int:
            return
        request = self._requests.get(peer, {}).pop(sequence, None)
        if request is None:
            return
        start, end = request
        if body.get('success') is True and body.get('match_index') == end:
            self._match_index[peer] = max(self._match_index.get(peer, -1), end)
            self._next_index[peer] = self._match_index[peer] + 1
            super()._on_heartbeat_ack(message)
        elif body.get('success') is False and self._next_index.get(peer, 0) == start:
            floor, term = body.get('compacted_index', -1), body.get('compacted_term')
            if (type(floor) is int and start <= floor < len(self.log)
                    and floor >= getattr(self.log, 'base', -1) and self.log[floor].term == term):
                self._next_index[peer] = floor + 1
            else:
                self._next_index[peer] = max(self._match_index.get(peer, -1) + 1, start - 1)
