"""Multi-round state, receipt isolation and repeated-failure regressions."""
from copy import deepcopy

import pytest

from run_revision11_4 import TREATMENTS
from src.baselines.benchmark import Trial
from src.baselines.benchmark_relay import digest, identity
from src.baselines.multiround_trial import MultiRoundTrial
from src.core.types import FaultEvent, FaultType, MessageType, Role


def arm(name):
    return next(method for method in TREATMENTS if method.name == name)


def test_two_rounds_reuse_previous_committed_model_and_session():
    row = MultiRoundTrial(62000, "healthy", arm("I_conventional_generic"), 2).run()
    rounds = row["workload"]["round_records"]
    assert row["status"] == "complete" and row["prefix_consistent"]
    assert len(rounds) == 2 and row["workload"]["trajectory_exact"]
    assert rounds[1]["base_digest"] == rounds[0]["model_digest"]
    assert {key[0] for record in rounds for key in (x["key"] for x in record["accepted"])} == {"training"}
    assert all(len(record["accepted"]) == record["unique_contributors"] == 5 for record in rounds)
    assert rounds[0]["checkpoint_ms"] < rounds[1]["start_ms"]


def test_stale_direct_and_delayed_relay_cannot_advance_later_round():
    trial = MultiRoundTrial(62001, "healthy", arm("I_conventional_generic"), 2)
    row = trial.run()
    leader = next(node for node in trial.nodes.values() if node.role is Role.LEADER)
    old = next(e.value for e in leader.log if isinstance(e.value, dict)
               and e.value.get("type") == "fl_update" and e.value["round"] == 1)
    before = leader.commit_index
    assert trial.work.receive(leader, old, leader.current_term) == "closed"
    witness = next(p for p in trial.nodes if p not in (old["client"], leader.node_id))
    payload = dict(study_kind="relay_second", leader=leader.node_id, leader_boot=leader.boot_id,
                   original=old["client"], witness=witness, command=old, digest=digest(old))
    message = trial.nodes[witness]._message(leader.node_id, MessageType.MODEL_SYNC, payload)
    trial.work.relay.second_hop(leader, message)
    assert leader.commit_index == before
    assert row["workload"]["duplicate_applications"] == 0


def test_conflicting_identity_session_and_base_rejected():
    trial = MultiRoundTrial(62002, "healthy", arm("I_conventional_generic"), 2)
    leader = trial.nodes[trial.leader]
    command = trial.work.client.receipts.prepare(trial.observer)
    assert trial.work.receive(leader, command, leader.current_term) == "pending"
    conflict = deepcopy(command)
    conflict["parameters"][0][0][0] += 1
    assert identity(conflict) == identity(command)
    with pytest.raises(ValueError, match="conflicting"):
        trial.work.receive(leader, conflict, leader.current_term)
    for field, value in (("job", "other"), ("base", "wrong"), ("round", 2)):
        stale = dict(command, **{field: value})
        with pytest.raises(ValueError):
            trial.work.receive(leader, stale, leader.current_term)


@pytest.mark.parametrize("case", ("leader_crash", "consecutive_leaders", "quorum_loss",
                                  "repeated_partial", "rotating_client", "alternating"))
def test_repeated_faults_keep_consensus_and_model_trajectory(case):
    row = MultiRoundTrial(62003, case, arm("I_conventional_generic"), 5).run()
    assert row["status"] == "complete" and row["rounds_completed"] == 5
    assert row["prefix_consistent"] and row["workload"]["trajectory_exact"]
    assert row["workload"]["duplicate_applications"] == 0
    assert all(r["base_digest"] == row["workload"]["round_records"][i-1]["model_digest"]
               for i, r in enumerate(row["workload"]["round_records"]) if i)


def test_bounded_relay_accounting_and_reproducibility():
    first = MultiRoundTrial(62004, "repeated_partial", arm("I_conventional_generic"), 5).run()
    second = MultiRoundTrial(62004, "repeated_partial", arm("I_conventional_generic"), 5).run()
    assert first == second
    relay = first["workload"]["relay"]
    attempts = [e for e in relay["events"] if e["kind"] == "relay_attempt"]
    assert len(attempts) == len({tuple(e["key"]) for e in attempts})
    assert relay["attempts"] <= relay["counts"].get("opportunities", 0)
    assert first["traffic"]["total_bytes"] == sum(first["traffic"][k] for k in
                                                  ("protocol_bytes", "ml_bytes", "application_bytes"))
    assert all(all(value >= 0 for value in record["bytes_by_kind"].values())
               for record in first["workload"]["round_records"])


def test_repeated_committed_log_entry_is_one_applied_contribution():
    row = MultiRoundTrial(63000, "quorum_loss", arm("I_conventional_generic"), 5).run()
    second = row["workload"]["round_records"][1]
    assert second["repeated_log_entries"] > 0
    assert second["conflicting_log_entries"] == 0
    assert second["committed_log_entries"] > len(second["accepted"]) == 5
    assert row["status"] == "complete" and row["workload"]["trajectory_exact"]
    assert row["workload"]["duplicate_applications"] == 0


def test_leader_crash_between_rounds_preserves_committed_model():
    trial = MultiRoundTrial(62006, "healthy", arm("I_conventional_generic"), 3)
    original = trial.work.persist

    def crash_after_first(node, token):
        prior = len(trial.work.round_records)
        original(node, token)
        if prior == 0 and len(trial.work.round_records) == 1:
            start = trial.clock.now_ms + 20
            fault = FaultEvent(start, start + 245, FaultType.NODE_CRASH, (node.node_id,))
            trial.events.append(fault)
            trial.network.add_fault(fault)

    trial.work.persist = crash_after_first
    row = trial.run()
    records = row["workload"]["round_records"]
    assert row["status"] == "complete" and len(records) == 3
    assert records[0]["leader"] != records[1]["leader"]
    assert records[1]["base_digest"] == records[0]["model_digest"]
    assert row["prefix_consistent"] and row["workload"]["trajectory_exact"]


def test_old_ack_and_stale_witness_do_not_authorize_next_round():
    trial = MultiRoundTrial(62007, "healthy", arm("J_conventional_witness"), 2)
    trial.run()
    peer = trial.observer
    node = trial.nodes[peer]
    old = next(e.value for e in node.log if isinstance(e.value, dict)
               and e.value.get("type") == "fl_update" and e.value["round"] == 1
               and e.value["client"] == peer)
    body = dict(study_kind="receipt_ack", leader=node.leader_id, original=peer,
                key=identity(old), digest=digest(old), committed_index=0)
    leader = trial.nodes[node.leader_id]
    message = leader._message(peer, MessageType.MODEL_SYNC, body)
    before = trial.work.relay.counts["ack_client_rejected"]
    trial.work.relay.ack_client(node, message)
    assert trial.work.relay.counts["ack_client_rejected"] == before + 1
    witness = next(p for p in node.peers if p != node.leader_id)
    node.probes.replies[node.leader_id] = {witness: trial.clock.now_ms - 200}
    node.probes.target_boots[node.leader_id] = {witness: node.probes.seen_boot[node.leader_id]}
    assert not trial.work.relay.fresh(node, node.leader_id,
                                      node.probes.seen_boot[node.leader_id],
                                      trial.clock.now_ms, trial.clock.now_ms)


def test_concurrent_direct_and_relay_paths_apply_once_across_rounds():
    row = MultiRoundTrial(63000, "latency", arm("I_conventional_generic"), 5).run()
    assert row["workload"]["relay"]["counts"]["direct_relay_races"] > 0
    assert row["status"] == "complete" and row["workload"]["duplicate_applications"] == 0


def test_leader_crash_after_aggregation_before_modeled_checkpoint():
    trial = MultiRoundTrial(62008, "healthy", arm("I_conventional_generic"), 2)
    original = trial.work.observe
    injected = set()

    def crash_after_aggregation(node):
        original(node)
        if trial.work.checkpoint_round == 2 and node.node_id in trial.work.checkpoints:
            if node.node_id in injected:
                return
            injected.add(node.node_id)
            start = trial.clock.now_ms + 1
            fault = FaultEvent(start, start + 170, FaultType.NODE_CRASH, (node.node_id,))
            trial.events.append(fault)
            trial.network.add_fault(fault)

    trial.work.observe = crash_after_aggregation
    row = trial.run()
    assert row["workload"]["cancelled_checkpoints"] > 0
    assert row["status"] == "complete" and row["rounds_completed"] == 2
    assert row["prefix_consistent"] and row["workload"]["trajectory_exact"]


def test_original_single_round_path_still_completes():
    row = Trial(62005, "healthy", arm("I_conventional_generic")).run()
    assert row["status"] == "complete" and row["workload"]["exact_model"]
