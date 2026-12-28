"""Round-relative, predeclared multi-round fault schedules for simulation."""
from ..core.streams import generator
from ..core.types import FaultEvent, FaultType


CASES = ("healthy", "latency", "mild_loss", "stagger", "client_to_leader",
         "leader_to_client", "bidirectional", "leader_crash", "repeated_partial",
         "rotating_client", "repeated_same", "consecutive_leaders", "quorum_loss",
         "alternating")


def releases(seed, case, round_id, start, peers):
    limit = 170 if case == "stagger" else 105
    return {peer: start + int(generator(seed, "multiround_release", round_id, peer)
                              .integers(35, limit)) for peer in peers}


def fault_plan(case, round_id, start, leader, peers):
    if case not in CASES:
        raise ValueError("unknown multi-round scenario")
    others = sorted(p for p in peers if p != leader)
    observer = others[(round_id - 1) % len(others)] if case == "rotating_client" else others[0]
    edge = (observer, leader)
    begin, end = start + 65, start + 420
    active = round_id == 2 or case in ("latency", "mild_loss")
    active |= case in ("repeated_partial", "repeated_same", "rotating_client") and round_id in (3, 4)
    active |= case == "consecutive_leaders" and round_id == 3
    active |= case == "alternating" and round_id == 4
    if not active:
        return []
    if case == "latency":
        return [FaultEvent(begin, end, FaultType.LINK_DELAY, edge, {"delay_ms": 75})]
    if case == "mild_loss":
        return [FaultEvent(begin, end, FaultType.ASYMMETRIC_LOSS, edge, {"loss_ratio": .12})]
    if case in ("client_to_leader", "repeated_partial", "repeated_same",
                "rotating_client", "alternating"):
        return [FaultEvent(begin, end, FaultType.ASYMMETRIC_LOSS, edge, {"loss_ratio": 1.})]
    if case == "leader_to_client":
        return [FaultEvent(begin, end, FaultType.ASYMMETRIC_LOSS,
                           (leader, observer), {"loss_ratio": 1.})]
    if case == "bidirectional":
        return [FaultEvent(begin, end, FaultType.LINK_DROP, edge)]
    if case in ("leader_crash", "consecutive_leaders"):
        return [FaultEvent(begin, start + 310, FaultType.NODE_CRASH, (leader,))]
    if case == "quorum_loss":
        return [FaultEvent(begin, start + 470, FaultType.LINK_DROP, (leader, peer))
                for peer in others[:3]]
    return []
