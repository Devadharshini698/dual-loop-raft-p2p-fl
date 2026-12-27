"""Optional simulated PreVote and CheckQuorum baseline mechanisms.

These variants use ordinary network messages and never alter Raft vote or commit rules.
"""
from .types import MessageType, Role


def begin_election(node):
    node.role, node.leader_id = Role.CANDIDATE, None
    node.probes.clear()
    node.current_term += 1
    node.voted_for, node._votes = node.node_id, {node.node_id}
    node._reset_election_timer()
    if len(node._votes) >= node.majority:
        node._become_leader()
        return
    for peer in node.peers:
        node.network.send(node._message(peer, MessageType.VOTE_REQ))


def start_pre_vote(node):
    node._pre_vote_round += 1
    node._pre_vote_term = node.current_term + 1
    node._pre_votes = {node.node_id}
    node.pre_vote_attempts += 1
    node.protocol_events.append((node.clock.now_ms, "pre_vote_attempt", node._pre_vote_term))
    node._reset_election_timer()
    if node.majority == 1:
        begin_election(node)
        return
    for peer in node.peers:
        body = {"next_term": node._pre_vote_term, "round": node._pre_vote_round}
        node.network.send(node._message(peer, MessageType.PRE_VOTE_REQ, body))


def on_pre_vote_request(node, message):
    if not node.pre_vote:
        return
    next_term = message.payload.get("next_term")
    round_id = message.payload.get("round")
    fresh = (message.log_term, message.log_index) >= (
        node.log[-1].term if node.log else 0, len(node.log) - 1)
    recent = node.role is Role.LEADER or (
        node.leader_id not in (None, message.sender_id)
        and node.clock.now_ms - node._leader_contact_ms < node.quorum_window_ms)
    grant = (type(next_term) is int and next_term >= node.current_term + 1
             and type(round_id) is int and round_id >= 1 and fresh and not recent)
    body = {"granted": grant, "next_term": next_term, "round": round_id}
    node.network.send(node._message(message.sender_id, MessageType.PRE_VOTE_RESP, body))
    node.protocol_events.append((node.clock.now_ms, "pre_vote_reply", message.sender_id, grant))


def on_pre_vote_response(node, message):
    if not node.pre_vote:
        return
    if message.term > node.current_term:
        node._become_follower(message.term)
        return
    if (node.role is Role.LEADER or message.term != node.current_term
            or message.payload.get("next_term") != node._pre_vote_term
            or message.payload.get("round") != node._pre_vote_round):
        return
    if message.payload.get("granted") is True:
        node._pre_votes.add(message.sender_id)
    if len(node._pre_votes) >= node.majority:
        node._pre_votes.clear()
        node._pre_vote_round += 1
        node.pre_vote_successes += 1
        node.protocol_events.append((node.clock.now_ms, "pre_vote_quorum", message.sender_id))
        begin_election(node)


def note_leader_contact(node, message):
    if node.role is Role.FOLLOWER and node.leader_id == message.sender_id:
        node._leader_contact_ms = node.clock.now_ms
        node._pre_vote_round += 1
        node._pre_votes.clear()


def note_quorum_ack(node, peer):
    if node.check_quorum and node.role is Role.LEADER:
        node._quorum_acks[peer] = node.clock.now_ms


def check_majority_contact(node):
    if not node.check_quorum or node.role is not Role.LEADER:
        return True
    now = node.clock.now_ms
    active = 1 + sum(now - at < node.quorum_window_ms
                     for at in node._quorum_acks.values())
    node.quorum_observations.append((now, active))
    if now - node._leader_since_ms < node.quorum_window_ms or active >= node.majority:
        return True
    node.quorum_stepdowns += 1
    node.protocol_events.append((now, "check_quorum_stepdown", active))
    node.role, node.leader_id = Role.FOLLOWER, None
    node._heartbeat_epoch += 1
    node._quorum_acks.clear()
    node._reset_election_timer()
    return False


class RaftElection:
    """Election message handlers shared by all optional protocol variants."""

    def _on_vote_request(self, message):
        if message.term < self.current_term:
            self._send_vote(message.sender_id, False)
            return
        candidate_log = (message.log_term, message.log_index)
        local_log = (self.log[-1].term if self.log else 0, len(self.log) - 1)
        grant = self.voted_for in (None, message.sender_id) and candidate_log >= local_log
        if grant:
            self.voted_for = message.sender_id
            self._reset_election_timer()
        self._send_vote(message.sender_id, grant)

    def _send_vote(self, target, granted):
        reply = self._message(target, MessageType.VOTE_RESP, {"granted": granted})
        self.network.send(reply)

    def _on_vote_response(self, message):
        if self.role is not Role.CANDIDATE or message.term != self.current_term:
            return
        if message.payload.get("granted"):
            self._votes.add(message.sender_id)
        if len(self._votes) >= self.majority:
            self._become_leader()
