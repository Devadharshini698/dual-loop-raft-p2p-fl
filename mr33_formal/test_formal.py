"""Offline review and dispatch tests. Never run a native case or reserve a slot."""
import pytest
from c12_review.review import DEVROOT
from mr33.assess import read, one
from mr33.prepare import ROOT, FORMAL, DEV, load, sha
from . import batch, proof, review


def evidence(k):
    d = DEVROOT/k
    r = load(d/'result.json')
    return d, r, ROOT/r['raw'], ROOT/'work'/r['run']


@pytest.mark.parametrize('key', DEV)
def test_development_through_prospective_assessor(key):
    record = load(review.AUDIT)['development'][DEV.index(key)]
    assert review.control(record['original']) == record
    r = record['evidence']
    assert r['committed'] == (1 if key == 'C4' else 5)
    assert r['physical'] == r['committed']+int(key == 'C12')
    assert r['acknowledgements']['committed'] == 5*r['committed']
    assert r['nonfinal_test_callbacks'] == (5 if key in ('C1', 'C4') else 0)
    if key == 'C14':
        assert set(r['proof']) == {'C14', 'D7'}
    if key == 'C12':
        assert r['rule'].startswith('MR33-C12.1')


def prefix(n):
    return [dict(key=k, state='expected_safe_noncompletion' if k == 'C4' else 'completed', snapshot=True)
            for k in FORMAL[:n]]


@pytest.mark.parametrize('n', [0, 3, 22, 27])
def test_start_and_resume_suffix(n):
    assert batch.remaining('resume' if n else 'execute', prefix(n), False) == FORMAL[n:]


@pytest.mark.parametrize('change', ['missing', 'unverified', 'open', 'seal'])
def test_block_invalid_prior(change):
    rows = prefix(3)
    if change == 'missing':
        rows.pop(1)
    if change == 'unverified':
        rows[-1]['state'] = 'unverified'
    if change == 'open':
        rows[-1]['state'] = 'open_or_interrupted'
    if change == 'seal':
        rows[-1]['snapshot'] = False
    with pytest.raises(ValueError):
        batch.remaining('resume', rows, False)


@pytest.mark.parametrize('action,n', [('resume', 0), ('execute', 1), ('resume', 28)])
def test_no_replacement(action, n):
    with pytest.raises(ValueError):
        batch.remaining(action, prefix(n), False)


@pytest.mark.parametrize('change', ['wrong_boot', 'late', 'wrong_token'])
def test_d7_proof_separate_from_c14(change):
    d, r, _, run = evidence('C14')
    ev = read(d/'events', 'C14', r['attempt'])
    if change == 'wrong_boot':
        one(ev, 'D_REJECTED')['boot'] = 'another'
    if change == 'late':
        one(ev, 'D_CLOSED')['seq'] = one(ev, 'DISPATCH', 3)['seq']+1
    if change == 'wrong_token':
        one(ev, 'D_CHALLENGE')['token'] = '0'*64
    with pytest.raises(ValueError):
        proof.challenge('C14', run, ev)


@pytest.mark.parametrize('bad', ['qualification', 'release'])
def test_wrong_hash_stops_before_preflight(bad):
    with pytest.raises(ValueError):
        review.identity('0'*64 if bad == 'qualification' else review.QUAL,
                        '0'*64 if bad == 'release' else sha(review.PIN))


def test_c12_proof_cannot_be_used_for_another_case():
    d, r, raw, run = evidence('C12')
    with pytest.raises(ValueError, match='wrong scope'):
        proof.copy_case(d, dict(r, key='C11'), raw, run, [], {}, [])


def test_schedule_checks_prerequisites():
    plan = review.plan()
    assert len(plan) == 28 and plan[19]['also'] == ['D7']
    for target in plan:
        for dep in target['prerequisites']:
            with pytest.raises(ValueError):
                batch.b.dependencies(target['key'], set(target['prerequisites'])-{dep})


def test_activation_requires_review():
    assert sha(review.dev.QUALIFIED) == review.QUAL
    assert load(review.dev.QUALIFIED)['formal_authorized'] is False
    assert load(review.AUDIT)['qualification'] == review.QUAL
    assert review.release() == load(review.PIN)


def test_safely_paused_before_first_slot():
    assert batch.remaining('resume', [], True) == FORMAL

