"""The native study must preserve denominators and distinguish advice from outcome."""
from native_eval_metrics import decision_metrics, manifest_observation
from run_native_matched_evaluation import plan_rows, protocol
from summarize_native_matched_evaluation import paired


def test_frozen_plan_has_five_independent_matched_blocks():
    rows = plan_rows(protocol())
    assert len(rows) == 40
    assert len({(r["seed"], r["scenario"], r["arm"]) for r in rows}) == 40
    assert {r["seed"] for r in rows} == {101, 102, 103, 104, 105}
    for seed in range(101, 106):
        assert {r["arm"] for r in rows if r["seed"] == seed and
                r["scenario"] == "directional"} == {"standard", "witness", "local", "dual"}


def test_stale_or_uninstalled_proposal_is_not_counted_as_intervention():
    start, end = "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:01+00:00"
    marker = dict(started_utc=start, post_window_utc=end, to="node2")
    rows = [dict(event="prediction", utc="2026-01-01T00:00:00.1+00:00",
                 node_id="node2", classifier_ready=True, model_fresh=False,
                 planner="fallback", fallback_reason="stale_model", timer_applied=False),
            dict(event="prediction", utc="2026-01-01T00:00:00.2+00:00",
                 node_id="node2", classifier_ready=True, model_fresh=True,
                 planner="likely_link", fallback_reason=None, timer_applied=False,
                 timeout_ms=375),
            dict(event="election_timeout", utc="2026-01-01T00:00:00.3+00:00",
                 node_id="node2")]
    result = decision_metrics(rows, marker, "directional")
    assert (result["ready"], result["fresh"], result["eligible"]) == (2, 1, 1)
    assert result["proposed"] == 1 and result["installed"] == 0
    assert result["election_timeouts"] == 1


def test_missing_trials_keep_paired_denominator():
    rows = [dict(seed=seed, scenario=case, arm=arm,
                 status="verified" if seed == 101 else "not_run",
                 installed=0, election_timeouts=1)
            for seed in range(101, 106) for case in ("directional", "crash")
            for arm in ("standard", "witness", "local", "dual")]
    selected = next(p for p in paired(rows) if p["scenario"] == "directional"
                    and p["comparison"] == "dual-standard" and p["metric"] == "installed")
    assert selected["scheduled_n"] == 5 and selected["paired_n"] == 1
    assert selected["missing_seeds"] == [102, 103, 104, 105]


def test_manifest_time_is_first_sampled_commit_not_fault_marker(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    (state / "node1.json").write_text('{"log": [[1, {"type": "flower_round", '
                                     '"session": "resume", "round": 2}]]}')
    rows = [dict(event="status", utc="2026-01-01T00:00:00.1+00:00", commit_index=-1),
            dict(event="status", utc="2026-01-01T00:00:00.7+00:00", commit_index=0)]
    assert manifest_observation(tmp_path, rows, "2026-01-01T00:00:00+00:00") == rows[1]["utc"]
