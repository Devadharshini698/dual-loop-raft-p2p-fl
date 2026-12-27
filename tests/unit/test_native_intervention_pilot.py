"""An intervention requires observed delivery and an installed timer, not a marker alone."""
import json

import pytest

from run_native_intervention_pilot import window_summary
from run_native_udp_intervention_pilot import summarize


def write_events(root, rows):
    path = root / "runs" / "demo"
    path.mkdir(parents=True)
    (path / "node1.jsonl").write_text("\n".join(json.dumps(row) for row in rows), encoding="utf8")


def test_proposed_timeout_is_not_counted_as_installed(tmp_path):
    marker = dict(id="fault-1", started_utc="2026-01-01T00:00:00+00:00",
                  post_window_utc="2026-01-01T00:00:01+00:00", to="node1")
    (tmp_path / "directional-fault.json").write_text(json.dumps(marker), encoding="utf8")
    rows = [dict(event="prediction", utc="2026-01-01T00:00:00.5+00:00", node_id="node1",
                 timer_applied=False, timeout_ms=375),
            dict(event="prediction", utc="2026-01-01T00:00:00.6+00:00", node_id="node1",
                 timer_applied=True, timeout_ms=375, installed_remaining_ms=100)]
    write_events(tmp_path, rows)
    result = window_summary(tmp_path, "directional")
    assert result["applied_advice"] == 1
    assert result["delivered_drops"] == 0


def test_scheduled_fault_without_delivered_drop_is_rejected(tmp_path):
    (tmp_path / "directional-fault.json").write_text(json.dumps(dict(
        id="fault-1", started_utc="2026-01-01T00:00:00+00:00",
        post_window_utc="2026-01-01T00:00:01+00:00")), encoding="utf8")
    (tmp_path / "leader-crash-fault.json").write_text(json.dumps(dict(
        started_utc="2026-01-01T00:00:02+00:00",
        successor_utc="2026-01-01T00:00:03+00:00")), encoding="utf8")
    write_events(tmp_path, [])
    with pytest.raises(ValueError, match="not delivered"):
        summarize(tmp_path, "standard")
