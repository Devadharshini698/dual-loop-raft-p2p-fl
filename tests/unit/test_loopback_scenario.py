import json
import pytest
from loopback_scenario import read_scenario


def test_observatory_reads_complete_events_only(tmp_path, monkeypatch):
    from server import app
    monkeypatch.setattr(app, 'ROOT', tmp_path)
    assert app.loopback_evidence() is None
    run = tmp_path / 'work' / 'loopback-example'
    logs = run / 'runs' / 'demo'
    logs.mkdir(parents=True)
    (run / 'outage.json').write_text(json.dumps(
        {'from': 'node1', 'to': 'node2', 'start': 0, 'end': 1200000000}))
    (logs / 'node1.jsonl').write_text('{"event":"emulated_drop"}\n{"event":')
    report = app.loopback_evidence()
    assert report['drops'] == 1 and report['matched'] is None
    (run / 'matched_resume_evidence.json').write_text('{"matched":true}')
    assert app.loopback_evidence()['matched'] is True


def test_scenario_rejects_unknown_or_unbounded_actions(tmp_path):
    path=tmp_path/'case.json'
    data=dict(trigger='round_2_staged',source='leader',target='first_follower',
              duration_ms=1200,recovery='consecutive_leader_crashes')
    path.write_text(json.dumps(data))
    assert read_scenario(path)==data
    for change in (dict(duration_ms=3001),dict(duration_ms=True),dict(source='other'),
                   dict(command='execute'),dict(target='external')):
        path.write_text(json.dumps({**data,**change}))
        with pytest.raises(ValueError):
            read_scenario(path)
