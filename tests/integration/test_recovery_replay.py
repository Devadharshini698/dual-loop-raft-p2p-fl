from copy import deepcopy

import numpy as np
import pytest

from run_recovery_replay import replay, summarize
from src.core.raft_node import Role
from src.fl.planner_gate import ProvisionalAggregatorState, SafeRaftPlanner, WitnessBudget
from src.fl.recovery import begin_recovery
from src.fl.update_receipts import ReplicatedUpdates
from src.recovery_replay import RecoveryTrial, Trace


def test_witness_budget_changes_only_the_probe_and_preserves_fallback():
    planner = SafeRaftPlanner(100, 20, 5)
    link = np.array([.85, .1, .05])
    ready = planner.plan(link, True, .47, 1, witness_budget=WitnessBudget(0))
    training = planner.plan(link, True, .47, 1, witness_budget=WitnessBudget(200))
    assert ready.witness_wait_ms == 35 < training.witness_wait_ms == 120
    assert ready.timeout_ms == training.timeout_ms >= planner.safety_floor_ms
    assert planner.plan(link, False, .47, 1, witness_budget=WitnessBudget(0)).mode == "fallback"
    with pytest.raises(ValueError):
        planner.plan(link, True, .47, 1, witness_budget=WitnessBudget(float("nan")))


def test_committed_receipt_rebuilt_after_lost_ack_and_leader_change():
    trial = RecoveryTrial(Trace.generate(42, "crash", False), "work_aware")
    session = trial.sessions[trial.original.node_id]
    first, *rest = trial.batch
    assert session.submit(first) == session.submit(first) == "pending"
    assert session.book.applied_count == 0
    assert len(trial.original.log) == 1
    trial.clock.advance_to(1650)
    assert session.submit(first) == "duplicate"
    trial.net.crash_node(trial.original.node_id)
    trial.clock.advance_to(2550)
    successor = next(n for n in trial.nodes.values()
                     if n is not trial.original and n.role is Role.LEADER)
    replacement = ReplicatedUpdates(successor, trial.fresh_task())
    assert replacement.submit(first) == "duplicate"
    wrong = deepcopy(first)
    wrong["count"] += 1
    with pytest.raises(ValueError, match="conflicting"):
        replacement.submit(wrong)
    for item in rest:
        replacement.submit(item)
    trial.clock.advance_to(2700)
    assert replacement.submit(first) == "closed"
    assert replacement.book.applied_count == len(trial.batch)
    assert replacement.book.version == trial.expected_model
    rebuilt = ReplicatedUpdates(successor, trial.fresh_task())
    assert rebuilt.book.version == trial.expected_model
    with pytest.raises(ValueError, match="base model"):
        rebuilt.submit(dict(first, round=2))


def test_uncommitted_proposal_survives_only_through_client_retry():
    trial = RecoveryTrial(Trace.generate(44, "crash", False), "fixed_buffer")
    old = trial.original
    for peer in old.peers:
        trial.net.set_link(old.node_id, peer, loss_ratio=1)
    assert trial.sessions[old.node_id].submit(trial.batch[0]) == "pending"
    trial.net.crash_node(old.node_id)
    trial.clock.advance_to(2500)
    new = next(n for n in trial.nodes.values() if n is not old and n.role is Role.LEADER)
    replacement = ReplicatedUpdates(new, trial.fresh_task())
    assert replacement.book.applied_count == 0
    for update in trial.batch:
        replacement.submit(update)
    trial.clock.advance_to(2700)
    replacement.sync()
    assert replacement.book.version == trial.expected_model


def test_repeated_local_buffer_handover_counts_each_client_once():
    trial = RecoveryTrial(Trace.generate(44, "link", False), "fixed_buffer")
    task = trial.fresh_task()
    state = ProvisionalAggregatorState()
    state.activate(1)
    task.run_round(False, state, 1)
    task.run_round(False, state, 1)
    assert task.handover(state, 2)
    assert task.receipts.applied_count == len(task.clients)
    assert len(task.metrics.round_accuracy) == 1
    assert task.receipts.version == trial.expected_model


def test_expiring_probe_cannot_start_an_election_before_the_floor():
    trial = RecoveryTrial(Trace.generate(44, "link", False), "work_aware")
    follower, leader = trial.observer, trial.original
    for peer in follower.peers:
        trial.net.set_link(peer, follower.node_id, loss_ratio=1)
        trial.net.set_link(follower.node_id, peer, loss_ratio=1)
    # Drain in-flight heartbeats, then anchor the bound to the last direct contact.
    trial.clock.advance_to(trial.clock.now_ms + 30)
    term = follower.current_term
    deadline = follower.peer_heard_map[leader.node_id] + trial.gate.planner.safety_floor_ms
    begin_recovery(follower, trial.gate, np.array([.85, .10, .05]), True, .47, WitnessBudget(0, 0))
    trial.clock.advance_to(deadline - .01)
    assert follower.role is Role.FOLLOWER and follower.current_term == term
    trial.clock.advance_to(max(deadline + 2, trial.clock.now_ms + 2))
    assert follower.role is Role.CANDIDATE and follower.current_term == term + 1


def test_paired_replay_is_reproducible_and_checks_the_final_model():
    rows = replay(42, 1)
    assert rows == replay(42, 1)
    assert len(rows) == 12
    assert all(r["completion_ms"] is not None and r["duplicate_updates_applied"] == 0 for r in rows)
    assert all(r["known_retries_rejected"] > 0 for r in rows)
    assert all(r["completed"] == r["trials"] for r in summarize(rows))
