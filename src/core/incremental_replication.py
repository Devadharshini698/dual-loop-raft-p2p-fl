"""Bounded AppendEntries replication for deterministic Raft simulations."""
from .types import LogEntry, MessageType, Role
from .raft_validation import parse_entries, parse_int


class IncrementalReplication:
    def __init__(self, batch_size=16):
        self.batch_size = batch_size
        self.next_index = {}
        self.match_index = {}
        self.requests = {}
        self.sequence = 0
        self.last_send = {}
        self.leader_barrier = False
        self.stable_retry_order = False
        self.double_retry_rotation = False
        self.retry_jitter_ms = 5.0
        self.heartbeat_coalesce_limit_ms = None

    def reset(self, peers, length):
        self.next_index = dict.fromkeys(peers, length)
        self.match_index = dict.fromkeys(peers, -1)
        self.requests = {peer: {} for peer in peers}
        self.last_send.clear()

    def payload(self, peer, log, commit, now=None):
        start = self.next_index[peer]
        entries = log[start:start+self.batch_size]
        self.last_send[peer] = (now, len(log), commit)
        self.sequence += 1
        seq = self.sequence
        pending = self.requests[peer]
        pending[seq] = (start, start+len(entries)-1)
        if len(pending) > 64:
            del pending[next(iter(pending))]
        return dict(replication=1, request=seq, prev_index=start-1,
                    prev_term=log[start-1].term if start else 0,
                    entries=[(e.term,e.value) for e in entries], leader_commit=commit)

    def acknowledge(self, peer, body):
        seq = body.get('request')
        if type(seq) is not int or peer not in self.requests:
            return None
        request = self.requests[peer].pop(seq, None)
        if request is None:
            return None
        start, end = request
        if body.get('success') is True and body.get('match_index') == end:
            self.match_index[peer] = max(self.match_index[peer], end)
            self.next_index[peer] = self.match_index[peer]+1
            return end
        if body.get('success') is False and self.next_index[peer] == start:
            self.next_index[peer] = max(self.match_index[peer]+1,start-1)
        return None


def append_batch(log, commit, body):
    """Return the matched index and commit after validating an entire batch."""
    prev, term, leader_commit = (body.get(k) for k in ('prev_index','prev_term','leader_commit'))
    seq = body.get('request')
    if any(type(v) is not int for v in (prev,term,leader_commit,seq)):
        return None
    if prev < -1 or prev >= len(log) or term < 0 or leader_commit < -1 or seq < 1:
        return None
    if (prev == -1 and term != 0) or (prev >= 0 and log[prev].term != term):
        return None
    raw = body.get('entries')
    if not isinstance(raw,list) or len(raw)>16:
        return None
    if any(not isinstance(e,(list,tuple)) or len(e)!=2 or type(e[0]) is not int or e[0]<0 for e in raw):
        return None
    entries = [LogEntry(e[0],e[1]) for e in raw]
    for offset,entry in enumerate(entries):
        index=prev+1+offset
        if index <= commit and log[index]!=entry:
            return None
    for offset,entry in enumerate(entries):
        index=prev+1+offset
        if index==len(log) or log[index]!=entry:
            log[index:]=entries[offset:]
            break
    matched=prev+len(entries)
    return matched,max(commit,min(leader_commit,matched))

def merge_full_log(log, commit, body):
    """Historical full-log merge retained for controlled baseline comparisons."""
    entries = parse_entries(body)
    leader_commit = parse_int(body, "leader_commit", -1, -1)
    if entries is None or leader_commit is None:
        return commit
    common = 0
    while common < min(len(log),len(entries)) and log[common] == entries[common]:
        common += 1
    if common < len(log) and common <= commit:
        return commit
    log[common:] = entries[common:]
    return max(commit, min(leader_commit,len(log)-1))


def receive_append(node, message):
    result = append_batch(node.log, node.commit_index, message.payload)
    node.role, node.leader_id = Role.FOLLOWER, message.sender_id
    node._reset_election_timer()
    if result is not None:
        matched, node.commit_index = result
    else:
        matched = -1
    node.network.send(node._message(message.sender_id, MessageType.HEARTBEAT_ACK,
                      dict(replication=1, request=message.payload.get("request"),
                           success=result is not None, match_index=matched)))

def log_payload(replication, peer, log, commit, now=None):
    if replication is not None:
        return replication.payload(peer,log,commit,now)
    return {"entries": [(e.term,e.value) for e in log], "leader_commit": commit}

def should_send_heartbeat(node,peer):
    if not node.coalesce_heartbeats or node.replication is None:
        return True
    previous=node.replication.last_send.get(peer)
    if previous is None or previous[0] is None:
        return True
    at,length,commit=previous
    limit = node.replication.heartbeat_coalesce_limit_ms
    window = node.heartbeat_interval_ms/2 if limit is None else min(limit, node.heartbeat_interval_ms/2)
    return (node.clock.now_ms-at >= window
            or length!=len(node.log) or commit!=node.commit_index)

def ensure_current_term_entry(node):
    """Commit an inherited suffix even when clients wait for its commit."""
    if not node.replication.leader_barrier or not node.log:
        return
    if node.commit_index == len(node.log)-1 or node.log[-1].term == node.current_term:
        return
    node.log.append(LogEntry(node.current_term,{"type":"raft_noop"}))
    index=len(node.log)-1
    node._acks[index]={node.node_id}
    if node.majority==1:
        node.commit_index=index
