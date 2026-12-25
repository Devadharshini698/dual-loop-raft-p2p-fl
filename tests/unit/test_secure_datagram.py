import pytest
pytest.importorskip('cryptography')
from physical_testbed.secure_datagram import SecureDatagram


def peers():
    key = bytes(range(32))
    return SecureDatagram('a', 1, {'b': key}), SecureDatagram('b', 2, {'a': key})


def test_encrypt_roundtrip_and_reject_replay():
    a, b = peers()
    packet = a.seal('b', b'private model update')
    assert b'private model update' not in packet
    assert b.open(packet) == ('a', 1, b'private model update')
    with pytest.raises(ValueError, match='replayed'):
        b.open(packet)


def test_modified_ciphertext_cannot_poison_replay_counter():
    a, b = peers()
    packet = a.seal('b', b'payload')
    altered = packet[:-1] + bytes([packet[-1] ^ 1])
    with pytest.raises(Exception):
        b.open(altered)
    assert b.open(packet)[2] == b'payload'


def test_plaintext_wrong_key_and_wrong_recipient_fail():
    a, b = peers()
    with pytest.raises(ValueError):
        b.open(b'plaintext')
    wrong = SecureDatagram('b', 2, {'a': b'x' * 32})
    with pytest.raises(Exception):
        wrong.open(a.seal('b', b'data'))
    with pytest.raises(ValueError):
        a.open(a.seal('b', b'data'))


def test_real_udp_encrypted_delivery():
    import threading
    from physical_testbed.clock import MonotonicClock
    from physical_testbed.demo import reserve_udp_ports
    from physical_testbed.transport import UdpRaftNetwork
    from src.core.types import Message, MessageType
    ports = reserve_udp_ports(2)
    addresses = dict(a=('127.0.0.1', ports[0]), b=('127.0.0.1', ports[1]))
    a, b = peers()
    clock = MonotonicClock()
    networks = []
    arrived = threading.Event()
    received = []
    def receive(message):
        received.append(message)
        arrived.set()
    try:
        networks.append(UdpRaftNetwork('a', addresses, clock, 1, security=a))
        networks.append(UdpRaftNetwork('b', addresses, clock, 2, security=b))
        networks[1].register('b', receive)
        message = Message('a', 'b', 1, MessageType.VOTE_REQ, boot_id=1)
        assert networks[0].send(message)
        assert arrived.wait(2)
        assert received == [message]
    finally:
        for network in networks:
            network.close()
        clock.close()
