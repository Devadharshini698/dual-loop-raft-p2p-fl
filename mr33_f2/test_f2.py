"""Disposable in-memory counterexamples. No process launches or real reservations."""
from copy import deepcopy
from types import SimpleNamespace
import pytest
from c12_review.raft import canonical
from evidence_v21b.archive import digest, load
from mr31.transport import frame
from mr33 import models as m, assess as a
from mr33.boundaries import one, take, target
from mr33.prepare import ROOT
from mr33_formal import proof as original
from . import history as h, physical as p, verify as f, batch as b


@pytest.fixture(scope='module')
def saved():
    d = h.first.FOLDER/'D10'
    r = load(d/'result.json')
    run, raw = ROOT/'work'/r['run'], ROOT/r['raw']
    ev = a.read(d/'events', 'D10', r['attempt'])
    rec = load(raw/'record.json')
    states = {n: load(run/'state'/f'{n}.json') for n in m.CLIENTS}
    chain, _ = p.review_log(run, ev, rec)
    return SimpleNamespace(d=d, r=r, run=run, raw=raw, ev=ev, rec=rec, states=states, chain=chain)


def test_both_original_failures(saved):
    with pytest.raises(ValueError, match='positions, stages, receipts'):
        original.assess(saved.d, saved.r, saved.raw, saved.run)
    with pytest.raises(ValueError, match='challenge frame'):
        original.challenge('D10', saved.run, saved.ev)


def test_saved_evidence_never_changed(saved):
    report = f.assess(saved.d, saved.r, saved.raw, saved.run)
    assert report == load(h.RECORD)['D10']['proof']
    assert report['committed'] == 5 and report['physical'] == 6 and report['unique'] == 25
    assert report['proof']['D10']['confirmed_frames'] == 101
    assert saved.r['state'] == 'unverified' and not (saved.d/'verified.json').exists()


@pytest.mark.parametrize('key', ['session','base','membership','payload','samples','same_term','unknown','gap','reorder'])
def test_not_just_deduplication(saved, key):
    log = deepcopy(saved.states['node1']['log'])
    v = log[-1][1]
    if key in ('session','base'):
        v[key] = 'wrong'
    elif key == 'membership':
        v['contributions'].pop()
    elif key == 'payload':
        v['contributions'][0]['digest'] = 'wrong'
    elif key == 'samples':
        v['contributions'][0]['samples'] += 1
    elif key == 'same_term':
        log[-1][0] = log[-2][0]
    elif key == 'unknown':
        v['type'] = 'other'
    elif key == 'gap':
        del log[1]
    else:
        log[-1][1] = log[0][1]
    with pytest.raises(ValueError):
        p.group(log, 5)


@pytest.mark.parametrize('bad', ['prefix','missing','suffix','snapshot'])
def test_missing_physical_proof(saved, bad):
    states = deepcopy(saved.states)
    if bad == 'prefix':
        states['node1']['log'].pop()
    elif bad == 'missing':
        del states['node2']
    elif bad == 'suffix':
        states['node3']['commit_index'] -= 1
    else:
        states['node4']['snapshot'] = {'index':0}
    with pytest.raises(ValueError):
        p.full_log(states)


def test_multiple_transitions_need_separate_support(saved):
    log = deepcopy(saved.states['node1']['log'])
    log.append([6, deepcopy(log[-1][1])])
    groups = p.group(log, 5)
    assert groups[-1] == [[4,1],[5,4],[6,6]]
    leaders = {1:{'node':'node1'},4:{'node':'node2'},6:{'node':'node3'}}
    samples = {n:[dict(role='LEADER', term=t, leader_id=n, log_length=i, commit_index=c)
                  for t,i,c in [(1,5,3),(4,6,3),(6,7,6)]] for n in m.CLIENTS}
    assert len(p.corroborate(log, groups, leaders, samples, list(range(8)))) == 7
    del leaders[4]
    with pytest.raises(ValueError, match='missing election'):
        p.corroborate(log, groups, leaders, samples, list(range(8)))


@pytest.mark.parametrize('bad', ['inheritance','convergence','leader'])
def test_recommitment_requires_observations(saved, bad):
    log = p.full_log(saved.states)
    leaders, samples, hashes, _ = p.status_history(saved.run, saved.states, log)
    for n in samples:
        if bad == 'inheritance':
            samples[n] = [x for x in samples[n] if x['log_length'] != 5]
        if bad == 'convergence':
            samples[n] = [x for x in samples[n] if x['commit_index'] < 5]
    if bad == 'leader':
        del leaders[4]
    with pytest.raises(ValueError):
        p.corroborate(log, p.group(log,5), leaders, samples, hashes)


@pytest.mark.parametrize('k', ['D10','D11','D12'])
def test_wire_round_and_target_are_independent(saved, k):
    # Protocol fixtures only, no native observations claimed for the unreserved cases.
    body = original.replay_body(k, saved.run, saved.ev)
    ev = deepcopy(saved.ev)
    trial = one(ev,'D_CHALLENGE')
    sent, = [e for e in take(ev,'FRAME_SENT') if e['boot'] == trial['boot'] and e['seq'] == trial['seq']+1]
    token = digest(canonical(body))
    for name in ('D_CHALLENGE','D_REJECTED','D_CLOSED'):
        one(ev,name).update(token=token,case=k)
    encoded = frame(dict(route='direct',body=body,token=token))
    sent.update(token=token, frame_sha=digest(encoded), size=len(encoded), logical=body['metrics']['receipt_round'])
    assert f.negative_frame(k, ev, body)[1]['wire_round'] == (1 if k == 'D10' else 2)
    if k == 'D11':
        assert body['metrics']['receipt_session'] == 'previous'
    if k == 'D12':
        assert body['metrics']['receipt_base'] == '0'*64
    sent['logical'] = 3-sent['logical']
    with pytest.raises(ValueError, match='wrong encoded round'):
        f.negative_frame(k, ev, body)


@pytest.mark.parametrize('bad', ['missing','reason','reply','reuse','boot','eligible'])
def test_replay_cannot_be_accepted_without_evidence(saved, bad):
    ev = deepcopy(saved.ev)
    if bad == 'missing':
        ev.remove(one(ev,'D_REJECTED'))
    elif bad == 'reason':
        one(ev,'D_REJECTED')['reason'] = 'unrelated'
    elif bad == 'reply':
        ev.append(deepcopy(take(ev,'FRAME_SENT')[0]))
    elif bad == 'reuse':
        target(ev,'RECEIPT_RECONCILED')['contribution_id'] = target(ev,'CLIENT_SUBMITTED',1)['contribution_id']
    elif bad == 'boot':
        one(ev,'D_CLOSED')['boot'] = 'new'
    else:
        target(ev,'CONTRIBUTION_COLLECTED')['token'] = target(ev,'CLIENT_SUBMITTED',1)['token']
    with pytest.raises(ValueError):
        f.replay('D10', saved.run, ev, saved.chain)


@pytest.mark.parametrize('bad', ['missing_ack','duplicate','stage','checkpoint','order','unauthorized'])
def test_checkpoint_and_receipts(saved, bad):
    ev = deepcopy(saved.ev)
    if bad == 'missing_ack':
        ev.remove(target(ev,'RECEIPT_RECONCILED'))
    elif bad == 'duplicate':
        ev.append(deepcopy(one(ev,'CHECKPOINT_PERSISTED',5)))
    elif bad == 'stage':
        one(ev,'MANIFEST_STAGED',2)['manifest'] = one(ev,'MANIFEST_STAGED',1)['manifest']
    elif bad == 'checkpoint':
        one(ev,'CHECKPOINT_PERSISTED',2)['checkpoint'] = 'wrong'
    elif bad == 'order':
        one(ev,'CHECKPOINT_PERSISTED',2)['ns'] = 0
    else:
        one(ev,'RAFT_AUTHORIZATION_CONFIRMED',5)['index'] = 5
    with pytest.raises(ValueError):
        m.receipts(saved.run, ev, saved.chain)
        a.trajectory(saved.chain, ev, 5)


@pytest.mark.parametrize('n', [0,1,5,10])
def test_only_remaining_slots(n):
    rows = [dict(key=k,state='completed',snapshot=True) for k in h.TAIL[:n]]
    assert b.pending('resume' if n else 'execute', rows, False) == h.TAIL[n:]
    assert not set(h.TAIL).intersection(h.FORMAL[:17])


@pytest.mark.parametrize('bad', ['open','repeat','gap','finished','unsealed'])
def test_no_replacement(bad):
    rows = [dict(key=k,state='completed',snapshot=True) for k in h.TAIL]
    if bad != 'finished':
        rows = rows[:1]
    if bad == 'open':
        rows[0]['state'] = 'open_or_interrupted'
    if bad == 'gap':
        rows[0]['key'] = 'D12'
    if bad == 'unsealed':
        rows[0]['snapshot'] = False
    with pytest.raises(ValueError):
        b.pending('execute' if bad == 'repeat' else 'resume', rows, False)


def test_no_other_unverified_exception():
    original = load(h.SUMMARY)
    rows = [x['slot'] for x in original['formal']]
    h.prefix(original, rows)
    rows[-2]['state'] = 'unverified'
    with pytest.raises(ValueError):
        h.prefix(original, rows)

