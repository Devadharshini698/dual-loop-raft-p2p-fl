"""Optional pairwise AES-GCM transport envelope; never silently falls back.

Keys are external secrets. Physical deployments supply a durable replay store;
standalone codecs without one protect only the current receiver process.
"""
import base64
import json
import os
import hashlib
from pathlib import Path
from .replay_store import ReplayStore


class SecureDatagram:
    prefix = b'DLR2'

    def __init__(self, node_id, boot_id, keys, replay_store=None):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        if type(boot_id) is not int or boot_id < 0:
            raise ValueError('invalid boot ID')
        self.node_id, self.boot_id = node_id, boot_id
        self.ciphers = {}
        for peer, key in keys.items():
            if not isinstance(peer, str) or peer == node_id or len(key) != 32:
                raise ValueError('expected distinct peer IDs and 256-bit pairwise keys')
            self.ciphers[peer] = AESGCM(key)
        self.sequence = 0
        self.received = {}
        self.replay_store = replay_store
        self.scopes = {peer: hashlib.sha256(node_id.encode() + b'\0' + key).hexdigest()
                       for peer, key in keys.items()}

    @classmethod
    def from_file(cls, node_id, boot_id, peers, path, replay_path=None):
        raw = json.loads(Path(path).read_text(encoding='utf-8'))
        if not isinstance(raw, dict) or set(raw) != set(peers):
            raise ValueError('key file must contain exactly the remote peer IDs')
        keys = {peer: base64.b64decode(value, validate=True) for peer, value in raw.items()}
        codec = cls(node_id, boot_id, keys)
        if replay_path is not None:
            codec.replay_store = ReplayStore(replay_path)
        return codec

    def seal(self, peer, payload):
        self.sequence += 1
        header = json.dumps([self.node_id, peer, self.boot_id, self.sequence],
                            separators=(',', ':')).encode()
        nonce = os.urandom(12)
        prefix = self.prefix + len(header).to_bytes(2, 'big') + header
        return prefix + nonce + self.ciphers[peer].encrypt(nonce, payload, prefix)

    def open(self, packet):
        if packet[:4] != self.prefix or len(packet) < 34:
            raise ValueError('encrypted packet required')
        size = int.from_bytes(packet[4:6], 'big')
        if size > 1024 or len(packet) < 6 + size + 28:
            raise ValueError('invalid encrypted envelope')
        prefix = packet[:6 + size]
        sender, receiver, boot, sequence = json.loads(packet[6:6 + size])
        if receiver != self.node_id or sender not in self.ciphers:
            raise ValueError('unknown encrypted peer')
        if (type(boot) is not int or type(sequence) is not int
                or not 0 <= boot < 2**63 or not 1 <= sequence < 2**63):
            raise ValueError('invalid encrypted counters')
        nonce, ciphertext = packet[6 + size:18 + size], packet[18 + size:]
        plain = self.ciphers[sender].decrypt(nonce, ciphertext, prefix)
        # Authenticate before updating counters. Drop reordered older datagrams;
        # periodic Raft retries supply current data instead of accepting replays.
        if (boot, sequence) <= self.received.get(sender, (-1, -1)):
            raise ValueError('replayed or reordered encrypted datagram')
        if self.replay_store is not None:
            self.replay_store.accept(self.scopes[sender], sender, boot, sequence)
        self.received[sender] = (boot, sequence)
        return sender, boot, plain

    def close(self):
        if self.replay_store is not None:
            self.replay_store.close()
