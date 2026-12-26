"""Deterministic event-order, isolation and measurement regressions."""
import numpy as np
import pytest

from src.core.clock_network import SimNetwork, VirtualClock
from src.core.raft_node import RaftNode
from src.core.types import FaultEvent, FaultType, Message, MessageType, Role
from src.fault_stream import PulseEvidence, stream
from src.fl.planner_gate import ProvisionalLeaderGate, SafeRaftPlanner, WitnessBudget
from src.fl.recovery import begin_recovery
from src.gap_diagnostics import gap_records, census, independent_state
from src.matched_metrics import detector_metrics
from src.ml.self_labeler import FailureLabel, ProtocolSelfLabeler
from src.partition_guard import AlternateProbe


def packet(a="a", b="b", kind=MessageType.HEARTBEAT):
    return Message(a, b, 1, kind)


def test_overlapping_crashes_recover_once_after_union():
    clock = VirtualClock()
    net = SimNetwork(clock)
    boots = []
    net.register("b", lambda _: None, lambda boot: boots.append((clock.now_ms, boot)))
    for start, end in [(10, 100), (20, 200), (20, 200), (300, 330), (330, 350)]:
        net.add_fault(FaultEvent(start, end, FaultType.NODE_CRASH, ("b",)))
    for instant in (10, 20, 100, 199.99):
        clock.advance_to(instant)
        assert "b" in net.crashed and net.boot_ids["b"] == 0
    assert net.reboot_node("b") == 0
    clock.advance_to(200)
    assert "b" not in net.crashed and boots == [(200, 1)]
    clock.advance_to(330)
    assert "b" in net.crashed and net.boot_ids["b"] == 1
    clock.run()
    assert boots == [(200, 1), (350, 2)]
    net.crash_node("b")
    net.add_fault(FaultEvent(350, 360, FaultType.NODE_CRASH, ("b",)))
    clock.run()
    assert "b" in net.crashed and net.reboot_node("b") == 3
    assert net.reboot_node("b") == 3


@pytest.mark.parametrize("before", [True, False])
def test_delivery_at_fault_boundary_is_independent_of_insertion_order(before):
    clock = VirtualClock()
    net = SimNetwork(clock)
    received = []
    net.register("b", lambda _: received.append((clock.now_ms, net.boot_ids["b"])))
    event = FaultEvent(10, 20, FaultType.NODE_CRASH, ("b",))
    if before:
        net.add_fault(event)
    for delay in (10, 15, 20, 21):
        net.set_link("a", "b", delay)
        assert net.send(packet())
    if not before:
        net.add_fault(event)
    assert net.accounting()["pending"] == 4
    clock.advance_to(15)
    assert not received
    assert [(r.dropped_at, r.reason) for r in net.records[:2]] == [
        (10, "receiver_crashed_in_transit"), (15, "receiver_crashed_in_transit")]
    clock.run()
    assert received == [(20, 1), (21, 1)]
    assert net.accounting() == dict(attempts=4, transmitted=4, scheduled=4,
                                    delivered=2, dropped=2, pending=0, transit_drops=2)
    assert [r.delivery_at for r in net.records] == [None, None, 20, 21]


def test_network_accounting_separates_attempts_and_transmission():
    clock = VirtualClock()
    net = SimNetwork(clock)
    net.register("b", lambda _: None)
    net.crash_node("a")
    assert not net.send(packet())
    net.reboot_node("a")
    net.set_link("a", "b", loss_ratio=1)
    assert not net.send(packet())
    assert net.send(packet("b", "unknown"))
    clock.run()
    assert [r.reason for r in net.records] == ["sender_crashed", "packet_loss", "unregistered_receiver"]
    assert net.accounting() == dict(attempts=3, transmitted=2, scheduled=1,
                                    delivered=0, dropped=3, pending=0, transit_drops=1)


def test_nested_partition_directional_loss_and_late_release():
    clock = VirtualClock()
    net = SimNetwork(clock)
    net.register("a", lambda _: None)
    net.register("b", lambda _: None)
    for start, end in [(10, 100), (20, 30)]:
        net.add_fault(FaultEvent(start, end, FaultType.LINK_DROP, ("a", "b")))
    net.add_fault(FaultEvent(25, 130, FaultType.ASYMMETRIC_LOSS, ("a", "b"), {"loss_ratio": 1}))
    net.add_fault(FaultEvent(0, 130, FaultType.LINK_DELAY, ("a", "b"), {"delay_ms": 8}))
    net.add_fault(FaultEvent(5, 10, FaultType.LINK_DELAY, ("a", "b"), {"delay_ms": 6}))
    clock.advance_to(5)
    assert net.send(packet()) and net.records[-1].scheduled_at == 29
    for now in (10, 25, 30, 99):
        clock.advance_to(now)
        assert not net.send(packet()) and net.records[-1].reason == "link_drop"
    assert net.records[0].delivered
    clock.advance_to(100)
    assert not net.send(packet()) and net.records[-1].reason == "packet_loss"
    assert net.send(packet("b", "a")) and net.records[-1].scheduled_at == 118
    clock.advance_to(130)
    assert net.send(packet()) and net.records[-1].scheduled_at == 140


def test_nested_drift_restores_baseline_and_empty_intervals_do_nothing():
    clock = VirtualClock()
    net = SimNetwork(clock)
    edge = ("a", "b")
    net.set_link(*edge, 5, 1, .05)
    net.add_fault(FaultEvent(10, 100, FaultType.DRIFT_SHIFT, edge, {"mean_ms": 14, "loss_ratio": .4}))
    net.add_fault(FaultEvent(20, 40, FaultType.DRIFT_SHIFT, edge, {"mean_ms": 32}))
    net.add_fault(FaultEvent(40, 40, FaultType.NODE_CRASH, ("a",)))
    for now, mean, loss in [(10, 14, .4), (20, 32, .4), (40, 14, .4), (100, 5, .05)]:
        clock.advance_to(now)
        assert (net.links[edge].mean_ms, net.links[edge].loss_ratio) == (mean, loss)
    assert not net.crashed and "a" not in net.boot_ids
    with pytest.raises(ValueError):
        net.add_fault(FaultEvent(1, 20, FaultType.NODE_CRASH, ("a",)))
    assert len(net.faults) == 3


def test_packet_volume_and_loss_do_not_shift_independent_latency_draws():
    def run(noise, loss):
        clock = VirtualClock()
        net = SimNetwork(clock, 21)
        net.set_link("a", "b", 12, 4, loss)
        net.register("b", lambda _: None)
        rows = []
        for t in range(0, 1000, 10):
            clock.advance_to(t)
            for _ in range(noise):
                net.send(packet("a", "b", MessageType.VOTE_REQ))
                net.send(packet("c", "b"))
            net.send(packet())
            rows.append(net.records[-1])
        clock.run()
        return [(r.dropped, r.delivery_at) for r in rows]
    base = run(0, .3)
    assert run(4, .3) == run(0, .3) == base
    no_loss = run(0, 0)
    assert any(dropped for dropped, _ in base)
    assert all(at == other[1] for (dropped, at), other in zip(base, no_loss) if not dropped)


def test_correlated_witness_reply_rejects_old_duplicate_and_future_evidence():
    clock = VirtualClock()
    net = SimNetwork(clock)
    node = RaftNode("a", ["b", "c"], clock, net, heartbeat_interval_ms=40)
    node.current_term = 1
    node.query_witnesses("b")
    node.query_witnesses("b")
    def reply(number, heard):
        return Message("c", "a", 1, MessageType.WITNESS_RESP,
                       payload={"target": "b", "probe_id": number, "last_heard": heard})
    node.receive(reply(1, 0))
    node.receive(reply(2, 1))
    assert not node.probes.replies["b"] and not node.peer_heard_map
    node.receive(reply(2, 0))
    node.receive(reply(2, -1))
    assert node.probes.replies["b"] == {"c": 0}
    node.query_witnesses("b")
    clock.advance_to(81)
    node.receive(reply(3, 80))
    assert not node.probes.replies["b"]
    node.query_witnesses("b")
    node.on_reboot(1)
    node.receive(reply(4, 80))
    assert not node.probes.replies


def test_positive_witness_expires_with_round_even_when_contact_is_newer():
    clock = VirtualClock()
    node = RaftNode("a", ["b", "c"], clock, SimNetwork(clock), heartbeat_interval_ms=40)
    node.query_witnesses("b")
    clock.advance_to(75)
    body = dict(target="b", probe_id=1, last_heard=70, target_boot_id=1)
    node.receive(Message("c", "a", 0, MessageType.WITNESS_RESP, payload=body))
    assert node.probes.fresh("b", 0, 1) == {"c"}
    clock.advance_to(81)
    assert not node.probes.fresh("b", 0, 1)
    assert not node.query_witnesses("b")


def test_future_term_witness_request_cannot_advance_term_or_reset_timeout():
    clock = VirtualClock()
    node = RaftNode("a", ["b", "c"], clock, SimNetwork(clock))
    node.start()
    before = node.current_term, node.role, node.voted_for, node._election_epoch
    node.receive(Message("c", "a", 3, MessageType.WITNESS_REQ,
                         payload={"target": "b", "probe_id": 1}))
    assert (node.current_term, node.role, node.voted_for, node._election_epoch) == before


def test_stale_pulse_and_alternate_round_cannot_be_reused():
    clock = VirtualClock()
    net = SimNetwork(clock)
    evidence = PulseEvidence(net)
    clock.advance_to(100)
    evidence.request(100)
    for pulse in (100, 0):
        evidence.receive(Message("leader", "observer", 1, MessageType.HEARTBEAT,
                                 payload={"pulse": pulse}))
    assert evidence.latest["observer"][2] == 100
    evidence.receive(Message("a", "observer", 1, MessageType.WITNESS_RESP,
                             payload={"target": "leader", "pulse": 0, "seen": (0, 0, 0)}))
    assert not evidence.reports
    probe = AlternateProbe(clock, 77)
    probe.request(100)
    probe.reset_gap()
    clock.advance_to(150)
    assert probe.confirmed == -1 and probe.boot_id is None


def test_stale_negative_witnesses_cannot_confirm_crash():
    labeler = ProtocolSelfLabeler()
    labeler.suspect(0, "a", np.zeros(10), 0)
    for witness in "bcd":
        labeler.observe_witness(5, "a", witness, True, False, None)
    assert labeler.expire(2000)[0].label is FailureLabel.UNRESOLVED


def test_timer_resets_never_replay_stale_advice():
    planner = SafeRaftPlanner(40, 20, 5)
    clock = VirtualClock()
    node = RaftNode("a", ["b"], clock, SimNetwork(clock), timeout_planner=planner)
    for term, leader in [(1, "b"), (1, None), (2, "b")]:
        planner.plan(np.array([.9, .05, .05]), True, .1, 1)
        node.current_term, node.leader_id = term, leader
        assert 150 <= planner.get_timeout_decision(node, leader) <= 300
        assert planner.last_decision.mode == "fallback"


@pytest.mark.parametrize("field", ["model_version", "evidence_version", "term", "leader", "plan"])
def test_delayed_advice_invalidated_by_context(field):
    clock = VirtualClock()
    node = RaftNode("a", ["b", "c"], clock, SimNetwork(clock))
    node.current_term, node.leader_id, node.role = 1, "b", Role.FOLLOWER
    gate = ProvisionalLeaderGate(SafeRaftPlanner(40, 20, 5))
    begin_recovery(node, gate, np.array([.9, .05, .05]), True, .1, WitnessBudget(0, 10, 5))
    epoch = node._election_epoch
    if field == "term":
        node.current_term += 1
    elif field == "leader":
        node.leader_id = "c"
    elif field == "plan":
        gate.planner.plan(np.array([.1, .8, .1]), True, .1, 1)
    else:
        setattr(node, field, 1)
    clock.advance_to(10)
    assert node._election_epoch == epoch


def test_ground_truth_precedence_is_independent_of_fault_order_and_resolution():
    faults = [FaultEvent(10, 100, FaultType.NODE_CRASH, ("leader",)),
              FaultEvent(20, 200, FaultType.NODE_CRASH, ("leader",)),
              FaultEvent(0, 230, FaultType.LINK_DROP, ("leader", "observer")),
              FaultEvent(0, 300, FaultType.LINK_DELAY, ("leader", "observer"))]
    for order in (faults, faults[::-1]):
        assert [int(independent_state(order, t)) for t in (0, 10, 100, 199, 200, 230)] == [0, 1, 1, 1, 0, 2]


def test_gap_census_includes_unresolved_and_pending():
    a = list(gap_records(1042, "isolation"))
    b = list(gap_records(1042, "crash", guarded=True, end_ms=4500))
    result = census(a+b)
    assert result["unresolved"]["truth"]["0"] == 4
    assert result["pending"]["truth"]["1"] == 1
    assert result["all"]["count"] == 5
    assert not result["resolved"]["count"]


def test_crash_and_complete_partition_have_same_visible_prefix():
    crash, _, _, actual = stream(1042, "crash")
    partition, _, _, other = stream(1042, "leader_partition")
    assert actual[40] == 1 and other[40] == 0
    for left, right in zip(crash[40:60], partition[40:60]):
        np.testing.assert_array_equal(left["vector"], right["vector"])
        assert left["witness_reports"] == right["witness_reports"]
    visible, _, _, _ = stream(1042, "burst")
    assert visible[40]["alive"] == 3 and crash[40]["alive"] == 0


def test_binary_alarm_duration_and_denominators():
    with pytest.raises(ValueError):
        detector_metrics([True], [False, True])
    result = detector_metrics([False, True, True, False], [True, True, True, True])
    assert result["healthy_ms"] == 200 and result["false_ms"] == 200
    assert result["censored_mistakes"] == 2 and result["active_at_crash"] == 1
    assert result["detection_ms"] == [90]


def test_witness_selection_does_not_consume_election_draws():
    from src.core.election_timing import election_timeout
    def draw(count):
        clock = VirtualClock()
        node = RaftNode("a", ["b", "c", "d", "e"], clock, SimNetwork(clock, 1234))
        for _ in range(count):
            node.query_witnesses("b", 2)
        return [election_timeout(node) for _ in range(10)]
    assert draw(0) == draw(17)


def test_simulated_gap_truth_is_anchored_to_send_not_resolution():
    def plan(net):
        net.add_fault(FaultEvent(4000, 4100, FaultType.NODE_CRASH, ("leader",)))
        net.add_fault(FaultEvent(4050, 4200, FaultType.NODE_CRASH, ("leader",)))
        net.add_fault(FaultEvent(4100, 4400, FaultType.LINK_DROP, ("leader", "observer")))
    rows = list(gap_records(10, "custom", plan=plan))
    assert len(rows) == 1
    assert rows[0]["truth"] == FailureLabel.CRASH
    assert rows[0]["pulse"] == 4000 and rows[0]["resolution_boot"] == 1
    assert rows[0]["resolved_ms"] == 4490
