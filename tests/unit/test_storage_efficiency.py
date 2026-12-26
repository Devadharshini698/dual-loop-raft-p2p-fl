"""Elide only writes whose previous durable replacement succeeded."""
from unittest.mock import mock_open, patch
import threading
import pytest
from physical_testbed.store import StableStateStore
from physical_testbed.transport import UdpRaftNetwork
from unittest.mock import Mock


def store():
    with patch('pathlib.Path.mkdir'):
        return StableStateStore('unused-test-state.json')


def test_unchanged_state_skips_io_but_changes_are_durable():
    target = store()
    with patch('pathlib.Path.open', mock_open()), patch('os.fsync') as sync, \
            patch('os.replace') as replace:
        target.save_raft(1, 'a', [], -1, 1)
        target.save_raft(1, 'a', [], -1, 1)
        target.save_raft(2, 'a', [], -1, 1)
        assert sync.call_count == replace.call_count == target.durable_writes == 2
        assert target.unchanged_writes_skipped == 1


def test_failed_replace_must_be_retried():
    target = store()
    with patch('pathlib.Path.open', mock_open()), patch('os.fsync'), \
            patch('os.replace', side_effect=[OSError('disk error'), None]) as replace:
        with pytest.raises(OSError):
            target.save_raft(1, 'a', [], -1, 1)
        target.save_raft(1, 'a', [], -1, 1)
        assert replace.call_count == 2
        assert target.durable_writes == 1


def test_transport_history_has_a_fixed_memory_bound():
    with patch('socket.socket'), patch('threading.Thread') as thread:
        thread.return_value.is_alive.return_value = False
        network = UdpRaftNetwork('n1', {'n1': ('127.0.0.1', 7101)}, Mock(), 1,
                                 record_limit=3)
        for i in range(10):
            network.records.append(i)
        assert list(network.records) == [7, 8, 9]
        network.close()


def test_udp_receiver_stops_before_socket_is_closed():
    network = UdpRaftNetwork.__new__(UdpRaftNetwork)
    network._closed = threading.Event()
    network._socket = Mock()
    network._thread = Mock()
    network._thread.is_alive.return_value = False
    network._thread.join.side_effect = lambda **_: network._socket.close.assert_not_called()
    network.security = None
    network.close()
    network._socket.close.assert_called_once()
