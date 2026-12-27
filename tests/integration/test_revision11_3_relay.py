"""Simulator-only relay transport, eligibility and Raft receipt regressions."""
from copy import deepcopy

import pytest

from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import Method
from src.baselines.benchmark_relay import digest, identity
from src.baselines.relay_scenarios import CASES, plan
from src.core.types import MessageType


def method(name="relay", mode="witness"):
    return Method(name, "standard", relay_mode=mode, delivery_ack=True)


def test_relay_disabled_by_default_and_historical_trial_unchanged():
    baseline = Method("standard", "standard")
    trial = Trial(56000, "client_to_leader", baseline, scenario_plan=plan)
    row = trial.run()
    assert "relay" not in row["workload"]
    assert row == Trial(56000, "client_to_leader", baseline, scenario_plan=plan).run()


def test_relay_requires_pending_timeout_and_fresh_correlated_evidence():
    trial = Trial(56000, "client_to_leader", method(), scenario_plan=plan)
    relay, peer = trial.work.relay, trial.observer
    node = trial.nodes[peer]
    command = trial.work.client.receipts.prepare(peer)
    relay.direct(peer, trial.leader, command)
    assert relay.counts["opportunities"] == 0  # no locally outstanding update
    trial.work.updates[peer] = command
    relay.direct(peer, trial.leader, command)
    assert relay.counts["opportunities"] == 0  # no elapsed delivery timeout
    trial.clock.advance_to(740)
    relay.direct(peer, trial.leader, command)
    assert relay.counts["opportunities"] == 1
    node.probes.replies[trial.leader] = {}
    node.probes.requests[trial.leader][4].clear()
    trial.clock.advance_to(800)
    assert relay.counts["attempts"] == 0


def test_two_hops_commit_once_and_acknowledge_without_new_leader():
    row = Trial(56000, "client_to_leader", method(), scenario_plan=plan).run()
    relay = row["workload"]["relay"]
    assert relay["attempts"] == 1
    assert relay["counts"]["first_hop_delivered"] == 1
    assert relay["counts"]["second_hop_delivered"] == 1
    assert relay["confirmed"] == 5
    assert row["status"] == "complete" and row["prefix_consistent"]
    assert row["workload"]["duplicate_applications"] == 0
    assert row["workload"]["exact_model"]
    assert row["bytes_by_kind"]["relay_first"] > 0
    assert row["bytes_by_kind"]["relay_second"] > 0


def test_attempt_is_bounded_and_direct_retries_remain_active():
    row = Trial(56000, "late_restore", method(), scenario_plan=plan).run()
    relay = row["workload"]["relay"]
    assert relay["attempts"] <= relay["counts"].get("opportunities", 0)
    assert relay["attempts"] <= 1  # one prepared contribution has a failed direct path
    assert row["workload"]["retries"] > 0


def test_bad_identity_digest_term_and_leader_do_not_forward():
    trial = Trial(56000, "client_to_leader", method(), scenario_plan=plan)
    relay, peer = trial.work.relay, trial.observer
    witness = next(p for p in trial.nodes if p not in (peer, trial.leader))
    command = trial.work.client.receipts.prepare(peer)
    body = dict(study_kind="relay_first", original=peer, witness=witness,
                leader=trial.leader, leader_boot=trial.nodes[witness].probes.seen_boot.get(trial.leader),
                command=command, digest=digest(command))
    sender = trial.nodes[peer]
    bad = dict(body, digest="invalid")
    relay.first_hop(trial.nodes[witness], sender._message(witness, MessageType.MODEL_SYNC, bad))
    assert relay.counts["first_hop_rejected"] == 1
    bad = dict(body, leader="missing")
    relay.first_hop(trial.nodes[witness], sender._message(witness, MessageType.MODEL_SYNC, bad))
    assert relay.counts["first_hop_rejected"] == 2
    sender.current_term += 1
    relay.first_hop(trial.nodes[witness], sender._message(witness, MessageType.MODEL_SYNC, body))
    assert relay.counts["first_hop_rejected"] == 3


def test_conflicting_payload_rejected_by_existing_receipt_path():
    trial = Trial(56000, "healthy", method(), scenario_plan=plan)
    leader = trial.nodes[trial.leader]
    command = trial.work.client.receipts.prepare(trial.observer)
    assert trial.work.receive(leader, command, leader.current_term) == "pending"
    conflict = deepcopy(command)
    conflict["parameters"][0][0][0] += 1
    assert identity(conflict) == identity(command) and digest(conflict) != digest(command)
    with pytest.raises(ValueError, match="conflicting"):
        trial.work.receive(leader, conflict, leader.current_term)


@pytest.mark.parametrize("case", CASES)
def test_relay_scenarios_preserve_consensus_and_exact_model_when_complete(case):
    row = Trial(56000, case, method(), scenario_plan=plan).run()
    assert row["prefix_consistent"]
    assert row["workload"]["duplicate_applications"] == 0
    assert row["status"] in ("complete", "incomplete")
    if row["status"] == "complete":
        assert row["workload"]["exact_model"]
    assert row["traffic"]["total_bytes"] == sum(row["traffic"][name] for name in
                                                ("protocol_bytes", "ml_bytes", "application_bytes"))


def test_matched_conditions_and_deterministic_accounting():
    a = Trial(56001, "client_to_leader", method("a", "witness"), scenario_plan=plan).run()
    b = Trial(56001, "client_to_leader", method("b", "generic"), scenario_plan=plan).run()
    c = Trial(56001, "client_to_leader", method("a", "witness"), scenario_plan=plan).run()
    assert a["schedule_id"] == b["schedule_id"]
    assert a["workload"]["reference_digest"] == b["workload"]["reference_digest"]
    assert a == c


def test_first_and_second_hop_failures_fall_back_without_duplicate_application():
    generic = [Trial(seed, "witness_failure", method("generic", "generic"),
                     scenario_plan=plan).run() for seed in range(56000, 56006)]
    relay = [Trial(seed, "leader_replacement", method(), scenario_plan=plan).run()
             for seed in range(56000, 56006)]
    assert any(r["workload"]["relay"]["counts"].get("first_hop_delivered", 0)
               < r["workload"]["relay"]["attempts"] for r in generic)
    assert any(r["workload"]["relay"]["counts"].get("second_hop_delivered", 0)
               < r["workload"]["relay"]["counts"].get("first_hop_delivered", 0)
               for r in relay)
    assert all(r["status"] == "complete" and r["prefix_consistent"] for r in generic+relay)
    assert all(r["workload"]["duplicate_applications"] == 0 for r in generic+relay)


def test_lost_ack_preserves_direct_retry_and_closed_round_is_not_reapplied():
    row = Trial(56000, "leader_to_client", method(), scenario_plan=plan).run()
    assert row["workload"]["retries"] > 0
    assert row["workload"]["duplicate_applications"] == 0
    assert row["workload"]["exact_model"]
    assert row["workload"]["relay"]["confirmed"] <= 5


def test_relay_message_never_recursively_forwards():
    row = Trial(56000, "client_to_leader", method(), scenario_plan=plan).run()
    events = row["workload"]["relay"]["events"]
    assert sum(e["kind"] == "relay_attempt" for e in events) == 1
    assert sum(e["kind"] == "first_hop_delivered" for e in events) == 1
    assert sum(e["kind"] == "second_hop_delivered" for e in events) == 1


def test_selected_witness_fails_after_fresh_positive_reply():
    row = Trial(56000, "witness_after_positive", method(), scenario_plan=plan).run()
    relay = row["workload"]["relay"]
    attempt = next(e for e in relay["events"] if e["kind"] == "relay_attempt")
    crash = next(f for f in row["faults"] if f["fault_type"] == "NODE_CRASH")
    assert attempt["at"] < crash["start_time"]
    assert attempt["witness"] in crash["target_nodes"]
    assert relay["counts"].get("first_hop_delivered", 0) == 0
    assert row["status"] == "complete" and row["prefix_consistent"]


def test_stale_witness_evidence_is_not_eligible():
    trial = Trial(56000, "client_to_leader", method(), scenario_plan=plan)
    node = trial.nodes[trial.observer]
    leader = trial.leader
    witness = next(p for p in node.peers if p != leader)
    boot = node.probes.seen_boot[leader]
    node.probes.replies[leader] = {witness: trial.clock.now_ms-200}
    node.probes.target_boots[leader] = {witness: boot}
    assert not trial.work.relay.fresh(node, leader, boot, trial.clock.now_ms, trial.clock.now_ms)


def test_stale_round_and_concurrent_paths_do_not_reapply():
    trial = Trial(56000, "healthy", method(), scenario_plan=plan)
    row = trial.run()
    leader = trial.nodes[trial.leader]
    command = trial.work.updates[trial.observer]
    prior = leader.commit_index
    assert trial.work.receive(leader, command, leader.current_term) == "closed"
    assert leader.commit_index == prior
    assert row["workload"]["duplicate_applications"] == 0
    race = Trial(56000, "latency", method(), scenario_plan=plan).run()
    assert race["workload"]["relay"]["counts"]["direct_relay_races"] == 1
    assert race["workload"]["duplicate_applications"] == 0
