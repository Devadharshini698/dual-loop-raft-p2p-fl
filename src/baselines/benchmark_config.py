"""Predeclared matched benchmark conditions and isolated interventions."""
from dataclasses import dataclass

from ..core.streams import generator
from ..core.types import FaultEvent, FaultType


@dataclass(frozen=True, slots=True)
class Method:
    name: str
    detector: str
    learner: str = ""
    buffer: bool = False
    workload: bool = False
    codec: str = "lossless"
    threshold: float = .60
    share: bool = True
    adapt: bool = True
    drift: bool = True
    witness: bool = True
    temperature: float = 1.
    personalize: bool = True
    robust: bool = True
    freshness: bool = True
    agreement: bool = True
    bounded_advice: bool = True
    min_witnesses: int = 2
    label_policy: str = "legacy"
    relay_mode: str = "none"
    delivery_ack: bool = False
    pre_vote: bool = False
    check_quorum: bool = False


METHODS = (
    Method("standard", "standard"),
    Method("adaptive_rtt", "rtt"),
    Method("phi", "phi"),
    Method("lifeguard", "health"),
    Method("witness", "witness", agreement=False, min_witnesses=1),
    Method("evidence_guard", "guard"),
    Method("witness_1", "witness", agreement=False, min_witnesses=1),
    Method("witness_2", "witness", agreement=False),
    Method("witness_2_agreement", "witness"),
    Method("matched_local", "ml", "local"),
    Method("matched_dual", "ml", "dual_robust"),
    Method("matched_local_v2", "ml", "local", label_policy="delayed-evidence-v2"),
    Method("matched_dual_v2", "ml", "dual_robust", label_policy="delayed-evidence-v2"),
    Method("buffer_only", "standard", buffer=True),
    Method("workload_only", "guard", workload=True),
    Method("workload_buffer", "guard", buffer=True, workload=True),
    Method("local", "ml", "local"),
    Method("local_replay", "ml", "replay"),
    Method("shared_fixed_rate", "ml", "shared_fixed_rate"),
    Method("dual", "ml", "dual_robust"),
    Method("dual_replay", "ml", "dual_replay"),
    Method("dual_workload", "ml", "dual_robust", True, True),
    Method("full", "ml", "dual_replay", True, True),
    Method("oracle_training_reference", "ml", "oracle_training_reference"),
    Method("dual_original", "ml", "dual_robust", codec="original"),
    Method("dual_int16", "ml", "dual_robust", codec="int16"),
)
CASES = ("healthy", "crash", "isolation", "partial", "asymmetric", "delay", "slowdown",
         "overlap", "heterogeneous", "drift", "aggregation", "checkpoint")
START = 900
HORIZON = 2200
HEARTBEAT = 40
PEERS = tuple(str(i) for i in range(5))
TRAIN_SEEDS = tuple(range(8100, 8125))
VALIDATION_SEEDS = tuple(range(8300, 8305))
PILOT_SEEDS = tuple(range(9200, 9205))


def witness_eligibility(method, fresh, replies, peer_count):
    minimum = min(method.min_witnesses, peer_count - 1)
    enough = len(fresh) >= minimum
    agreed = bool(replies) and len(fresh) == len(replies)
    return enough, agreed, enough and (agreed or not method.agreement)


def profile(seed, source, target):
    rng = generator(seed, "baseline_link", source, target)
    return float(rng.uniform(6., 14.)), float(rng.uniform(1., 3.)), .005


def schedule(seed, case, leader, observer, peers=PEERS):
    if case not in CASES:
        raise ValueError("unknown scenario")
    rng = generator(seed, "baseline_fault", case)
    duration = int(rng.integers(260, 480))
    end = START + duration
    direct = (leader, observer)
    others = [p for p in peers if p != leader and p != observer]
    events, slow = [], []
    if case in ("crash", "aggregation", "checkpoint", "overlap"):
        events.append(FaultEvent(START, end, FaultType.NODE_CRASH, (leader,)))
    if case == "isolation":
        events.extend(FaultEvent(START, end, FaultType.LINK_DROP, (leader, peer))
                      for peer in peers if peer != leader)
    if case in ("partial", "overlap"):
        events.append(FaultEvent(START, end + (180 if case == "overlap" else 0),
                                 FaultType.LINK_DROP, direct))
    if case == "asymmetric":
        events.append(FaultEvent(START, end, FaultType.ASYMMETRIC_LOSS, direct, {"loss_ratio": .9}))
    if case == "delay":
        events.append(FaultEvent(START, end, FaultType.LINK_DELAY, direct, {"delay_ms": 175}))
    if case == "slowdown":
        slow.append((observer, START, end, 125.))
    if case == "heterogeneous":
        events.append(FaultEvent(START, end, FaultType.LINK_DROP, direct))
        events.append(FaultEvent(START+30, end-50, FaultType.NODE_CRASH, (others[0],)))
        slow.append((others[-1], START, end, 70.))
    if case == "drift":
        for target in (observer, others[0]):
            events.append(FaultEvent(START, end, FaultType.DRIFT_SHIFT, (leader, target),
                                     {"mean_ms": 90., "sigma_ms": 30., "loss_ratio": .20}))
    return events, slow


def workload(seed, case, peers=PEERS):
    rng = generator(seed, "baseline_application", case)
    # The controller chooses release times independently of recovery decisions.
    if case == "aggregation":
        return [START-30] * len(peers)
    if case == "checkpoint":
        return [START-65] * len(peers)
    return [START+int(rng.integers(-60, 170)) for _ in peers]
