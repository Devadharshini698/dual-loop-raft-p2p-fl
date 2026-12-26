"""Offline scoring only. Never pass the simulator to a protocol learner."""
from src.core.clock_network import SimNetwork
from src.core.types import FaultType
from src.ml.self_labeler import FailureLabel, LabelQuality, ResolvedLabel


class LabelQualityEvaluator:
    """Compare protocol labels with the simulator's injected-fault history."""

    def evaluate(self, labels: list[ResolvedLabel], network: SimNetwork) -> LabelQuality:
        pairs = [(label, self.ground_truth(label, network)) for label in labels]
        evaluable = [(label, truth) for label, truth in pairs if truth is not None]
        correct = sum(label.label is truth for label, truth in evaluable)
        total = len(evaluable)
        return LabelQuality(total, correct, 1.0 - correct / total if total else 0.0)

    def ground_truth(self, label: ResolvedLabel,
                     network: SimNetwork) -> FailureLabel | None:
        faults = [fault for fault in network.active_faults(label.started_ms)
                  if label.peer_id in fault.target_nodes]
        if any(fault.fault_type is FaultType.NODE_CRASH for fault in faults):
            return FailureLabel.CRASH
        if any(fault.fault_type in (FaultType.LINK_DROP, FaultType.ASYMMETRIC_LOSS)
               for fault in faults):
            return FailureLabel.LINK_FAILURE
        if any(fault.fault_type is FaultType.LINK_DELAY for fault in faults):
            return FailureLabel.HEALTHY_SLOW
        return None
