from dataclasses import dataclass
import numpy as np
from .core.clock_network import SimNetwork
from .core.types import MessageType


@dataclass(frozen=True, slots=True)
class Trace:
    seed: int
    fault: str
    training_ms: int
    hop_ms: int
    outage_ms: int
    remaining_estimate_ms: int
    likely_link: bool

    @classmethod
    def generate(cls, seed, fault, early):
        rng = np.random.default_rng(seed)
        hop = int(rng.integers(5, 15))
        duration = int(rng.integers(150, 350))
        remaining = int(rng.integers(140, 240)) if early else 0
        error = int(rng.integers(-30, 31)) if early else 0
        # Imperfect synthetic evidence, shared by all policies and both stages.
        likely_link = (seed % 5 != 0) if fault == "link" else (seed % 3 == 0)
        return cls(seed, fault, remaining, hop, duration, remaining + error, likely_link)


class CountedNetwork(SimNetwork):
    probes = 0
    elections = None

    def send(self, message):
        if message.msg_type is MessageType.VOTE_REQ and self.elections is not None:
            self.elections.add((message.sender_id, message.term))
        self.probes += int(message.msg_type is MessageType.WITNESS_REQ)
        return super().send(message)
