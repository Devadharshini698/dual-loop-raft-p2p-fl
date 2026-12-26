import numpy as np

from src.fault_stream import stream
from src.matched_metrics import detector_metrics, scores
from src.witness_study import EvidenceTrial, Trace
from src.ml.fast_loop import SplitFailureClassifier
from study_workload import continuity


def test_one_episode_for_permanent_silence():
    samples, labels, pending, states = stream(301, "crash")
    assert len(labels) == 1 and pending == 0
    assert labels[0].resolved_ms - labels[0].started_ms == 2000
    assert states[40] == 1 and "down" not in samples[40]


def test_censored_suspicions_and_recurrence():
    data = detector_metrics([False]*6, [False, True, True, False, True, True])
    assert data["mistakes"] == 2 and data["censored_mistakes"] == 1
    assert data["mistake_duration_ms"] == [200]
    assert data["recurrence_ms"] == [300]
    assert data["recovery_samples"] is None
    assert detector_metrics([True]*5, [False]*5)["missed_crashes"] == 1


def test_confusion_counts_third_prediction_as_miss():
    result = scores([0,0,1], [0,2,1], classes=2)
    assert result["matrix"] == [[1,0,1],[0,1,0]]
    assert result["classes"][0]["recall"] == .5


def test_recheck_guard_and_missing_reports():
    trial = EvidenceTrial(Trace.generate(311, 'link', False), 'current_gate', SplitFailureClassifier())
    trial.interrupt()
    trial.replies.clear()
    no_reply = trial.decision_features()
    trial.replies["peer"] = trial.clock.now_ms - 200
    stale = trial.decision_features()
    assert no_reply[2] == 0 and np.isclose(stale[2],1/3)
    assert stale[3] == no_reply[3] == 1
    trial.observer.current_term += 1
    trial.recheck()
    assert not trial.rechecked


def test_expired_round_is_counted_without_training():
    rows = [dict(seed=300, version="Original", completion_ms=None, training_ms=0)]*4
    result = continuity(rows,300,"Original",250)
    assert result["lost"] == 4 and result["availability"] == .5
    assert len(set(result["curve"][1:6])) == 1

def test_guarded_labels_separate_partition_from_reboot():
    from src.fault_stream import stream
    from src.ml.self_labeler import FailureLabel
    for scenario, expected in [('leader_partition', FailureLabel.LINK_FAILURE),
                               ('restart', FailureLabel.CRASH),
                               ('crash', FailureLabel.UNRESOLVED)]:
        samples, labels, pending, states = stream(300, scenario, guarded=True)
        original, _, _, original_states = stream(300, scenario)
        assert [s['seen'] for s in samples] == [s['seen'] for s in original]
        assert states == original_states
        assert labels and not pending
        assert all(label.label == expected for label in labels)
