"""Check treatment isolation and failure retention before native trials."""
import json
import os

import run_matched_policy_pilot as pilot


def test_four_treatments_have_distinct_learning_and_policy_controls(tmp_path):
    config = pilot.load_protocol()
    assert config['arms']['standard']['recovery_policy'] == 'standard'
    assert config['arms']['witness']['recovery_policy'] == 'witness'
    assert config['arms']['local']['share_encoder'] is False
    assert config['arms']['dual']['share_encoder'] is True
    for arm in config['arms']:
        command = pilot.trial_command(config, arm, 42, 'fault', 21000, tmp_path / 'options.json')
        assert '--peer-seed' in command and '--application-seed' in command
        assert command[command.index('--application-seed') + 1] == '10042'
        assert '--raft-faults' in command and '--healthy-only' not in command
        assert ('--learn-cycles' in command) == (arm in ('local', 'dual'))


def test_failed_native_attempt_is_retained(tmp_path, monkeypatch):
    config = pilot.load_protocol()
    monkeypatch.setattr(pilot, 'run_command', lambda command, folder, timeout:
                        dict(command=command, started_utc='start', finished_utc='end',
                             exit_code=5, run=None))
    result = pilot.run_arm(config, 'standard', 42, 21000, tmp_path / 'standard')
    saved = json.loads((tmp_path / 'standard' / 'trial.json').read_text())
    assert result['status'] == saved['status'] == 'failed'
    assert len(saved['attempts']) == 1 and saved['attempts'][0]['exit_code'] == 5


def test_recovery_phase_advice_excludes_warmup(tmp_path):
    run = tmp_path / 'run'
    events = run / 'runs' / 'demo'
    events.mkdir(parents=True)
    marker = run / 'fault-staged'
    marker.touch()
    final = run / 'matched_resume_evidence.json'
    final.write_text('{}')
    os.utime(final, (marker.stat().st_mtime + 10, marker.stat().st_mtime + 10))
    before = marker.stat().st_mtime - 5
    after = marker.stat().st_mtime + 0.01
    rows = [dict(event='prediction', node_id='node1', peer_id='node2',
                 started_ms=1, boot_id=1, classifier_ready=True, timer_applied=True,
                 utc=pilot.datetime.fromtimestamp(time, pilot.timezone.utc).isoformat())
            for time in (before, after)]
    (events / 'node1.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    summary = pilot.learning_summary(run)
    assert summary['applied_advice'] == 2
    assert summary['recovery_phase_advice'] == 1
