import numpy as np
import pytest
from physical_testbed.replication import IncrementalRaftNode
from physical_testbed.transport import encode_message
from src.core.clock_network import SimNetwork, VirtualClock
from src.core.raft_node import Role
from src.core.types import LogEntry
from src.core.types import MessageType


def cluster():
    clock = VirtualClock()
    network = SimNetwork(clock, 23)
    nodes = [IncrementalRaftNode(str(i), [str(j) for j in range(3) if j != i],
                                clock, network, np.random.default_rng(i)) for i in range(3)]
    for node in nodes:
        node.start()
    clock.advance_to(1000)
    return clock, network, nodes


def test_log_larger_than_udp_limit_replicates_in_bounded_batches():
    clock, network, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    original = network.send
    sizes = []
    def measured(message):
        sizes.append(len(encode_message(message)))
        return original(message)
    network.send = measured
    for i in range(80):
        leader.propose({'i': i, 'data': 'x' * 1500})
    clock.advance_to(5000)
    assert max(sizes) <= 60000
    assert all(n.commit_index == 79 and n.log == leader.log for n in nodes)


def test_batch_conflicts_cannot_replace_committed_prefix():
    _, _, nodes = cluster()
    node = nodes[0]
    node.log = [LogEntry(1, 'committed'), LogEntry(1, 'uncommitted')]
    node.commit_index = 0
    body = dict(prev_index=-1, prev_term=0, leader_commit=1, entries=[(2, 'bad')])
    assert node._append_batch(body) is None
    assert node.log[0].value == 'committed'
    body.update(prev_index=0, prev_term=1, entries=[(2, 'replacement')])
    assert node._append_batch(body) == 1
    assert node.log[1].value == 'replacement'


def test_empty_batch_does_not_ack_unmatched_suffix():
    _, _, nodes = cluster()
    node = nodes[0]
    node.log = [LogEntry(1, 'a'), LogEntry(2, 'unmatched')]
    node.commit_index = -1
    assert node._append_batch(dict(prev_index=0, prev_term=1,
                                   leader_commit=1, entries=[])) == 0
    assert node.commit_index == 0


def test_oversized_proposal_rejected_before_log_mutation():
    _, _, nodes = cluster()
    node = next(n for n in nodes if n.role is Role.LEADER)
    with pytest.raises(ValueError):
        node.propose('x' * 33000)
    assert not node.log


def test_delayed_failure_ack_cannot_regress_successful_progress():
    _, _, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    peer = next(n for n in nodes if n is not leader)
    leader.log = [LogEntry(leader.current_term, 'x')]
    leader._requests[peer.node_id] = {100: (0, 0), 101: (0, 0)}
    success = peer._message(leader.node_id, MessageType.HEARTBEAT_ACK,
                           dict(protocol=2, request=101, success=True, match_index=0))
    leader._on_heartbeat_ack(success)
    failure = peer._message(leader.node_id, MessageType.HEARTBEAT_ACK,
                           dict(protocol=2, request=100, success=False, match_index=-1))
    leader._on_heartbeat_ack(failure)
    assert leader._next_index[peer.node_id] == 1


def test_loss_and_leader_crash_preserve_committed_prefix():
    clock, network, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    for i in range(40):
        leader.propose(i)
    clock.advance_to(3000)
    committed = list(leader.log[:leader.commit_index + 1])
    assert len(committed) == 40
    network.default_link.loss_ratio = 0.15
    network.crash_node(leader.node_id)
    clock.advance_to(6000)
    active = [n for n in nodes if n.node_id != leader.node_id]
    successor = next(n for n in active if n.role is Role.LEADER)
    successor.propose('after-failure')
    clock.advance_to(9000)
    assert all(n.log[:40] == committed and n.commit_index == 40 for n in active)


def test_consecutive_leader_crashes_keep_committed_prefix_and_reject_old_append():
    clock, network, nodes = cluster()
    leaders = []
    for cycle in range(3):
        leader = next(n for n in nodes if n.role is Role.LEADER and n.node_id not in network.crashed)
        leader.propose(f"committed-{cycle}")
        clock.advance_to(clock.now_ms + 500)
        assert all(n.log[:cycle + 1] == leader.log[:cycle + 1] for n in nodes)
        leaders.append((leader, leader.current_term))
        if cycle == 2:
            break
        old, term = leaders[-1]
        target = next(n for n in nodes if n is not old)
        delayed = old._message(target.node_id, MessageType.HEARTBEAT,
                               dict(protocol=2, request=999, prev_index=-1, prev_term=0,
                                    leader_commit=-1, entries=[(term, "old")]))
        network.crash_node(old.node_id)
        clock.advance_to(clock.now_ms + 500)
        successor = next(n for n in nodes if n.role is Role.LEADER and n.node_id not in network.crashed)
        assert successor.current_term > term
        snapshot = list(target.log), target.current_term, target._election_epoch
        target.receive(delayed)
        target.receive(delayed)
        assert (target.log, target.current_term, target._election_epoch) == snapshot
        network.reboot_node(old.node_id)
        clock.advance_to(clock.now_ms + 500)
    assert leaders[0][1] < leaders[1][1] < leaders[2][1]
    assert all(n.commit_index == 2 for n in nodes)
