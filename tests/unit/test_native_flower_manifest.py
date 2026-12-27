import json
import sqlite3

import pytest
pytest.importorskip('flwr')

from flowerapp.dual_loop_flower.manifest_commit import ManifestCommit
from flowerapp.dual_loop_flower.receipts import deduplicate, digest_arrays
from physical_testbed.flower_manifest import submit_manifest
from physical_testbed.validation_audit import checkpoint_evidence
from verify_loopback_recovery import converged_prefix, final_accuracy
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


def test_validation_audit_replays_checkpoint_against_independent_peer_artifacts(tmp_path):
    strategy, context, bridge, manifest, records = staged(tmp_path)
    strategy.manifest_commit = bridge
    independent = tmp_path / "state"
    independent.mkdir()
    state = json.dumps(dict(commit_index=0, log=[[2, manifest]]))
    (independent / "node2.json").write_text(state)
    (bridge.states / "node1.json").write_text(state)
    expected = digest_arrays(bridge.aggregate(context, manifest, records))
    strategy.aggregate_fit(1, [], [])
    proof = checkpoint_evidence(strategy.checkpoint.path, tmp_path, manifest["session"],
                                strategy.checkpoint.feature_count, expected)
    assert proof["status"] == "PASS"
    assert proof["exact_reference_match"] and proof["completed_rounds"] == 1
    assert proof["unique_contributions"] == len(records)


def test_healthy_gate_requires_two_committed_rounds_on_every_peer(tmp_path):
    directory = tmp_path / "state"
    directory.mkdir()
    entries = [[1, dict(type="flower_round", session="healthy", round=rid)] for rid in (1, 2)]
    for peer in range(5):
        path = directory / f"node{peer}.json"
        path.write_text(json.dumps(dict(commit_index=0, log=entries)))
    assert converged_prefix(tmp_path, "healthy") is None
    for path in sorted(directory.glob("*.json"))[:4]:
        path.write_text(json.dumps(dict(commit_index=1, log=entries)))
    assert converged_prefix(tmp_path, "healthy") is None
    path = directory / "node4.json"
    path.write_text(json.dumps(dict(commit_index=1, log=entries)))
    assert converged_prefix(tmp_path, "healthy") == entries


def test_healthy_audit_uses_final_held_out_accuracy():
    logs = "INFO {'accuracy': [(1, 0.99), (2, 0.75)], 'split': [(1, 'validation'), (2, 'test')]}"
    assert final_accuracy(logs, 2, True) == (.75, "test")
    with pytest.raises(ValueError, match="missing final test"):
        final_accuracy(logs, 1, True)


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


def test_five_client_round_cannot_commit_only_four_agreeing_updates(tmp_path):
    from copy import deepcopy
    from flowerapp.dual_loop_flower.checkpoint import RoundCheckpoint
    from flowerapp.dual_loop_flower.server_app import RaftGatedFedAvg

    checkpoint = RoundCheckpoint(tmp_path/'flower.db', 'job', 6)
    strategy = RaftGatedFedAvg(checkpoint=checkpoint, min_agreeing_peers=3,
                               min_fit_clients=5)
    _, original = make_round(tmp_path/'fixture.db')
    strategy.receipt_context = original[0][1].metrics.copy()
    strategy.receipt_context = {key: strategy.receipt_context[key] for key in
                                ('receipt_session', 'receipt_round', 'receipt_base')}
    results = []
    for index in range(5):
        result = deepcopy(original[index % 2][1])
        result.metrics.update(contributor_id=f'node{index}', raft_voter_id=f'node{index}',
                              raft_leader='node1' if index < 4 else 'node2')
        results.append((None, result))
    states = tmp_path/'states'
    states.mkdir()
    bridge = ManifestCommit(checkpoint, tmp_path/'inbox', states)
    strategy.manifest_commit = bridge
    parameters, metrics = strategy.aggregate_fit(1, results, [])
    assert parameters is None and metrics == {
        'raft_gate': 'insufficient_consistent_clients', 'accepted_updates': 4}
    assert checkpoint.load() is None and not bridge.inbox.exists()


def test_fault_verifier_rejects_missing_injection_and_incompatible_reference(tmp_path, monkeypatch):
    import verify_loopback_recovery as audit

    run, baseline = tmp_path/'run', tmp_path/'baseline'
    run.mkdir()
    baseline.mkdir()
    provenance = dict(seed=42, configuration=dict(peers=5, clients=5,
                      data_splits=dict(train=90, validation=30, test=30),
                      learning_options=dict(recovery_policy='standard')),
                      source_sha256={'flowerapp/dual_loop_flower/server_app.py': 'same'})
    for folder in (run, baseline):
        (folder/'provenance.json').write_text(json.dumps(provenance))
    evidence = dict(forced_serverapp_death=True, raft_faults=dict(
        uncommitted_entry_observed=True, committed={'node2': {}},
        first_leader='node1', first_successor='node2', second_successor='node3'))
    (run/'matched_resume_evidence.json').write_text(json.dumps(evidence))
    (run/'processes.json').write_text(json.dumps({'processes': [{'name': 'raft-fault'}]}))
    monkeypatch.setattr(audit, 'verify', lambda _: dict(digest='model'))
    monkeypatch.setattr(audit, 'audit_healthy', lambda _: dict(checkpoint_payload_sha256='model'))
    with pytest.raises(ValueError, match='not delivered'):
        audit.verify_fault(run, baseline)
    for name in ('fault-staged', 'fault-request', 'fault-quorum-committed', 'fault-release'):
        (run/name).touch()
    assert audit.verify_fault(run, baseline)['fault_delivered']
    provenance['seed'] = 43
    (run/'provenance.json').write_text(json.dumps(provenance))
    with pytest.raises(ValueError, match='incompatible seed'):
        audit.verify_fault(run, baseline)
    provenance['seed'] = 42
    provenance['configuration']['application_seed'] = 43
    (run/'provenance.json').write_text(json.dumps(provenance))
    with pytest.raises(ValueError, match='incompatible application seed'):
        audit.verify_fault(run, baseline)


def test_between_round_verifier_requires_stopped_peer_and_elected_successor(tmp_path, monkeypatch):
    import verify_loopback_recovery as audit

    run = tmp_path / 'run'
    logs = run / 'runs' / 'demo'
    logs.mkdir(parents=True)
    marker = dict(committed_round=1, old_leader='node1', new_leader='node2',
                  old_pid=123, old_exit_code=1, failover_s=.3)
    (run / 'between-round-fault.json').write_text(json.dumps(marker))
    (run / 'matched_resume_evidence.json').write_text(json.dumps(
        dict(matched=True, between_round_replacement=marker)))
    processes = dict(processes=[dict(name='node1', pid=123, exit_code=1),
                                dict(name='node1-between-round-restart', pid=456, exit_code=1)])
    (run / 'processes.json').write_text(json.dumps(processes))
    for node, term in (('node1', 1), ('node2', 2)):
        (logs / f'{node}.jsonl').write_text(json.dumps(
            dict(event='leader_elected', node_id=node, term=term)) + '\n')
    monkeypatch.setattr(audit, 'verify', lambda _: dict(digest='model'))
    assert audit.verify_between_round(run)['fault_delivered']
    processes['processes'][0]['exit_code'] = 0
    (run / 'processes.json').write_text(json.dumps(processes))
    with pytest.raises(ValueError, match='not stopped'):
        audit.verify_between_round(run)
