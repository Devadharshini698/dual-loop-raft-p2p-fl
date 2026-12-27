"""Optional consensus baseline regressions; all variants are off by default."""
from src.core.clock_network import SimNetwork, VirtualClock
from src.core.raft_node import RaftNode
from src.core.types import FaultEvent, FaultType, LogEntry, MessageType, Role


def cluster(pre_vote=False, check_quorum=False):
    clock = VirtualClock()
    net = SimNetwork(clock, 57001)
    peers = ("0", "1", "2")
    for source in peers:
        for target in peers:
            if source != target:
                net.set_link(source, target, 1, 0, 0)
    nodes = {p: RaftNode(p, [q for q in peers if q != p], clock, net,
                         heartbeat_interval_ms=40, pre_vote=pre_vote,
                         check_quorum=check_quorum) for p in peers}
    for node in nodes.values():
        node.start()
    clock.advance_to(650)
    return clock, net, nodes


def test_pre_vote_isolation_does_not_inflate_term():
    clock, net, nodes = cluster(pre_vote=True)
    leader = next(n for n in nodes.values() if n.role is Role.LEADER)
    isolated = next(n for n in nodes.values() if n is not leader)
    term = isolated.current_term
    for peer in isolated.peers:
        net.add_fault(FaultEvent(650, 1600, FaultType.LINK_DROP, (isolated.node_id, peer)))
    clock.advance_to(1300)
    assert isolated.pre_vote_attempts > 0
    assert isolated.current_term == term
    assert leader.current_term == term


def test_pre_vote_response_correlation_and_duplicate_quorum():
    clock, net, nodes = cluster(pre_vote=True)
    node = next(n for n in nodes.values() if n.role is not Role.LEADER)
    node._pre_vote_round, node._pre_vote_term = 7, node.current_term + 1
    node._pre_votes = {node.node_id}
    peer = nodes[node.peers[0]]
    reply = peer._message(node.node_id, MessageType.PRE_VOTE_RESP,
                          {"round": 6, "next_term": node._pre_vote_term, "granted": True})
    node.receive(reply)
    assert node.current_term == peer.current_term
    assert len(node._pre_votes) == 1
    reply.payload["round"] = 7
    node.receive(reply)
    node.receive(reply)
    assert node.current_term <= peer.current_term + 1
    assert len(node._votes) <= 2


def test_pre_vote_log_freshness_and_healthy_leader_protection():
    clock, net, nodes = cluster(pre_vote=True)
    leader = next(n for n in nodes.values() if n.role is Role.LEADER)
    follower = next(n for n in nodes.values() if n is not leader)
    captured = []
    candidate = next(n for n in nodes.values() if n not in (leader, follower))
    net.receivers[candidate.node_id] = captured.append
    request = candidate._message(follower.node_id, MessageType.PRE_VOTE_REQ,
                              {"next_term": follower.current_term + 1, "round": 1})
    follower.receive(request)
    clock.advance_to(clock.now_ms + 3)
    assert captured[-1].payload["granted"] is False
    follower._leader_contact_ms = float("-inf")
    follower.leader_id = None
    follower.log.append(LogEntry(follower.current_term + 1, "new"))
    follower.receive(request)
    clock.advance_to(clock.now_ms + 3)
    assert captured[-1].payload["granted"] is False


def test_check_quorum_steps_down_without_majority_and_keeps_vote():
    clock, net, nodes = cluster(check_quorum=True)
    leader = next(n for n in nodes.values() if n.role is Role.LEADER)
    term, vote = leader.current_term, leader.voted_for
    for peer in leader.peers:
        net.add_fault(FaultEvent(650, 1500, FaultType.LINK_DROP, (leader.node_id, peer)))
    clock.advance_to(1030)
    assert leader.quorum_stepdowns >= 1
    assert leader.role is not Role.LEADER
    assert leader.current_term == term and leader.voted_for == vote


def test_combined_recovers_after_leader_crash_and_restoration():
    clock, net, nodes = cluster(pre_vote=True, check_quorum=True)
    original = next(n for n in nodes.values() if n.role is Role.LEADER)
    net.crash_node(original.node_id)
    clock.advance_to(1450)
    assert any(n.role is Role.LEADER for n in nodes.values() if n is not original)
    net.reboot_node(original.node_id)
    clock.advance_to(1800)
    assert sum(n.role is Role.LEADER for n in nodes.values()) == 1
