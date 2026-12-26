from dataclasses import dataclass
from .core.streams import generator
from .core.clock_network import SimNetwork
from .core.types import MessageType
from .fl.planner_gate import WitnessBudget


def witness_budget(policy, trace, measured_rtt):
    if policy == "current_gate":
        return None
    estimate = trace.remaining_estimate_ms if policy != "fixed_buffer" else None
    history = measured_rtt if policy == "witness_history" else None
    return WitnessBudget(estimate, witness_rtt_ms=history)


@dataclass(frozen=True, slots=True)
class Trace:
    seed: int
    fault: str
    training_ms: int
    hop_ms: int
    outage_ms: int
    remaining_estimate_ms: int

    @classmethod
    def generate(cls, seed, fault, early):
        rng = generator(seed, "fault_schedule")
        work = generator(seed, "workload_timing")
        hop = int(generator(seed, "link_latency").integers(5, 15))
        duration = int(rng.integers(150, 350))
        remaining = int(work.integers(140, 240)) if early else 0
        error = int(work.integers(-30, 31)) if early else 0
        return cls(seed, fault, remaining, hop, duration, remaining + error)


class CountedNetwork(SimNetwork):
    def __init__(self, clock, seed=42):
        super().__init__(clock, seed)
        self.probes = 0
        self.elections = None
        self.election_times = {}

    def send(self, message):
        if message.msg_type is MessageType.VOTE_REQ and self.elections is not None:
            key = (message.sender_id, message.term)
            self.elections.add(key)
            self.election_times.setdefault(key, self.clock.now_ms)
        self.probes += int(message.msg_type is MessageType.WITNESS_REQ)
        return super().send(message)
