"""A transient Windows schedule read failure must not kill a native peer."""
import json
import threading
import traceback
from pathlib import Path
from types import SimpleNamespace

import pytest

from physical_testbed.dual_audit import audit, inspect_events
from physical_testbed.store import replace_file
from run_loopback_peer import attach, read_outage
from loopback_scenario import validate_scenario


def schedule(number):
    return dict(id=f"fault-{number}", start=1, end=1000,
                **{"from": "node1", "to": ["node2"]})


def test_standalone_directional_scenario_has_distinct_recovery_mode():
    standalone = dict(trigger="between_rounds", source="leader",
                      target="first_follower", duration_ms=300, recovery="none")
    assert validate_scenario(standalone) == standalone
    assert validate_scenario(dict(standalone, trigger="after_learning"))["trigger"] == "after_learning"
    with pytest.raises(ValueError, match="unsupported trigger"):
        validate_scenario(dict(standalone, recovery="consecutive_leader_crashes"))


def test_outage_reader_retries_sharing_violation(tmp_path, monkeypatch):
    path = tmp_path / "outage.json"
    path.write_text(json.dumps(schedule(1)))
    original = Path.read_text
    attempts = [0]

    def flaky(self, *args, **kwargs):
        if self == path and attempts[0] < 2:
            attempts[0] += 1
            raise PermissionError(13, "sharing violation", str(path))
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", flaky)
    assert read_outage(path)[0]["id"] == "fault-1"
    assert attempts == [2]


def test_unreadable_schedule_fails_closed_and_is_reported(tmp_path, monkeypatch):
    path = tmp_path / "outage.json"
    path.write_text(json.dumps(schedule(1)))
    events, sent = [], []
    clock = SimpleNamespace(now_ms=10, call_later=lambda *args: None)
    runtime = SimpleNamespace(config=SimpleNamespace(nodes=[SimpleNamespace(host="127.0.0.1")]),
                              network=SimpleNamespace(send=lambda msg: sent.append(msg) or True),
                              node=SimpleNamespace(protocol_observer=lambda msg: None),
                              logger=SimpleNamespace(write=lambda *args, **kwargs: events.append((args, kwargs))),
                              clock=clock)
    attach(runtime, tmp_path)
    original = Path.read_text

    def denied(self, *args, **kwargs):
        if self == path:
            raise PermissionError(13, "sharing violation", str(path))
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", denied)
    assert runtime.network.send(SimpleNamespace(sender_id="node1", receiver_id="node2")) is False
    assert not sent and events[-1][0][0] == "scenario_read_failure"
    assert inspect_events([dict(event="scenario_read_failure")])[-1]


def test_atomic_schedules_stay_complete_under_concurrent_reads(tmp_path):
    path = tmp_path / "outage.json"
    path.write_text(json.dumps(schedule(0)))
    errors, observed = [], set()

    def write():
        try:
            for number in range(1, 101):
                temporary = tmp_path / "outage.tmp"
                temporary.write_text(json.dumps(schedule(number)))
                replace_file(temporary, path)
        except Exception as error:
            errors.append(("writer", error, traceback.format_exc()))

    def read():
        try:
            for _ in range(150):
                event, targets = read_outage(path)
                assert targets == ["node2"] and event["end"] > event["start"]
                observed.add(event["id"])
        except Exception as error:
            errors.append(("reader", error, traceback.format_exc()))

    threads = [threading.Thread(target=write), *(threading.Thread(target=read) for _ in range(2))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert not any(thread.is_alive() for thread in threads)
    assert not errors and observed, "\n".join(f"{role}: {trace}" for role, _, trace in errors)


def test_incomplete_outage_json_is_never_accepted(tmp_path):
    path = tmp_path / "outage.json"
    path.write_text('{"start":')
    with pytest.raises(json.JSONDecodeError):
        read_outage(path)


def test_scheduled_outage_without_observed_drop_fails_audit(tmp_path):
    state = tmp_path / "state"
    events = tmp_path / "runs" / "demo"
    state.mkdir()
    events.mkdir(parents=True)
    for number in range(1, 6):
        (state / f"node{number}.json").write_text('{"log": [], "commit_index": -1}')
        (events / f"node{number}.jsonl").write_text("")
    (events / "fault-events.jsonl").write_text(
        '{"event":"outage_started","id":"missing-fault"}\n'
        '{"event":"learning_experiment_finished"}\n'
    )
    result = audit(tmp_path, {})
    assert "outage missing-fault had no observed message drop" in result["errors"]
