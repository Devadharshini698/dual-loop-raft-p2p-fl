from run_contribution_study import paired_differences, study


def test_paired_study_reproducible_and_reports_actual_contrasts():
    first = study(42)
    assert first == study(42)
    results = paired_differences(first + study(43))
    assert len(results) == 5
    for result in results:
        assert result['runs'] == 2
        assert result['ci_low'] <= result['mean_difference'] <= result['ci_high']
    assert any(r['comparison'] == 'gating_policy_only' for r in first)
