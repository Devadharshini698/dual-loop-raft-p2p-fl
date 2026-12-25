from src.partition_guard import checked_alarm
from run_partition_study import trial, configure
from src.fault_stream import stream


def test_reply_window_expires_and_never_invents_alarm():
    rows = [dict(time=i*100, confirmed=i==0, received=False) for i in range(6)]
    assert list(checked_alarm(rows, [True]*6)) == [False]*4+[True]*2
    assert not any(checked_alarm(rows, [False]*6))


def test_alternate_path_cannot_answer_for_dead_peer():
    for case in ('Permanent crash','Crash during partition','Restart during partition'):
        samples, _, _ = stream(92001,'custom',guarded=True,plan=lambda n: configure(n,92001,case))
        assert any(s['down'] for s in samples)
        assert all(not s['confirmed'] for s in samples if s['down'])


def test_partition_probe_preserves_original_message_history():
    base, labels, _ = stream(300,'extended_partition',guarded=True)
    rows, checked, _ = stream(300,'custom',guarded=True,plan=lambda n: configure(n,300,'Original 5 s'))
    assert [(s['seen'],s['alive'],s['replies']) for s in base] == [
        (s['seen'],s['alive'],s['replies']) for s in rows]
    assert [x.label for x in labels] == [x.label for x in checked]
    assert sum(s['confirmed'] for s in rows) == 50


def test_alarm_retains_permanent_crash_and_handles_partition():
    crash = trial(92002,'Permanent crash')
    assert crash['before']['delays'] == crash['after']['delays']
    assert crash['after']['misses'] == 0
    assert trial(92002,'Variable partition')['after']['false_ms'] == 0
    blocked = trial(92002,'All paths blocked')
    assert blocked['after']['false_ms'] > 0
