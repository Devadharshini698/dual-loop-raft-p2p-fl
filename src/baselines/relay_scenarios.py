"""Predeclared relay fault schedules; only the controller sees these events."""
from ..core.streams import generator
from ..core.types import FaultEvent, FaultType
from .benchmark_config import START


CASES = (
    "healthy", "latency", "heartbeat_delay", "client_to_leader",
    "leader_to_client", "bidirectional", "asymmetric", "early_restore",
    "late_restore", "pending_before", "pending_after", "leader_crash",
    "leader_isolation", "witness_failure", "witness_after_positive",
    "leader_replacement", "combined_failure",
)


def add(events, begin, end, kind, targets, **params):
    events.append(FaultEvent(begin, end, kind, tuple(targets), params))


def witness_after_positive(events, observer, others):
    for peer in others[1:]:
        add(events, START, START+220, FaultType.LINK_DELAY,
            (observer, peer), delay_ms=100)
    add(events, START+185, START+490, FaultType.NODE_CRASH, (others[0],))


def plan(seed, case, leader, observer, peers, work):
    """Fix the same workload and fault intervals across all treatments."""
    if case not in CASES:
        raise ValueError("unknown relay scenario")
    rng = generator(seed, "relay_release", case)
    work.releases = {p: START + int(rng.integers(35, 105)) for p in peers}
    work.releases[observer] = START + 35
    if case == "pending_before":
        work.releases[observer] = START - 5
    if case == "pending_after":
        work.releases[observer] = START + 145
    others = sorted(p for p in peers if p not in (leader, observer))
    edge = (observer, leader)
    events = []

    if case == "latency":
        add(events, START, START+570, FaultType.LINK_DELAY, edge, delay_ms=75)
    if case == "heartbeat_delay":
        add(events, START, START+570, FaultType.LINK_DELAY,
              (leader, observer), delay_ms=150)
    if case in ("client_to_leader", "pending_before", "pending_after",
                "early_restore", "late_restore", "witness_failure",
                "witness_after_positive", "leader_replacement", "combined_failure"):
        duration = 230 if case == "early_restore" else 720 if case == "late_restore" else 480
        add(events, START, START+duration, FaultType.ASYMMETRIC_LOSS, edge, loss_ratio=1.)
    if case == "leader_to_client":
        add(events, START, START+480, FaultType.ASYMMETRIC_LOSS,
              (leader, observer), loss_ratio=1.)
    if case == "bidirectional":
        add(events, START, START+480, FaultType.LINK_DROP, edge)
    if case == "asymmetric":
        add(events, START, START+480, FaultType.ASYMMETRIC_LOSS, edge, loss_ratio=.85)
    if case in ("leader_crash", "leader_replacement", "combined_failure"):
        begin = START if case == "leader_crash" else START+190
        add(events, begin, begin+440, FaultType.NODE_CRASH, (leader,))
    if case == "leader_isolation":
        for peer in peers:
            if peer != leader:
                add(events, START, START+480, FaultType.LINK_DROP, (leader, peer))
    if case in ("witness_failure", "combined_failure"):
        add(events, START, START+350, FaultType.NODE_CRASH, (others[0],))
    if case == "witness_after_positive":
        witness_after_positive(events, observer, others)
    return events, []
