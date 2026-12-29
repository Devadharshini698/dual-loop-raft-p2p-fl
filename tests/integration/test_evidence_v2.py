"""Synthetic verifier fixtures only. These are not native trial observations."""
import ast
import json
import os
from pathlib import Path
import shutil
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from evidence_v2 import durable as v, journal as j


@pytest.fixture
def directory(monkeypatch):
    root=Path("work")/("journal-test-"+uuid.uuid4().hex)
    root.mkdir(parents=True)
    monkeypatch.setenv("EVIDENCE_V2_PATH",str(root))
    monkeypatch.setenv("EVIDENCE_V2_KEY","C9")
    monkeypatch.setenv("EVIDENCE_V2_ATTEMPT","a")
    monkeypatch.setattr(j,"SEQ",0)
    monkeypatch.setattr(j,"LOCAL",2)
    yield root
    shutil.rmtree(root)


@pytest.fixture
def boundary():
    members=[dict(client=f"node{i}",digest=str(i),contribution_id=str(i),samples=90) for i in range(1,6)]
    info=dict(base="base",manifest_sha256="manifest",aggregate="sum",positions=[[2,3]])
    events=[]
    for i,m in enumerate(members):
        for name in ("RECEIVED","VALIDATED","COLLECTED"):
            events.append(dict(m,event="CONTRIBUTION_"+name,token=str(i)*64,route="direct",
                               base="base",seq=len(events)+1))
    for name in ("MEMBERSHIP_SELECTED","MANIFEST_STAGED","AGGREGATE_COMPUTED",
                 "RAFT_AUTHORIZATION_CONFIRMED","CRASH_INJECTION_ARMED"):
        events.append(dict(event=name,base="base",manifest="manifest",members=members,
                           aggregate="sum",index=2,term=3,seq=len(events)+1))
    return events,info,members


def test_console_missing(boundary):
    v.phase(*boundary,"N2","C9")
    v.console("",boundary[0])


@pytest.mark.parametrize("defect",["none","four","duplicate","identity","payload","early","wrong_commit",
                                  "premature_checkpoint","late_collection","wrong_base","missing_staging"])
def test_boundary_rejections(boundary,defect):
    e=boundary[0]
    if defect=="none":
        e[:]=[x for x in e if x["event"]!="CONTRIBUTION_COLLECTED"]
    if defect=="four": del e[2]
    if defect=="duplicate": e[2]["token"]=e[5]["token"]
    if defect=="identity": e[2]["contribution_id"]="wrong"
    if defect=="payload": e[2]["digest"]="wrong"
    if defect=="early": e[-2],e[-3]=e[-3],e[-2]
    if defect=="wrong_commit": e[-2]["index"]=8
    if defect=="premature_checkpoint": e.insert(-1,dict(e[-2],event="CHECKPOINT_PERSISTED"))
    if defect=="late_collection": e.append(e.pop(14))
    if defect=="wrong_base": e[2]["base"]="x"
    if defect=="missing_staging": del e[-4]
    with pytest.raises(ValueError):
        v.phase(*boundary,"N2","C9")


@pytest.mark.parametrize("log",["COLLECTED "+"f"*64,"configure_evaluate","RECEIVED "+"a"*64])
def test_conflicting_console(boundary,log):
    with pytest.raises(ValueError):
        v.console(log,boundary[0])


@pytest.mark.parametrize("change",["exit","round","pid","boot","after"])
def test_marker_alone(change):
    marker=dict(point="C9",round=2,pid=12,boot="a",client=None)
    armed=dict(marker,logical=2,role="server",event="CRASH_INJECTION_ARMED",local=2)
    events=[armed]
    observed=dict(journal="12-a.jsonl",exit=86)
    v.termination(events,marker,observed,"C9")
    if change=="exit": observed["exit"]=259
    if change=="round": armed["logical"]=3
    if change=="boot": armed["boot"]="replacement"
    if change=="pid": armed["pid"]=13
    if change=="after": events.append(dict(armed,event="CHECKPOINT_PERSISTED"))
    with pytest.raises(ValueError):
        v.termination(events,marker,observed,"C9")


@pytest.mark.parametrize("key,attempt",[("other","a"),("C9","other")])
def test_provenance(directory,key,attempt):
    j.emit("SERVER_STARTED",0)
    with pytest.raises(ValueError):
        v.read(directory,key,attempt)


def test_torn(directory):
    j.emit("SERVER_STARTED",0)
    with next(directory.glob("*.jsonl")).open("ab") as f:
        f.write(b'{"incomplete":')
    with pytest.raises(ValueError,match="torn"):
        v.read(directory,"C9","a")


def test_concurrent(directory):
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda _:j.emit("CLIENT_SUBMITTED",2),range(20)))
    assert [r["seq"] for r in v.read(directory,"C9","a")]==list(range(1,21))


def test_sync_failure(directory,monkeypatch,capsys):
    def broken(fd):
        raise OSError("fsync failed")
    monkeypatch.setattr(os,"fsync",broken)
    j.emit("SERVER_STARTED",0)
    assert "EVIDENCE_WRITE_FAILED" in capsys.readouterr().err
    with pytest.raises(ValueError):
        v.read(directory,"C9","a")


def test_unavailable_recovery(directory,monkeypatch,capsys):
    monkeypatch.setenv("EVIDENCE_V2_PATH",str(directory/"missing"))
    j.emit("RECOVERY_STARTED",1)
    assert "EVIDENCE_WRITE_FAILED" in capsys.readouterr().err
    with pytest.raises(ValueError):
        v.read(directory,"C9","a")


def test_no_recovery_input():
    tree=ast.parse(Path(j.__file__).read_text(encoding="utf-8-sig"))
    assert not any(isinstance(n,ast.Attribute) and n.attr in
                   {"read","read_text","read_bytes","loads","load","glob"} for n in ast.walk(tree))
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=="open":
            assert set(n.value for n in ast.walk(node.args[0]) if isinstance(n,ast.Constant)
                       and isinstance(n.value,str))=={"xb","ab"}


def test_disabled(directory,monkeypatch):
    monkeypatch.delenv("EVIDENCE_V2_PATH")
    j.emit("SERVER_STARTED",0)
    assert not list(directory.iterdir())



def test_live_hooks_and_observational_isolation(directory,monkeypatch):
    import importlib
    import sys
    from types import SimpleNamespace
    import numpy as np
    from flwr.common import ndarrays_to_parameters
    folder=directory/"hookfixture"
    shutil.copytree("flowerapp/dual_loop_flower",folder,ignore=shutil.ignore_patterns("__pycache__"))
    for module in ("server_app","journal","native_delivery","recovery_study","client_app"):
        shutil.copyfile(Path("evidence_v2")/(module+".py"),folder/(module+".py"))
    monkeypatch.syspath_prepend(str(directory.resolve()))
    app=importlib.import_module("hookfixture.server_app")
    importlib.import_module("hookfixture.client_app")
    mod=importlib.import_module("hookfixture.native_delivery")
    ctx=dict(receipt_session="healthy",receipt_round=2,receipt_base="a")
    params=ndarrays_to_parameters([np.zeros((6,3)),np.zeros(3)])
    meta=dict(ctx,node_id="node1",contributor_id="node1")
    body=dict(metrics=meta,count=90,tensors=[mod.base64.b64encode(t).decode() for t in params.tensors],version=1)
    token=mod.fingerprint(body)
    collector=mod.Collector(0,0,"",1)
    try:
        collector.begin(ctx)
        collector.receive(dict(route="direct",token=token,body=body))
        control=SimpleNamespace(parameters=SimpleNamespace(tensors=[]),num_examples=0,
                                metrics=dict(token=token,contributor_id="node1"))
        assert len(collector.collect([(None,control)]))==1
    finally:
        collector.close()
    assert [e["event"] for e in v.read(directory,"C9","a")]==[
        "CONTRIBUTION_RECEIVED","CONTRIBUTION_VALIDATED","CONTRIBUTION_COLLECTED"]
    exercise_authorization(app,ctx,directory,monkeypatch)
    for name in list(sys.modules):
        if name.startswith("hookfixture"):
            monkeypatch.delitem(sys.modules,name)


def exercise_authorization(app,ctx,directory,monkeypatch):
    from types import SimpleNamespace
    import numpy as np
    from unittest.mock import Mock
    state=SimpleNamespace(min_fit_clients=1,manifest_commit=Mock(),collector=None,
                          checkpoint=Mock(),round_offset=1,_study_event=Mock())
    state.manifest_commit.aggregate.return_value=[np.zeros((6,3)),np.zeros(3)]
    staged=({"round":2,"base":"a"},[{"signature":[3,"node1"]}])
    state.manifest_commit.authorize.side_effect=TimeoutError
    with pytest.raises(TimeoutError):
        app.RaftGatedFedAvg._complete_manifest(state,ctx,staged,0)
    assert not v.subset(v.read(directory,"C9","a"),"RAFT_AUTHORIZATION_CONFIRMED")
    state.checkpoint.save.assert_not_called()
    state.manifest_commit.authorize.side_effect=None
    state.manifest_commit.authorize.return_value=(4,3)
    monkeypatch.setenv("EVIDENCE_V2_PATH",str(directory/"missing"))
    app.RaftGatedFedAvg._complete_manifest(state,ctx,staged,0)
    state.checkpoint.save.assert_called_once()
    assert state.completed_round==2
