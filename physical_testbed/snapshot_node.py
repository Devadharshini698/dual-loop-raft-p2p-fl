"""Opt-in compaction and atomic InstallSnapshot for physical Raft peers."""
import copy
from src.core.raft_node import Role
from src.core.types import MessageType
from .replication import IncrementalRaftNode
from .snapshot_log import SnapshotLog, validate_snapshot


class SnapshotRaftNode(IncrementalRaftNode):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.log = SnapshotLog(self.log)

    def compact(self, through=None):
        """Call on scheduler thread; only committed typed commands are compacted."""
        through = self.commit_index if through is None else through
        if through > self.commit_index:
            raise ValueError('cannot compact uncommitted entries')
        updated = self.log.compacted(through)
        self._replace_log(updated, self.commit_index)
        self._acks = {i: peers for i, peers in self._acks.items() if i > through}
        return copy.deepcopy(updated.snapshot)

    def _replace_log(self, updated, committed):
        old_log, old_commit = self.log, self.commit_index
        self.log, self.commit_index = updated, committed
        try:
            self._persist()
        except Exception:
            self.log, self.commit_index = old_log, old_commit
            raise

    def _send_append(self, peer):
        if self._next_index.get(peer, 0) > self.log.base:
            return super()._send_append(peer)
        self._request_sequence += 1
        sequence = self._request_sequence
        requests = self._requests.setdefault(peer, {})
        requests[sequence] = (-1, self.log.base)
        while len(requests) > 64:
            del requests[next(iter(requests))]
        payload = dict(protocol=2, request=sequence, snapshot=copy.deepcopy(self.log.snapshot))
        self.network.send(self._message(peer, MessageType.HEARTBEAT, payload))

    def _append_batch(self, body):
        prev = body.get('prev_index')
        if type(prev) is not int or prev < self.log.base:
            return None
        return super()._append_batch(body)

    def _on_heartbeat(self, message):
        if 'snapshot' not in message.payload:
            return super()._on_heartbeat(message)
        if message.term < self.current_term or message.payload.get('protocol') != 2:
            return
        try:
            validate_snapshot(message.payload['snapshot'])
        except (ValueError, TypeError, KeyError):
            return
        self.role, self.leader_id = Role.FOLLOWER, message.sender_id
        self._reset_election_timer()
        snapshot = message.payload['snapshot']
        self._install(snapshot)
        payload = dict(protocol=2, request=message.payload.get('request'), success=True,
                       match_index=snapshot['index'])
        self.network.send(self._message(message.sender_id, MessageType.HEARTBEAT_ACK, payload))

    def _install(self, snapshot):
        index = snapshot['index']
        if index <= self.commit_index:
            if index >= self.log.base and (self.log[index].term != snapshot['term']
                    or self.log.prefix_checksum(index) != snapshot['prefix_hash']):
                raise ValueError('snapshot conflicts with committed prefix')
            return  # Never roll back committed state for a delayed snapshot.
        suffix = []
        if index < len(self.log) and self.log[index].term == snapshot['term']:
            suffix = self.log[index+1:]
        self._replace_log(SnapshotLog(suffix, snapshot), index)

    def committed_values(self):
        values = []
        if self.log.snapshot and self.log.snapshot['state']['encoder'] is not None:
            encoder = self.log.snapshot['state']['encoder']
            values.append((encoder['index'], encoder['value']))
        values.extend((i, self.log[i].value)
                      for i in range(self.log.base+1, self.commit_index+1))
        return values

    @property
    def compacted_encoder_count(self):
        return self.log.snapshot['state']['encoder_count'] if self.log.snapshot else 0


def start_compaction(runtime, threshold):
    if threshold == 0:
        return
    last_error = [None]
    def tick():
        node = runtime.node
        if node.commit_index - node.log.base >= threshold:
            try:
                snapshot = node.compact()
                runtime.logger.write('log_compacted', runtime.clock.now_ms,
                                     snapshot_index=snapshot['index'], digest=snapshot['digest'])
                last_error[0] = None
            except (ValueError, OSError) as error:
                if str(error) != last_error[0]:
                    runtime.logger.write('compaction_rejected', runtime.clock.now_ms,
                                         reason=str(error))
                    last_error[0] = str(error)
        runtime.clock.call_later(1000, tick)
    runtime.clock.call_later(1000, tick)
