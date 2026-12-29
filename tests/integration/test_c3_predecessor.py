from unittest.mock import Mock

import numpy as np
from flwr.common import ndarrays_to_parameters
from flowerapp.dual_loop_flower.server_app import RaftGatedFedAvg, RoundCheckpoint


def strategy(completed):
    checkpoint = Mock(spec=RoundCheckpoint)
    checkpoint.experiment = "healthy"
    checkpoint.load.return_value = (completed, 1, "node3", [np.zeros((6,3)), np.zeros(3)])
    server = RaftGatedFedAvg(checkpoint=checkpoint, min_fit_clients=5, min_available_clients=5)
    server.study = {"schedule": {}}
    return server


def test_missing_predecessor_prevents_client_dispatch():
    manager = Mock()
    manager.num_available.return_value = 5
    manager.sample.return_value = list(range(5))
    model = ndarrays_to_parameters([np.zeros((6,3)), np.zeros(3)])
    server = strategy(1)
    assert len(server.configure_fit(1, model, manager)) == 5
    assert server.aggregate_fit(1, [], [RuntimeError("crash")])[0] is None
    for local_round in (2,3,4):
        assert server.configure_fit(local_round, model, manager) == []
    assert manager.sample.call_count == 1
    recovered = strategy(1)
    for local_round in range(1,5):
        instructions = recovered.configure_fit(local_round, model, manager)
        assert len(instructions) == 5
        assert instructions[0][1].config["receipt_round"] == local_round + 1
        recovered.completed_round += 1


def test_legacy_dispatch_stays_compatible():
    server = strategy(1)
    server.study = {}
    manager = Mock()
    manager.num_available.return_value = 5
    manager.sample.return_value = list(range(5))
    model = ndarrays_to_parameters([np.zeros((6,3)), np.zeros(3)])
    assert len(server.configure_fit(2, model, manager)) == 5
    assert server.aggregate_fit(2, [], [])[1]["raft_gate"] == "round_out_of_order"


import json
import shutil
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from flwr.common import parameters_to_ndarrays
from flowerapp.dual_loop_flower import recovery_study
from flowerapp.dual_loop_flower.manifest_commit import ManifestCommit


@pytest.fixture
def journal_dir():
    root = (Path("work") / ("c3-test-"+uuid.uuid4().hex)).resolve()
    root.mkdir(parents=True)
    try:
        yield root
    finally:
        shutil.rmtree(root)


def restart(root):
    checkpoint = RoundCheckpoint(root/"client-test.db","healthy",6)
    committer = ManifestCommit(checkpoint, root/"inbox", root)
    # Isolate Flower scheduling and SQLite behavior from native consensus.
    committer.authorize = Mock(return_value=(0,1))
    server = RaftGatedFedAvg(checkpoint=checkpoint, manifest_commit=committer,
                              min_fit_clients=5, min_available_clients=5)
    server.study = {"schedule":{}}
    return server


def fit_round(server, root, local, model, drop=False):
    manager = Mock()
    manager.num_available.return_value = 5
    manager.sample.return_value = list(range(5))
    tasks = server.configure_fit(local,model,manager)
    results = []
    for i, instruction in tasks:
        node = f"node{i+1}"
        config = dict(instruction.config,study_dir=str(root),study_seed=42)
        metrics = dict(instruction.config,contributor_id=node,raft_voter_id=node,
                       raft_term=1,raft_leader="node3")
        arrays = parameters_to_ndarrays(model)
        saved = recovery_study.replay(config,node,arrays)
        params = ndarrays_to_parameters(saved if saved else [a+i+1 for a in arrays])
        recovery_study.remember(config,metrics,params,90)
        if i or not drop:
            results.append((i,SimpleNamespace(parameters=params,num_examples=90,metrics=metrics)))
    return server.aggregate_fit(local,results,[])[0]


def test_sqlite_resume_continuity_and_immutable_membership(journal_dir):
    root = journal_dir
    server = restart(root)
    initial = ndarrays_to_parameters([np.zeros((6,3)),np.zeros(3)])
    model = fit_round(server,root,1,initial)
    assert fit_round(server,root,2,model,drop=True) is None
    for local in range(3,6):
        assert server.configure_fit(local,model,None)==[]
    assert not list(root.glob("clients/*/3.json"))
    retained = (root/"clients/node1/2.json").read_bytes()
    server = restart(root)
    assert server.round_offset == 1
    for local in range(1,5):
        model = fit_round(server,root,local,model)
        rid = local+1
        assert server.completed_round == rid
        assert all(np.all(a==3*rid) for a in parameters_to_ndarrays(model))
        assert len(server.checkpoint.load_receipts(rid))==5
        assert server.aggregate_fit(local,[],[])[0] is None
    assert server.manifest_commit.authorize.call_count==4
    assert (root/"clients/node1/2.json").read_bytes()==retained
    rows = server.checkpoint.load_receipts(5)
    assert rows[0]["client"]=="node1"
    ctx = json.loads((root/"clients/node1/5.json").read_text())
    context = {k:ctx[k] for k in ("receipt_session","receipt_round","receipt_base")}
    with pytest.raises(ValueError,match="conflicting"):
        server.manifest_commit.stage(context,rows[:-1])


def test_training_and_base_mismatch(journal_dir):
    server = restart(journal_dir)
    base = ndarrays_to_parameters([np.zeros((6,3)),np.zeros(3)])
    model = fit_round(server,journal_dir,1,base)
    config = dict(server.receipt_context,study_dir=str(journal_dir),study_seed=43)
    with pytest.raises(ValueError,match="training context"):
        recovery_study.replay(config,"node1",parameters_to_ndarrays(base))
    with pytest.raises(ValueError,match="incompatible retained submission"):
        recovery_study.replay(config,"node1",parameters_to_ndarrays(model))
