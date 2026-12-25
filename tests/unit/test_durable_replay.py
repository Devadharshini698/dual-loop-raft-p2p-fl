from unittest.mock import Mock
import pytest
pytest.importorskip('cryptography')
from physical_testbed.replay_store import ReplayStore
from physical_testbed.secure_datagram import SecureDatagram


def test_replayed_packet_rejected_after_database_reopen(tmp_path):
    path = tmp_path / 'replay.db'
    key = bytes(range(32))
    sender = SecureDatagram('a', 1, {'b': key})
    packet = sender.seal('b', b'first')
    receiver = SecureDatagram('b', 2, {'a': key}, ReplayStore(path))
    receiver.open(packet)
    receiver.close()
    restarted = SecureDatagram('b', 3, {'a': key}, ReplayStore(path))
    try:
        with pytest.raises(ValueError, match='replayed'):
            restarted.open(packet)
        assert restarted.open(sender.seal('b', b'next'))[2] == b'next'
        rebooted = SecureDatagram('a', 2, {'b': key})
        assert restarted.open(rebooted.seal('b', b'new boot'))[2] == b'new boot'
        with pytest.raises(ValueError, match='replayed'):
            restarted.open(sender.seal('b', b'old boot'))
    finally:
        restarted.close()


def test_disk_failure_rejects_packet_without_advancing_memory_counter():
    key = bytes(range(32))
    store = Mock()
    store.accept.side_effect = [OSError('disk full'), None]
    sender = SecureDatagram('a', 1, {'b': key})
    receiver = SecureDatagram('b', 2, {'a': key}, store)
    packet = sender.seal('b', b'payload')
    with pytest.raises(OSError):
        receiver.open(packet)
    assert receiver.received == {}
    assert receiver.open(packet)[2] == b'payload'


def test_invalid_ciphertext_never_reaches_durable_store():
    key = bytes(range(32))
    store = Mock()
    sender = SecureDatagram('a', 1, {'b': key})
    receiver = SecureDatagram('b', 2, {'a': key}, store)
    packet = sender.seal('b', b'payload')
    with pytest.raises(Exception):
        receiver.open(packet[:-1] + bytes([packet[-1] ^ 1]))
    store.accept.assert_not_called()
