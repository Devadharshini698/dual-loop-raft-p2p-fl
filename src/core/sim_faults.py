"""Half-open fault intervals and composable link profiles."""
from dataclasses import dataclass
from math import isfinite

from .types import FaultType


@dataclass(slots=True)
class LinkProfile:
    mean_ms: float = 10.0
    sigma_ms: float = 0.0
    loss_ratio: float = 0.0

    def __post_init__(self):
        if (not all(isfinite(v) for v in (self.mean_ms, self.sigma_ms, self.loss_ratio))
                or min(self.mean_ms, self.sigma_ms) < 0 or not 0 <= self.loss_ratio <= 1):
            raise ValueError("invalid link profile")


def validate(event, now):
    if (not isfinite(event.start_time) or not isfinite(event.end_time)
            or event.start_time < now or event.end_time < event.start_time):
        raise ValueError("invalid fault interval")
    if not isinstance(event.fault_type, FaultType) or not event.target_nodes or (event.fault_type != FaultType.NODE_CRASH and len(event.target_nodes) < 2):
        raise ValueError("missing fault targets")
    if event.fault_type == FaultType.DRIFT_SHIFT:
        LinkProfile(**event.params)
    if event.fault_type == FaultType.LINK_DELAY:
        LinkProfile(event.params.get("delay_ms", 0.))
    if event.fault_type == FaultType.ASYMMETRIC_LOSS:
        LinkProfile(loss_ratio=event.params.get("loss_ratio", 1.))


def link_effect(faults, edge):
    blocked, delay, loss = False, 0., 0.
    for fault in faults:
        targets = fault.target_nodes
        if fault.fault_type == FaultType.ASYMMETRIC_LOSS and edge == targets[:2]:
            loss = max(loss, float(fault.params.get("loss_ratio", 1.)))
        if edge[0] in targets and edge[1] in targets:
            if fault.fault_type == FaultType.LINK_DROP:
                blocked = True
            if fault.fault_type == FaultType.LINK_DELAY:
                delay += float(fault.params.get("delay_ms", 0.))
    return blocked, delay, loss
