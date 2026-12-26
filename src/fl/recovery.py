"""Run a single bounded witness check against a suspected Raft leader."""
from .planner_gate import ProvisionalLeaderGate, WitnessBudget
from src.core.raft_node import RaftNode, Role


def begin_recovery(node: RaftNode, gate: ProvisionalLeaderGate, probs, ready: bool,
                   entropy: float, budget: WitnessBudget | None = None, *, evidence=None):
    leader, term = node.leader_id, node.current_term
    if node.role is not Role.FOLLOWER or leader is None:
        raise ValueError("a follower with a known leader is required")
    reason = "ambiguous_silence" if evidence is False else None
    if evidence and probs[1] >= .60:
        reason = "contradictory_evidence"
    decision = gate.evaluate(probs, ready, entropy, term, witness_budget=budget,
                             abstain_reason=reason, preserve_fallback=evidence is not None)
    if decision.mode == "fallback":
        return decision
    started = node.clock.now_ms
    observed = node.peer_heard_map.get(leader, started)
    elapsed = max(0.0, started - observed)
    remaining = max(1.0, decision.timeout_ms - elapsed)
    node.schedule_follower_timeout(leader, term, remaining)
    if not decision.request_witness_probe:
        return decision
    node.query_witnesses(leader)
    probe = node.probes.requests.get(leader)
    epoch = node._election_epoch
    version = getattr(node, "model_version", None)
    evidence = getattr(node, "evidence_version", None)
    if decision.witness_wait_ms is None:
        return decision

    def on_deadline():
        if (node.role is not Role.FOLLOWER or node.current_term != term
                or node.leader_id != leader or node.peer_heard_map.get(leader) != observed):
            return
        if (node._election_epoch != epoch or gate.planner.last_decision is not decision
                or getattr(node, "model_version", None) != version
                or getattr(node, "evidence_version", None) != evidence
                or node.probes.requests.get(leader) is not probe):
            return
        if any(heard > observed for heard in node.probes.replies.get(leader, {}).values()):
            return
        # The probe deadline is independent of the minimum legal election time.
        floor_at = observed + gate.planner.safety_floor_ms
        node.schedule_follower_timeout(leader, term, max(1.0, floor_at - node.clock.now_ms))

    node.clock.call_later(min(remaining, decision.witness_wait_ms), on_deadline)
    return decision
