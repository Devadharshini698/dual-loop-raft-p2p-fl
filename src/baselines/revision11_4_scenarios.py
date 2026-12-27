"""Predeclared extra conditions; the frozen 11.3 schedules are reused verbatim."""
from ..core.types import FaultType
from .relay_scenarios import CASES as LEGACY_CASES, add, plan as legacy_plan
from .benchmark_config import START


EXTRA_CASES = ("slow_client", "follower_isolation", "temporary_loss",
               "persistent_partial", "one_witness", "no_witness", "majority_loss")
CASES = LEGACY_CASES + EXTRA_CASES


def plan(seed, case, leader, observer, peers, work):
    if case in LEGACY_CASES:
        return legacy_plan(seed, case, leader, observer, peers, work)
    if case not in EXTRA_CASES:
        raise ValueError("unknown revision 11.4 scenario")
    events, slow = legacy_plan(seed, "healthy", leader, observer, peers, work)
    others = sorted(p for p in peers if p not in (leader, observer))
    if case == "slow_client":
        work.releases[observer] = START + 350
    elif case == "follower_isolation":
        add(events, START, START+500, FaultType.LINK_DROP, (leader, others[0]))
    elif case == "temporary_loss":
        add(events, START, START+500, FaultType.ASYMMETRIC_LOSS,
            (observer, leader), loss_ratio=.75)
    elif case == "persistent_partial":
        add(events, START, START+1500, FaultType.LINK_DROP, (observer, leader))
    elif case in ("one_witness", "no_witness"):
        add(events, START, START+500, FaultType.LINK_DROP, (observer, leader))
        blocked = others[1:] if case == "one_witness" else others
        for peer in blocked:
            add(events, START, START+500, FaultType.LINK_DROP, (observer, peer))
    elif case == "majority_loss":
        for peer in sorted(p for p in peers if p != leader)[:3]:
            add(events, START, START+650, FaultType.LINK_DROP, (leader, peer))
    return events, slow
