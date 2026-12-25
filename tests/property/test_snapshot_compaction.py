import copy
import numpy as np
import pytest
from physical_testbed.snapshot_node import SnapshotRaftNode
from physical_testbed.snapshot_log import SnapshotLog, validate_snapshot
from src.core.clock_network import SimNetwork, VirtualClock
from src.core.raft_node import Role
from src.core.types import LogEntry


def cluster():
    clock = VirtualClock()
    network = SimNetwork(clock, 42)
    nodes = [SnapshotRaftNode(str(i), [str(j) for j in range(3) if j != i],
                              clock, network, np.random.default_rng(i)) for i in range(3)]
    for node in nodes:
        node.start()
    clock.advance_to(1000)
    return clock, network, nodes


def test_compaction_retains_state_indices_and_prefix_hash():
    log = SnapshotLog([LogEntry(1, dict(type='put', key='a', value=i)) for i in range(100)])
    digest = log.prefix_checksum()
    compacted = log.compacted(79)
    assert compacted.base == 79 and len(compacted) == 100
    assert len(compacted.entries) == 20
    assert compacted.snapshot['state']['kv'] == {'a': 79}
    assert compacted.prefix_checksum() == digest
    assert compacted.compacted(99).prefix_checksum() == digest


def test_offline_follower_installs_snapshot_then_catches_up():
    clock, network, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    follower = next(n for n in nodes if n is not leader)
    network.crash_node(follower.node_id)
    for i in range(50):
        leader.propose(dict(type='put', key='model', value=i))
    clock.advance_to(3000)
    leader.compact()
    assert leader.log.base == 49 and not leader.log.entries
    network.reboot_node(follower.node_id)
    clock.advance_to(5000)
    assert follower.log.base == 49 and follower.commit_index == 49
    leader.propose(dict(type='put', key='model', value=50))
    clock.advance_to(6000)
    assert all(n.commit_index == 50 for n in nodes)
    assert len({n.log.prefix_checksum() for n in nodes}) == 1


def test_compaction_rejects_uncommitted_unknown_and_oversized_state():
    _, _, nodes = cluster()
    node = nodes[0]
    node.log = SnapshotLog([LogEntry(1, 'unknown')])
    node.commit_index = -1
    with pytest.raises(ValueError):
        node.compact(0)
    node.commit_index = 0
    with pytest.raises(ValueError):
        node.compact()
    assert node.log.base == -1
    node.log = SnapshotLog([LogEntry(1, dict(type='put', key='a', value='x'*33000))])
    with pytest.raises(ValueError):
        node.compact()
    assert node.log.base == -1


def test_failed_persistence_rolls_back_compaction_and_installation():
    _, _, nodes = cluster()
    node = nodes[0]
    node.log = SnapshotLog([LogEntry(1, dict(type='put', key='a', value=1))])
    node.commit_index = 0
    original = node.log
    def fail():
        raise OSError('disk full')
    node._persist = fail
    with pytest.raises(OSError):
        node.compact()
    assert node.log is original and node.log.base == -1
    node.commit_index = -1
    with pytest.raises(OSError):
        node._install(original.compacted(0).snapshot)
    assert node.log is original and node.commit_index == -1


def test_snapshot_checksum_detects_tampering():
    log = SnapshotLog([LogEntry(1, dict(type='put', key='a', value=1))])
    snapshot = copy.deepcopy(log.compacted(0).snapshot)
    snapshot['state']['kv']['a'] = 2
    with pytest.raises(ValueError):
        validate_snapshot(snapshot)


def test_follower_with_later_snapshot_does_not_stall_leader():
    clock, _, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    for i in range(20):
        leader.propose(dict(type='put', key='a', value=i))
    clock.advance_to(3000)
    follower = next(n for n in nodes if n is not leader)
    follower.compact(19)
    leader.compact(9)
    leader._next_index[follower.node_id] = 0
    clock.advance_to(5000)
    leader.propose(dict(type='delete', key='a'))
    clock.advance_to(6000)
    assert follower.commit_index == 20


def test_encoder_warm_start_and_version_counter_survive_compaction():
    from src.ml.fast_loop import FastLoopNodeEngine
    from src.ml.slow_loop import EncoderReport, SlowFederatedAggregator
    clock, _, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    donor = FastLoopNodeEngine()
    weights = donor.classifier.get_encoder_weights()
    report = EncoderReport('donor', weights, 1.0, 0.0, 20, np.zeros(2))
    aggregator = SlowFederatedAggregator()
    expected = aggregator.aggregate([report], leader)
    clock.advance_to(2000)
    leader.compact()
    cold = FastLoopNodeEngine()
    assert aggregator.warm_start_node(cold).startswith('encoder-000001-')
    assert all(np.array_equal(cold.classifier.get_encoder_weights()[k], v) for k, v in expected.items())
    fresh_aggregator = SlowFederatedAggregator()
    fresh_aggregator.aggregate([report], leader)
    assert fresh_aggregator.latest_version.version_id.startswith('encoder-000002-')


def test_snapshot_survives_durable_restart_without_resetting_absolute_index(tmp_path):
    from physical_testbed.runtime import DurableRaftNode
    from physical_testbed.store import StableStateStore
    store = StableStateStore(tmp_path / 'node.json')
    clock = VirtualClock()
    network = SimNetwork(clock, 5)
    network.boot_ids['a'] = store.start_incarnation()
    node = DurableRaftNode('a', ['b', 'c'], clock, network, state_store=store)
    node.log = SnapshotLog([LogEntry(2, dict(type='put', key='a', value=i)) for i in range(10)])
    node.current_term, node.commit_index = 2, 9
    node.compact()
    network.boot_ids['a'] = store.start_incarnation()
    restored = DurableRaftNode('a', ['b', 'c'], clock, network, state_store=store)
    assert restored.log.base == 9 and restored.commit_index == 9
    assert len(restored.log) == 10 and not restored.log.entries
    assert restored.log.snapshot['state']['kv']['a'] == 9
    assert restored.log[-1].term == 2


def test_snapshot_boundary_remains_eligible_for_leader_election():
    clock, network, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    for i in range(12):
        leader.propose(dict(type='put', key='a', value=i))
    clock.advance_to(2500)
    for node in nodes:
        node.compact()
    network.crash_node(leader.node_id)
    clock.advance_to(4000)
    successor = next(n for n in nodes if n is not leader and n.role is Role.LEADER)
    assert successor.propose(dict(type='put', key='a', value=12)) == 12
    clock.advance_to(5000)
    assert all(n.commit_index == 12 for n in nodes if n is not leader)


def test_automatic_compaction_runs_on_scheduler():
    from types import SimpleNamespace
    from unittest.mock import Mock
    from physical_testbed.snapshot_node import start_compaction
    clock, _, nodes = cluster()
    leader = next(n for n in nodes if n.role is Role.LEADER)
    for i in range(12):
        leader.propose(dict(type='put', key='a', value=i))
    runtime = SimpleNamespace(node=leader, clock=clock, logger=Mock())
    start_compaction(runtime, 10)
    clock.advance_to(3000)
    assert leader.log.base == 11
    assert not leader.log.entries
    runtime.logger.write.assert_called_once()
