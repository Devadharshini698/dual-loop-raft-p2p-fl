"""Run a single bounded witness check against a suspected Raft leader."""
from .planner_gate import ProvisionalLeaderGate, WitnessBudget
from src.core.raft_node import RaftNode, Role


def begin_recovery(node: RaftNode, gate: ProvisionalLeaderGate, probs, ready: bool,
                   entropy: float, budget: WitnessBudget | None = None):
    leader, term = node.leader_id, node.current_term
    if node.role is not Role.FOLLOWER or leader is None:
        raise ValueError("a follower with a known leader is required")
    decision = gate.evaluate(probs, ready, entropy, term, witness_budget=budget)
    started = node.clock.now_ms
    observed = node.peer_heard_map.get(leader, started)
    elapsed = max(0.0, started - observed)
    remaining = max(1.0, decision.timeout_ms - elapsed)
    node.schedule_follower_timeout(leader, term, remaining)
    if not decision.request_witness_probe:
        return decision
    node.query_witnesses(leader)
    if decision.witness_wait_ms is None:
        return decision

    def on_deadline():
        if (node.role is not Role.FOLLOWER or node.current_term != term
                or node.leader_id != leader or node.peer_heard_map.get(leader) != observed):
            return
        if any(report.get(leader, -1) > observed for report in node.witness_maps.values()):
            return
        # The probe deadline is independent of the minimum legal election time.
        floor_at = observed + gate.planner.safety_floor_ms
        node.schedule_follower_timeout(leader, term, max(1.0, floor_at - node.clock.now_ms))

    node.clock.call_later(min(remaining, decision.witness_wait_ms), on_deadline)
    return decision
