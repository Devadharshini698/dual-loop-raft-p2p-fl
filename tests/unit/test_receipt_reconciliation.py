"""Local journal recovery using the real record format and an isolated receipt service."""
from hashlib import sha256
import json
from unittest.mock import Mock

import numpy as np
import pytest

pytest.importorskip("flwr")
from flwr.common import ndarrays_to_parameters
from flowerapp.dual_loop_flower import contribution_transport, recovery_study as study


@pytest.fixture
def journal(tmp_path):
    cfg = dict(session="job", receipt_round=2, study_dir=str(tmp_path), authority=1)
    paths = {}
    for logical in (10, 2, 1):
        ctx = dict(receipt_session="job", receipt_round=logical,
                   receipt_base=sha256(str(logical).encode()).hexdigest())
        params = ndarrays_to_parameters([np.full((6, 3), float(logical)), np.zeros(3)])
        study.remember(cfg | ctx, dict(ctx, contributor_id="node1"), params, 90)
        paths[logical] = study.location(cfg, "node1", logical)
    return cfg, paths


def set_fields(path, **updates):
    row = json.loads(path.read_bytes())
    study.store(path, row | updates)


def responses(monkeypatch, cases):
    calls = []

    def lookup(port, request):
        calls.append(request["round"])
        mode = cases.get(request["round"], "ok")
        if isinstance(mode, Exception):
            raise mode
        reply = dict(state="committed", id=request["id"], digest=request["digest"])
        if mode in ("unknown", "rejected", "pending"):
            return {"state": mode}
        if mode != "ok":
            reply[mode] = "wrong"
        return reply

    monkeypatch.setattr(contribution_transport, "exchange", lookup)
    return calls


@pytest.mark.parametrize("problem,reason", [
    (TimeoutError(), "transport"), (EOFError(), "transport"), (ConnectionResetError(), "transport"),
    ("unknown", "unknown"), ("rejected", "rejected"), ("pending", "pending"),
    ("id", "mismatched id"), ("digest", "mismatched digest"), ("extra", "malformed receipt"),
    (ValueError("duplicate JSON key"), "invalid response frame"),
])
def test_failed_first_does_not_starve_second(journal, monkeypatch, problem, reason):
    cfg, paths = journal
    first, future = paths[1].read_bytes(), paths[10].read_bytes()
    calls = responses(monkeypatch, {1: problem})
    with pytest.raises(ValueError, match="1/2 unresolved") as error:
        study.reconcile(cfg, "node1")
    assert "round 1" in str(error.value) and reason in str(error.value)
    assert calls == [1, 2]
    assert paths[1].read_bytes() == first and paths[10].read_bytes() == future
    assert json.loads(paths[2].read_bytes())["state"] == "committed"
    committed = paths[2].read_bytes()
    calls = responses(monkeypatch, {})
    study.reconcile(cfg, "node1")
    study.reconcile(cfg, "node1")
    assert calls == [1] and paths[2].read_bytes() == committed


def test_success_numeric_order_and_no_second_application(journal, monkeypatch):
    cfg, paths = journal
    cfg.update(receipt_round=10)
    calls = responses(monkeypatch, {})
    hook = Mock()
    monkeypatch.setattr(study, "trigger", hook)
    study.reconcile(cfg, "node1")
    study.reconcile(cfg, "node1")
    assert calls == [1, 2, 10]
    assert [c.args[1:] for c in hook.call_args_list] == [("C13", i, "node1") for i in calls]
    assert all(json.loads(p.read_bytes())["state"] == "committed" for p in paths.values())


def test_all_unconfirmed_report_individually(journal, monkeypatch, capsys):
    cfg, paths = journal
    calls = responses(monkeypatch, {1: TimeoutError(), 2: "rejected"})
    with pytest.raises(ValueError, match="2/2 unresolved.*1.*TimeoutError.*2.*rejected"):
        study.reconcile(cfg, "node1")
    assert calls == [1, 2]
    assert capsys.readouterr().out.count("RECEIPT_UNRESOLVED") == 2
    assert all(json.loads(p.read_bytes())["state"] == "pending" for p in paths.values())


@pytest.mark.parametrize("bad", [
    {"client": "node2"}, {"receipt_session": "other"}, {"receipt_round": 2},
    {"receipt_round": True}, {"state": "unknown"}, {"digest": "0" * 64},
    {"contribution_id": "0" * 64}, {"samples": 91}, {"receipt_base": "0" * 64},
])
def test_local_integrity_failure_stops_before_lookup(journal, monkeypatch, bad):
    cfg, paths = journal
    set_fields(paths[1], **bad)
    calls = responses(monkeypatch, {})
    with pytest.raises(ValueError):
        study.reconcile(cfg, "node1")
    assert calls == []


@pytest.mark.parametrize("raw", [b"{", b'{"client":"node1","client":"node1"}'])
def test_malformed_journal(journal, monkeypatch, raw):
    cfg, paths = journal
    paths[1].write_bytes(raw)
    calls = responses(monkeypatch, {})
    with pytest.raises(ValueError):
        study.reconcile(cfg, "node1")
    assert not calls and paths[1].read_bytes() == raw


def test_journal_replace_denied_is_fatal(journal, monkeypatch):
    cfg, paths = journal
    original = paths[1].read_bytes()
    calls = responses(monkeypatch, {})
    with monkeypatch.context() as patch:
        patch.setattr(study.os, "replace", Mock(side_effect=PermissionError("replace denied")))
        with pytest.raises(PermissionError, match="replace denied"):
            study.reconcile(cfg, "node1")
    assert calls == [1] and paths[1].read_bytes() == original


def test_interruption_before_acknowledgement_keeps_pending(journal, monkeypatch):
    cfg, paths = journal
    calls = responses(monkeypatch, {})
    monkeypatch.setattr(study, "trigger", Mock(side_effect=RuntimeError("stop C13")))
    with pytest.raises(RuntimeError, match="stop C13"):
        study.reconcile(cfg, "node1")
    assert calls == [1] and json.loads(paths[1].read_bytes())["state"] == "pending"
