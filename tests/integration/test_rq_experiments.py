import pytest
import numpy as np
from src.rq_studies import VARIANTS, transfer_data, train_variant
from src.evaluation import make_non_iid_shards, P2PFLTask

from run_evaluation import run_experiments, write_results


@pytest.fixture(scope="module")
def metrics():
    evidence, observations = {}, {}
    return run_experiments(seed=42, evidence=evidence, observations=observations), evidence, observations


def value(rows, rq, variant, metric):
    return next(row["value"] for row in rows
                if row["rq"] == rq and row["variant"] == variant
                and row["metric"] == metric)


def test_rq1_label_noise_uses_observed_gaps(metrics):
    from src.stable_study import examples
    rows, _, observations = metrics
    gaps = list(examples([1042]))
    diagnostics = observations["RQ1"]["extended_diagnostics"]
    census = diagnostics["census"]
    total = census["all"]["count"]
    assert total == sum(census[k]["count"] for k in ("resolved", "pending", "unresolved"))
    assert total == diagnostics["actionable"] + sum(diagnostics["abstentions"].values())
    assert np.sum(diagnostics["protocol_vs_truth"]["matrix"]) == total
    assert np.sum(diagnostics["prediction_vs_truth"]["matrix"]) == total
    assert np.sum(diagnostics["prediction_vs_protocol"]["matrix"]) == census["resolved"]["count"]
    assert observations["RQ1"]["truth"] == [truth for _, truth, _, _ in gaps]
    assert value(rows, "RQ1", "ProtocolMLP", "resolved_gaps") == len(gaps)
    assert value(rows, "RQ1", "ProtocolMLP", "label_noise_rate") == pytest.approx(
        np.mean([truth != derived for _, truth, derived, _ in gaps]), abs=1e-6)
    for name in ("ProtocolMLP", "OracleUpperBoundReference"):
        assert 0 <= value(rows, "RQ1", name, "macro_f1") <= 1


def test_rq2_common_denominators_and_censoring(metrics):
    from src.fault_stream import SCENARIOS
    rows, _, observations = metrics
    assert len(observations["RQ2"]["scenarios"]) == len(SCENARIOS)
    for name in ("Fixed", "Phi", "SWIM", "Bandit", "Frozen", "Online"):
        get = lambda k: value(rows, "RQ2", name, k)
        assert get("recovered_cases") + get("unrecovered_cases") == len(SCENARIOS)
        assert get("false_suspicions_per_healthy_hour") >= 0
        assert get("missed_crashes") >= 0
        assert (get("recovery_samples") is None) == (get("recovered_cases") == 0)


def test_rq3_shared_budgets_and_labels(metrics, monkeypatch):
    from src.ml.fast_loop import SplitFailureClassifier
    rows, _, observations = metrics
    peers, (_, truth) = transfer_data(42)
    expected = [(x[i].tobytes(), int(y[i])) for i in range(100) for x, y in peers]
    calls = []
    fit = SplitFailureClassifier.partial_fit
    def record(self, x, label, *args, **kwargs):
        calls.append((x.tobytes(), label))
        return fit(self, x, label, *args, **kwargs)
    monkeypatch.setattr(SplitFailureClassifier, "partial_fit", record)
    for name, settings in VARIANTS.items():
        calls.clear()
        train_variant(42, peers, settings)
        assert calls == expected
        assert value(rows, "RQ3", name, "update_count") == len(calls)
        support = value(rows, "RQ3", name, "crash_support_count")
        predicted = np.array(observations["RQ3"][name]["peer_predictions"])
        assert predicted.shape == (5, len(truth))
        assert value(rows, "RQ3", name, "crash_hit_count") == np.sum(predicted[:, truth == 1] == 1)
        assert value(rows, "RQ3", name, "false_crash_count") == np.sum(predicted[:, truth != 1] == 1)
        assert support == 5 * sum(truth == 1)
        assert value(rows, "RQ3", name, "rare_crash_recall") == pytest.approx(
            value(rows, "RQ3", name, "crash_hit_count") / support, abs=1e-6)
        assert 0 <= value(rows, "RQ3", name, "cold_start_macro_f1") <= 1


def test_rq4_workload_accounting(metrics):
    rows, _, observations = metrics
    task = P2PFLTask(*make_non_iid_shards(seed=42))
    task.run_round(False)
    for _ in range(8):
        task.run_round()
    assert observations["RQ4"]["validation_curve"] == task.metrics.round_accuracy
    get = lambda k: value(rows, "RQ4", "P2PFL", k)
    assert get("final_accuracy") == pytest.approx(task.test_accuracy(), abs=1e-6)
    assert get("time_to_target_accuracy") == task.metrics.virtual_time_to_target_ms
    assert get("stalled_rounds") == task.metrics.stalled_rounds == 1
    assert get("model_parameter_bytes") == task.model_bytes
    assert get("client_parameter_bytes") == task.metrics.message_bytes
    assert get("wall_time_per_round") >= 0


def test_rq5_matched_event_measurements(metrics):
    rows, evidence, _ = metrics
    first, second = evidence.values()
    from src.rq_studies import recovery_trials
    assert evidence == recovery_trials(42)
    assert [(r["trace"], r["feature_digest"]) for r in first] == [
        (r["trace"], r["feature_digest"]) for r in second]
    for name, trials in evidence.items():
        stalls, changes = [], 0
        for trial in trials:
            events = trial["events"]
            completed = [e for e in events if e["kind"] == "committed_round"]
            changes += sum(e["kind"] == "link_leader_change" for e in events)
            assert trial["election_starts"] == len(trial["election_requests"])
            assert trial["elections_during_fault"] == sum(
                trial["fault_ms"] <= event["at"] < trial["fault_ms"] + trial["outage_ms"]
                for event in trial["election_events"])
            assert trial["schedule"] == "fixed_initial_leader"
            network = trial["network"]
            assert network["attempts"] == network["delivered"] + network["dropped"] + network["pending"]
            assert network["scheduled"] == network["delivered"] + network["transit_drops"] + network["pending"]
            assert trial["transfers"] == sum(e["kind"] == "buffer_release" for e in events)
            if completed:
                assert len(completed) == 1 and trial["duplicate_updates_applied"] == 0
                assert completed[0]["digest"] == trial["reference_digest"]
                assert trial["completion_ms"] == completed[0]["at"] - trial["fault_ms"]
                assert trial["stall_ms"] == completed[0]["at"] - trial["ready_ms"] >= 0
                if trial["fault"] == "crash":
                    stalls.append(trial["stall_ms"])
            else:
                assert trial["stall_ms"] is None
        assert value(rows, "RQ5", name, "spurious_handovers") == changes
        expected = pytest.approx(np.mean(stalls)) if stalls else None
        assert value(rows, "RQ5", name, "stall_duration") == expected
        assert value(rows, "RQ5", name, "completed") + value(rows, "RQ5", name, "incomplete") == len(trials)


def test_evaluation_writes_markdown_and_csv(metrics, tmp_path):
    import json
    from hashlib import sha256
    rows, evidence, observations = metrics
    summary, csv_path = write_results(rows, tmp_path, evidence, observations)
    other, _ = write_results(rows, tmp_path, evidence)
    assert summary != other
    for path in (summary, csv_path, summary.parent / "rq5_trials.json", summary.parent / "rq1_4_observations.json"):
        meta = json.loads(path.with_name(path.name + ".provenance.json").read_text())
        assert meta["seed"] == 42 and meta["sha256"] == sha256(path.read_bytes()).hexdigest()
        assert all(k in meta for k in ("git_commit", "configuration", "data_source",
                                       "measurement_method", "experiment_type"))
    assert summary.stat().st_size > 200
    assert csv_path.stat().st_size > 200
    assert all(f"## RQ{index}" in summary.read_text(encoding="utf-8")
               for index in range(1, 6))
