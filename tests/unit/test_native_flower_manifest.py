import json
import sqlite3

import pytest
pytest.importorskip('flwr')

from flowerapp.dual_loop_flower.manifest_commit import ManifestCommit
from flowerapp.dual_loop_flower.receipts import deduplicate, digest_arrays
from physical_testbed.flower_manifest import submit_manifest
from src.core.types import LogEntry, Role
from tests.unit.test_flower_durable_receipts import make_round


def staged(tmp_path):
    strategy,results=make_round(tmp_path/'flower.db')
    context=strategy.receipt_context
    _,records,_=deduplicate(results,context,strategy.checkpoint._validate)
    states=tmp_path/'states'
    states.mkdir()
    bridge=ManifestCommit(strategy.checkpoint,tmp_path/'inbox',states,timeout=.08)
    manifest,payloads=bridge.stage(context,records)
    return strategy,context,bridge,manifest,payloads


def test_no_checkpoint_until_commit_and_missing_payload_fails_closed(tmp_path):
    strategy,context,bridge,manifest,records=staged(tmp_path)
    strategy.manifest_commit=bridge
    replica=bridge.states/'node1.json'
    replica.write_text(json.dumps(dict(commit_index=-1,log=[[1,manifest]])))
    with pytest.raises(TimeoutError):
        strategy.aggregate_fit(1,[],[])
    assert strategy.checkpoint.load() is None
    replica.write_text(json.dumps(dict(commit_index=0,log=[[1,manifest]])))
    with sqlite3.connect(strategy.checkpoint.path) as db:
        db.execute('DELETE FROM staged_round')
    with pytest.raises(ValueError,match='payloads are missing'):
        strategy.aggregate_fit(1,[],[])
    assert strategy.checkpoint.load() is None
    bridge.stage(context,records) if False else None


def test_committed_manifest_replays_without_new_fit_results(tmp_path):
    strategy,context,bridge,manifest,records=staged(tmp_path)
    strategy.manifest_commit=bridge
    (bridge.states/'node1.json').write_text(json.dumps(dict(commit_index=0,log=[[2,manifest]])))
    expected=digest_arrays(bridge.aggregate(context,manifest,records))
    _,metrics=strategy.aggregate_fit(1,[],[])
    assert metrics['raft_gate']=='manifest_committed' and metrics['raft_commit_index']==0
    assert digest_arrays(strategy.checkpoint.load()[3])==expected
    assert strategy.aggregate_fit(1,[],[])[0] is None


def test_leader_retries_inherited_manifest_only_once_per_term(tmp_path):
    _,_,_,manifest,_=staged(tmp_path)
    class Node:
        role=Role.LEADER
        current_term=2
        commit_index=-1
        log=[LogEntry(1,manifest)]
        def propose(self, value):
            self.log.append(LogEntry(self.current_term,value))
    node=Node()
    submit_manifest(node,manifest)
    submit_manifest(node,manifest)
    submit_manifest(node,{**manifest,'base':'conflict'})
    assert node.log==[LogEntry(1,manifest),LogEntry(2,manifest)]
    node.commit_index=1
    node.current_term=3
    submit_manifest(node,manifest)
    assert len(node.log)==2


def test_checkpoint_requires_persisted_manifest_on_restart(tmp_path):
    strategy,context,bridge,manifest,_=staged(tmp_path)
    strategy.manifest_commit=bridge
    state=bridge.states/'node1.json'
    state.write_text(json.dumps(dict(commit_index=0,log=[[2,manifest]])))
    strategy.aggregate_fit(1,[],[])
    bridge.verify_checkpoint()
    state.write_text(json.dumps(dict(commit_index=-1,log=[[2,manifest]])))
    with pytest.raises(ValueError,match='lacks an authoritative'):
        bridge.verify_checkpoint()

def test_conflicting_retry_never_reaches_raft_inbox(tmp_path):
    from copy import deepcopy
    from flwr.common import ndarrays_to_parameters
    import numpy as np

    strategy,results=make_round(tmp_path/'flower.db')
    states=tmp_path/'states'
    states.mkdir()
    bridge=ManifestCommit(strategy.checkpoint,tmp_path/'inbox',states,timeout=.08)
    strategy.manifest_commit=bridge
    retry=deepcopy(results[0][1])
    retry.parameters=ndarrays_to_parameters([np.full((6,3),3.),np.zeros(3)])
    result,metrics=strategy.aggregate_fit(1,[*results,(None,retry)],[])
    assert result is None and metrics['raft_gate']=='invalid_contribution'
    assert not bridge.inbox.exists() and strategy.checkpoint.load() is None
