"""Windows publication overlap and fail-closed admission, without native experiments."""
from contextlib import contextmanager
import ctypes
import importlib
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace
import uuid

import pytest

from evidence_v21.revision import APP, adapt
from evidence_v21.status_input import read_status


@pytest.fixture
def folder():
    root=Path("work")/("snapshot-test-"+uuid.uuid4().hex)
    root.mkdir(parents=True)
    try:
        yield root
    finally:
        shutil.rmtree(root)


@pytest.fixture
def app(folder,monkeypatch):
    package="trial_"+uuid.uuid4().hex
    tree=folder/package
    shutil.copytree(APP,tree,ignore=shutil.ignore_patterns("__pycache__"))
    for name in ["server_app","journal","native_delivery","recovery_study","client_app"]:
        shutil.copyfile(Path("evidence_v2")/(name+".py"),tree/(name+".py"))
    client=tree/"client_app.py"
    client.write_text(adapt(client.read_text(encoding="utf8")),encoding="utf8")
    shutil.copyfile("evidence_v21/status_input.py",tree/"status_input.py")
    monkeypatch.syspath_prepend(str(folder.resolve()))
    monkeypatch.setenv("EVIDENCE_V2_PATH",str(folder.resolve()))
    monkeypatch.setenv("EVIDENCE_V2_KEY","development")
    monkeypatch.setenv("EVIDENCE_V2_ATTEMPT","fixture")
    module=importlib.import_module(package+".client_app")
    client=object.__new__(module.PhysicalFlowerClient)
    client.node_id="node5"
    client.status_path=folder/"status-node5.json"
    return client


@contextmanager
def published(path,access,share):
    from ctypes import wintypes as w
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
    kernel.CreateFileW.restype=w.HANDLE
    kernel.CloseHandle.argtypes=[w.HANDLE]
    handle=kernel.CreateFileW(str(path),access,share,None,3,128,None)
    if handle==w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


def test_atomic_publication_reader(app):
    status=dict(node_id="node5",leader_id="node1",term=1,boot_id=1)
    app.status_path.write_text(json.dumps(status))
    if os.name=="nt":
        # The writer has DELETE access but allows reads. Do not delete the file.
        with published(app.status_path,0x10000,7):
            with pytest.raises(PermissionError):
                app.status_path.read_text(encoding="utf8")
            assert app._status()==status
    else:
        assert app._status()==status
    replacement=app.status_path.with_suffix(".tmp")
    replacement.write_text(json.dumps(dict(status,term=2)))
    os.replace(replacement,app.status_path)
    assert app._status()["term"]==2


@pytest.mark.parametrize("invalid",["missing","malformed","denied"])
def test_unavailable_status_stays_unavailable(app,invalid,monkeypatch):
    app.status_path.write_text('{"term":1}')
    assert app._status()["term"]==1
    cfg={"receipt_round":4,"evidence_local":3}
    if invalid=="denied" and os.name=="nt":
        with published(app.status_path,0x80000000,0):
            assert app._status(cfg)=={}
    else:
        if invalid=="missing":
            app.status_path.unlink()
        elif invalid=="malformed":
            app.status_path.write_text("{")
        else:
            def denied(*args,**kwargs):
                raise PermissionError()
            monkeypatch.setitem(read_status.__globals__,"open",denied)
            with monkeypatch.context() as m:
                m.setattr("builtins.open",denied)
                assert app._status(cfg)=={}
        if invalid!="denied":
            assert app._status(cfg)=={}
    event=json.loads(next(app.status_path.parent.glob("*.jsonl")).read_text())
    assert (event["event"],event["logical"],event["local"],event["client"])==("STATUS_READ_FAILED",4,3,"node5")
    if invalid=="denied" and os.name=="nt":
        assert event["winerror"]==32
    assert event["error_type"]=={"missing":"FileNotFoundError","malformed":"JSONDecodeError",
                                 "denied":"PermissionError"}[invalid]


def test_no_read_retry(monkeypatch):
    calls=[]
    def denied(*args,**kwargs):
        calls.append(1)
        raise PermissionError()
    monkeypatch.setitem(read_status.__globals__,"open",denied)
    assert read_status("missing","node5",{},SimpleNamespace(emit=lambda *a,**kw:None))=={}
    assert calls==[1]


def test_gate_still_needs_five_matching_signatures(app):
    server=importlib.import_module(type(app).__module__.rsplit(".",1)[0]+".server_app")
    gate=SimpleNamespace(min_agreeing_peers=3,min_fit_clients=5,accepted_term=1,accepted_leader="node1")
    results=[(None,SimpleNamespace(metrics=dict(raft_voter_id=f"node{i}",raft_leader="node1",raft_term=1)))
             for i in range(1,6)]
    original=results[-1][1].metrics
    results[-1][1].metrics=dict(raft_voter_id="",raft_leader="",raft_term=-1)
    eligible=server.RaftGatedFedAvg._eligible_updates
    accepted,selected,reason=eligible(gate,results)
    assert accepted is None and reason=="insufficient_consistent_clients" and len(selected)==4
    results[-1][1].metrics=original
    assert eligible(gate,results)==((1,"node1"),results,None)

