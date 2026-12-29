"""MR33-C12.1 tests. Mutations affect in-memory copies only."""
from copy import deepcopy
import pytest
from mr33 import models as m
from mr33.prepare import DEV, ROOT, load, sha
from . import raft, review
from .review import DEVROOT, TERMINAL, prior

D = DEVROOT/'C12'
RUN = ROOT/'work'/load(D/'result.json')['run']


def states():
    return {node: load(RUN/'state'/f'{node}.json') for node in m.CLIENTS}


def traces():
    events = [x for p in RUN.glob('peer-*.jsonl') for x in raft.lines(p)]
    return (raft.positions(states()), sorted(events, key=lambda e: e['ns']),
            load(RUN/'leader-death.json'), load(RUN/'replacement.json'))


def test_original_rejection_is_reproducible():
    assert sha(D/'terminal.json') == TERMINAL
    with pytest.raises(ValueError, match='positions, stages, receipts'):
        m.reconstruct(RUN)


def test_original_and_copy_each_need_their_own_quorum():
    leaders, commits = raft.trace(*traces())
    assert [x['term'] for x in leaders] == [1, 3]
    assert [x['index'] for x in commits] == list(range(6))
    assert commits[1]['node'] != commits[2]['node']


@pytest.mark.parametrize('field', ['base', 'session', 'aggregation', 'membership', 'sample_count', 'digest'])
def test_conflicting_copy_even_on_unanimous_replicas(field):
    local = states()
    for state in local.values():
        manifest = state['log'][2][1]
        if field == 'membership':
            manifest['contributions'].pop()
        elif field == 'sample_count':
            manifest['contributions'][0]['samples'] += 1
        elif field == 'digest':
            manifest['contributions'][0]['digest'] = '0'*64
        else:
            manifest[field] = 'changed'
    with pytest.raises(ValueError, match='contradictory'):
        raft.positions(local)


@pytest.mark.parametrize('change', ['same_term', 'unknown', 'extra', 'suffix', 'divergent', 'wrong_round'])
def test_unexplained_position_rejected(change):
    local = states()
    for node, state in local.items():
        log = state['log']
        if change == 'same_term':
            log[2][0] = 1
        if change == 'unknown':
            log[2][1]['type'] = 'other'
        if change == 'extra':
            log.append(deepcopy(log[-1]))
        if change == 'suffix':
            state['commit_index'] = 4
        if change == 'divergent' and node == 'node5':
            log[2][1]['round'] = 1
        if change == 'wrong_round':
            log[2][1]['round'] = 3
    with pytest.raises(ValueError):
        raft.positions(local)


@pytest.mark.parametrize('idx,key,value', [
    (6, 'acks', ['node3', 'node1']), (10, 'acks', ['node4', 'node4', 'node1']),
    (7, 'voters', ['node4', 'node5', 'foreign']), (7, 'node', 'node3'),
    (8, 'commit', 1), (10, 'index', 1), (9, 'pid', 1), (7, 'term', 1), (10, 'manifest', {})])
def test_missing_commit_or_leadership_proof(idx, key, value):
    log, rows, death, fix = traces()
    rows[idx][key] = value
    if idx == 6:
        death = deepcopy(rows[6])
    with pytest.raises(ValueError):
        raft.trace(log, rows, death, fix)


def test_append_is_not_post_commit_death():
    log, rows, _, fix = traces()
    with pytest.raises(ValueError, match='crash marker'):
        raft.trace(log, rows, rows[5], fix)


def trial_rows():
    rows = [dict(key=k, state=load(DEVROOT/k/'result.json')['state'], terminal=sha(DEVROOT/k/'terminal.json'),
                 snapshot=True, exit=load(DEVROOT/k/'result.json')['exit']) for k in DEV[:12]]
    return rows


def test_suffix_is_one_shot_and_ordered():
    rows = trial_rows()
    assert prior(rows) == ['L2', 'lost']
    rows.append(dict(key='L2', state='completed', snapshot=True))
    assert prior(rows) == ['lost']
    rows.append(dict(key='lost', state='completed', snapshot=True))
    assert prior(rows) == []


@pytest.mark.parametrize('defect', ['other_attempt', 'earlier_failure', 'suffix_failed', 'gap', 'original_replaced'])
def test_no_generic_exception_to_qualification(defect):
    rows = trial_rows()
    if defect == 'other_attempt':
        rows[11]['terminal'] = 'unbound'
    if defect == 'earlier_failure':
        rows[5]['state'] = 'unverified'
    if defect == 'suffix_failed':
        rows.append(dict(key='L2', state='open_or_interrupted'))
    if defect == 'gap':
        rows.append(dict(key='lost', state='completed', snapshot=True))
    if defect == 'original_replaced':
        rows[11]['state'] = 'completed'
    with pytest.raises(ValueError):
        prior(rows)


def test_no_second_application_or_receipt():
    ev = review.a.read(D/'events', 'C12', load(D/'result.json')['attempt'])
    chain = m.reconstruct(ROOT/'work'/load(DEVROOT/'smoke/result.json')['run'])
    with pytest.raises(ValueError, match='advance'):
        review.a.trajectory(chain, ev+[review.a.one(ev, 'CHECKPOINT_PERSISTED', 2)], 5)
    with pytest.raises(ValueError, match='receipt state'):
        m.receipts(RUN, ev+[review.a.take(ev, 'RECEIPT_RECONCILED', 2)[0]], chain)


def test_all_positions_reconcile_to_healthy_models():
    _, proofs = raft.trace(*traces())
    events = review.a.read(D/'events', 'C12', load(D/'result.json')['attempt'])
    record = load(ROOT/load(D/'result.json')['raw']/'record.json')
    reference = m.reconstruct(ROOT/'work'/load(DEVROOT/'smoke/result.json')['run'])
    chain, table = review.reconstruction(RUN, events, raft.positions(states()), proofs,
                                         record['verification'], reference)
    assert len(chain) == 5 and table[1]['positions'] == [[1, 1], [2, 3]]
    assert review.delivery(RUN, events, chain)['reconciled'] == 25
    assert all(x['max_abs_error'] == 0 for x in table)

