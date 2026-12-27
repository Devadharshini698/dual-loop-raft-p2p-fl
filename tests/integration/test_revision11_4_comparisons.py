"""Matched protocol and forwarding controls without superiority assertions."""
from dataclasses import replace

from run_revision11_4 import TREATMENTS
from src.baselines.benchmark import Trial
from src.baselines.benchmark_config import Method
from src.baselines.revision11_4_scenarios import plan


def test_protocol_arms_share_initial_state_faults_and_model():
    rows = [Trial(57000, "leader_crash", m, scenario_plan=plan).run()
            for m in TREATMENTS[:10]]
    assert len({r["schedule_id"] for r in rows}) == 1
    assert len({r["workload"]["reference_digest"] for r in rows}) == 1
    assert all(r["prefix_consistent"] for r in rows)
    assert all(r["workload"]["duplicate_applications"] == 0 for r in rows)
    assert all(r["workload"]["exact_model"] for r in rows if r["status"] == "complete")


def test_forwarding_options_have_same_budget_and_matched_gate():
    rows = {m.name: Trial(57000, "client_to_leader", m, scenario_plan=plan).run()
            for m in TREATMENTS if m.name in ("C_witness_relay", "E_generic_relay",
                                               "K_ungated_generic", "L_local_forward",
                                               "M_evidence_matched")}
    for row in rows.values():
        relay = row["workload"]["relay"]
        assert relay["attempts"] <= relay["counts"].get("opportunities", 0)
        assert relay["attempts"] <= 1
        assert row["prefix_consistent"] and row["workload"]["duplicate_applications"] == 0
    assert rows["C_witness_relay"]["workload"]["relay"]["counts"]["opportunities"] == rows[
        "M_evidence_matched"]["workload"]["relay"]["counts"]["opportunities"]
    assert rows["K_ungated_generic"]["bytes_by_kind"].get("WITNESS_REQ", 0) == 0


def test_optional_protocol_variants_are_disabled_for_historical_method():
    method = Method("standard", "standard")
    assert not method.pre_vote and not method.check_quorum
    assert Trial(57000, "healthy", method, scenario_plan=plan).run() == Trial(
        57000, "healthy", replace(method), scenario_plan=plan).run()
