"""Retry scheduling and heartbeat suppression regressions."""
from src.core.clock_network import SimNetwork,VirtualClock
from src.core.raft_node import RaftNode
from src.core.types import Role
from src.core.election_timing import election_timeout
from src.core.incremental_replication import should_send_heartbeat
from run_election_retry_validation import trial
import numpy as np


def test_retry_slots_rotate_and_leave_vote_rules_alone():
    clock=VirtualClock()
    net=SimNetwork(clock)
    ids=['0','1','2','3','4']
    nodes=[RaftNode(i,[p for p in ids if p!=i],clock,net,np.random.default_rng(2)) for i in ids]
    for node in nodes:
        node.stagger_retries=True
        node.current_term=2
        node.voted_for=node.node_id
        node.role=Role.CANDIDATE
    times={n.node_id:election_timeout(n) for n in nodes}
    assert min(times,key=times.get)=='2'
    assert min(np.diff(sorted(times.values())))>=45
    for node in nodes:
        node.current_term=3
    assert min(nodes,key=election_timeout).node_id=='3'


def test_coalescing_keeps_commit_notifications_and_retry_deadline():
    clock=VirtualClock()
    net=SimNetwork(clock)
    node=RaftNode('a',['b'],clock,net,heartbeat_interval_ms=40)
    node.coalesce_heartbeats=True
    node.replication.reset(node.peers,0)
    node.replication.payload('b',[], -1, 0)
    clock.advance_to(10)
    assert not should_send_heartbeat(node,'b')
    node.commit_index=0
    assert should_send_heartbeat(node,'b')
    node.commit_index=-1
    clock.advance_to(20)
    assert should_send_heartbeat(node,'b')


def test_dead_leader_does_not_emit_scheduled_heartbeats():
    clock=VirtualClock()
    net=SimNetwork(clock)
    node=RaftNode('a',['b'],clock,net)
    node.role=Role.LEADER
    node.stop_crashed_heartbeats=True
    net.crash_node('a')
    node._send_heartbeats(node._heartbeat_epoch)
    assert not net.records


def test_all_five_prior_missed_failovers_recovered():
    for seed,case in [(480101,'successor crash under jitter'),(480107,'successor crash under jitter'),
                      (480110,'partition then two crashes'),(480117,'partition then two crashes'),
                      (480118,'partition then two crashes')]:
        row=trial(seed,case,'adaptive','original',True)
        assert row['failovers']==row['crashes']==2
        assert row['exact'] and row['completed']==3

def test_leader_barrier_commits_inherited_entries_without_client_retry():
    from src.core.types import LogEntry
    clock = VirtualClock()
    net = SimNetwork(clock)
    ids = ('a', 'b', 'c')
    nodes = [RaftNode(i, [p for p in ids if p != i], clock, net) for i in ids]
    for node in nodes:
        node.current_term = 1
        node.log = [LogEntry(1, 'inherited')]
    leader = nodes[0]
    leader.current_term = 2
    leader.replication.leader_barrier = True
    leader._become_leader()
    clock.advance_to(145)
    assert leader.log[-1] == LogEntry(2, {'type': 'raft_noop'})
    assert all(node.commit_index == 1 for node in nodes)

def test_short_coalescing_cap_keeps_scheduled_heartbeat():
    clock = VirtualClock()
    net = SimNetwork(clock)
    node = RaftNode('a', ['b'], clock, net, heartbeat_interval_ms=40)
    node.coalesce_heartbeats = True
    node.replication.heartbeat_coalesce_limit_ms = 5
    node.replication.reset(node.peers, 0)
    node.replication.payload('b', [], -1, 0)
    clock.advance_to(4)
    assert not should_send_heartbeat(node, 'b')
    clock.advance_to(5)
    assert should_send_heartbeat(node, 'b')

def test_double_rotation_changes_priority_without_changing_vote_state():
    clock = VirtualClock()
    net = SimNetwork(clock)
    ids = ['0', '1', '2', '3', '4']
    nodes = [RaftNode(i, [p for p in ids if p != i], clock, net) for i in ids]
    for node in nodes:
        node.stagger_retries = True
        node.replication.double_retry_rotation = True
        node.current_term = 2
        node.voted_for = node.node_id
    assert min(nodes, key=election_timeout).node_id == '4'
    assert all(n.current_term == 2 and n.voted_for == n.node_id for n in nodes)

def test_wider_retry_jitter_is_opt_in_and_keeps_rank():
    clock = VirtualClock()
    net = SimNetwork(clock)
    node = RaftNode('a', ['b', 'c'], clock, net, heartbeat_interval_ms=40)
    node.stagger_retries = True
    node.current_term = 1
    node.voted_for = 'a'
    assert node.replication.retry_jitter_ms == 5
    node.replication.retry_jitter_ms = 20
    assert 212.5 <= election_timeout(node) < 232.5
    assert node.voted_for == 'a' and node.current_term == 1
