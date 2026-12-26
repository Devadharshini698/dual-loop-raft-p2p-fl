"""Stable, independently keyed random streams for matched experiments."""
from hashlib import blake2b
from collections import defaultdict

import numpy as np


def stream_seed(seed, domain, *key):
    """Use stable identifiers across processes, independent of Python hash salt."""
    digest = blake2b(repr((int(seed), domain, key)).encode("utf8"), digest_size=16)
    return int.from_bytes(digest.digest(), "little")


def generator(seed, domain, *key):
    return np.random.default_rng(stream_seed(seed, domain, *key))


class PacketStreams:
    """Only same-time, same-kind packets on the same directed edge share a counter."""
    def __init__(self, seed):
        self.seed = seed
        self.timestamp = None
        self.counts = defaultdict(int)

    def key(self, message, now):
        if now != self.timestamp:
            self.timestamp = now
            self.counts.clear()
        flow = (message.sender_id, message.receiver_id, message.msg_type.name)
        ordinal = self.counts[flow]
        self.counts[flow] += 1
        return (*flow, float(now).hex(), ordinal)

    def loss(self, key, probability):
        if probability <= 0 or probability >= 1:
            return probability >= 1
        return generator(self.seed, "packet_loss", *key).random() < probability

    def latency(self, key, mean, sigma):
        if not sigma:
            return mean
        return max(0., float(generator(self.seed, "packet_latency", *key).normal(mean, sigma)))
