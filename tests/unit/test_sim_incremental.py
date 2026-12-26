from src.core.incremental_replication import IncrementalReplication, append_batch
from src.core.types import LogEntry, FaultEvent, FaultType, Role
from tests.unit.test_raft_node import cluster,leaders


def test_empty_or_old_batch_preserves_newer_suffix():
    log=[LogEntry(1,'a'),LogEntry(2,'b')]
    body=dict(prev_index=-1,prev_term=0,leader_commit=1,request=1,entries=[(1,'a')])
    assert append_batch(log,0,body)==(0,0)
    assert log==[LogEntry(1,'a'),LogEntry(2,'b')]
    body['entries']=[(1,'wrong')]
    assert append_batch(log,0,body) is None
    assert log[0].value=='a'


def test_stale_ack_cannot_advance_or_roll_back_progress():
    state=IncrementalReplication()
    log=[LogEntry(1,'a')]
    state.reset(['p'],0)
    one=state.payload('p',log,-1)
    two=state.payload('p',log,-1)
    assert state.acknowledge('p',dict(request=two['request'],success=True,match_index=0))==0
    assert state.acknowledge('p',dict(request=one['request'],success=False)) is None
    assert state.next_index['p']==1
    assert state.acknowledge('p',dict(request=999,success=True,match_index=999)) is None


def test_disconnected_follower_catches_up_incrementally_after_leader_change():
    clock,net,nodes=cluster()
    clock.advance_to(500)
    first=leaders(nodes,net)[0]
    lag=next(n for n in nodes.values() if n is not first)
    net.add_fault(FaultEvent(500,1600,FaultType.NODE_CRASH,(lag.node_id,)))
    for i in range(35):
        first.propose(i)
    clock.advance_to(1000)
    assert first.commit_index==34
    net.add_fault(FaultEvent(1000,1600,FaultType.NODE_CRASH,(first.node_id,)))
    clock.advance_to(3000)
    leader=leaders(nodes,net)[0]
    leader.propose('after crash')
    clock.advance_to(4000)
    assert all(n.commit_index==35 and n.log==leader.log for n in nodes.values())

def test_simulator_incremental_heartbeat_sends_only_unmatched_entries():
    clock,net,nodes=cluster()
    clock.advance_to(500)
    leader=leaders(nodes,net)[0]
    messages=[]
    send=net.send
    def record(message):
        messages.append(message)
        return send(message)
    net.send=record
    leader.propose({'payload':'x'*1024})
    clock.advance_to(750)
    relevant=[m for m in messages if m.sender_id==leader.node_id
              and m.payload.get('replication')==1]
    assert any(m.payload['entries'] for m in relevant)
    assert relevant[-1].payload['entries']==[]
    assert relevant[-1].payload['prev_index']==0


def test_unmatched_incremental_ack_cannot_commit():
    from src.core.raft_node import RaftNode
    from src.core.clock_network import VirtualClock,SimNetwork
    from src.core.types import Message,MessageType
    clock=VirtualClock()
    net=SimNetwork(clock)
    node=RaftNode('a',['b','c'],clock,net)
    node.current_term=1
    node.log=[LogEntry(1,'pending')]
    node.role=Role.LEADER
    node.replication.reset(node.peers,len(node.log))
    node.receive(Message('b','a',1,MessageType.HEARTBEAT_ACK,
                         payload=dict(replication=1,request=123,success=True,match_index=0)))
    assert node.commit_index==-1

def test_incremental_prevents_legacy_committed_prefix_regression():
    from run_incremental_validation import NewTrial
    from src.core.clock_network import SimNetwork, VirtualClock
    from src.core.raft_node import RaftNode
    from src.core.types import Message, MessageType

    # Replay the causal defect directly. The corrected network stream changes
    # the old seed's packet ordering and no longer forces the stale snapshot.
    def delayed_snapshot(incremental):
        clock = VirtualClock()
        net = SimNetwork(clock)
        follower = RaftNode("f", ["l"], clock, net, incremental=incremental)
        for delay, entries, request in [(20, [(1, "a")], 1), (10, [(1, "a"), (1, "b")], 2)]:
            net.set_link("l", "f", delay)
            body = dict(entries=entries, leader_commit=0)
            if incremental:
                body.update(replication=1, request=request, prev_index=-1, prev_term=0)
            net.send(Message("l", "f", 1, MessageType.HEARTBEAT, payload=body))
        clock.advance_to(20)
        assert follower.commit_index == 0
        return follower.log

    assert delayed_snapshot(False) == [LogEntry(1, "a")]
    assert delayed_snapshot(True) == [LogEntry(1, "a"), LogEntry(1, "b")]
    args=(480114,'alternating directional loss','adaptive','original')
    legacy=NewTrial(*args,False).run()
    assert legacy['schedule']=='dynamic_current_leader'
    result=NewTrial(*args,True).run()
    assert result['exact'] and result['completed']==3
    assert result['applied']==12
