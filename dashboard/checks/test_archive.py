"""Only read the public export. All negative fixtures are separate copies."""
from collections import Counter
from shutil import copyfile

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from server import PROJECT
from server.app import app
from server.overview import EXPORT
from server.records import check_prefix, records
from server.traces import traces


@pytest.fixture(scope="module")
def saved():
    with TestClient(app) as client:
        client.post('/api/control', json={'action':'pause'})
        before = client.get('/api/state').json()
        for path in ('/api/formal-records','/api/formal-traces'):
            assert client.post(path).status_code == 405
        data = client.get('/api/formal-records')
        trace = client.get('/api/formal-traces')
        for response in (data,trace):
            assert response.status_code == 200
            assert all(word not in response.text for word in ('loopback-', 'Users\\', '"pid"', '"token"', '"boot"'))
        after = client.get('/api/state').json()
        for key in ('playing','scenario','tick','term','leader'):
            assert before[key] == after[key]
        assert 'trials' not in after and 'cases' not in after
    return data.json(), trace.json()


def test_all_cohorts(saved):
    data, trace = saved
    rows = data['trials']
    assert len(rows) == len({r['id'] for r in rows}) == 70
    assert Counter(t['id'][0] for t in rows)==dict(R=25,M=17,X=28)
    assert Counter(t['id'][0] for t in rows if t['full'])==dict(R=24,M=9,X=27)
    assert data['totals'] == dict(runs=70,full=60,completed=367,physical_manifests=369,current=69,
        members=1835,ordinary=175,eligible=1660,acknowledged=1660,pending=49,compared=332,exact=332,
        recovered=15,interrupted=15,duplicate_logical_observed=0,unauthorized_observed=0)
    assert len(trace['cases']) == 20
    assert all(0 <= c['failure'] < len(c['events']) for c in trace['cases'].values())


def test_incomplete_and_reviewed(saved):
    r = {t['id']:t for t in saved[0]['trials']}
    assert {k:(t['original_state'], t['assessed']) for k,t in r.items() if t['original_state']!=t['assessed']} == {
        'M/MR3-N2':('failed_verification','reassessed_completed_with_provisional_timeout'),
        'M/MR4-N2':('failed_verification','unexpected_safe_noncompletion'),
        'X/D10':('unverified','completed')}
    assert r['M/MR5-N1']['checkpoint_sha256'] is None
    assert r['R/42-smoke-N0']['acknowledged'] is None
    assert r['R/42-C3-N2']['frame_bytes'] is None
    assert r['R/43-smoke-N2']['assessed']=='timeout'
    assert r['X/C4']['assessed']=='expected_safe_noncompletion'
    assert r['X/C4']['completed']==1 and not r['X/C4']['full']
    assert 'X/D7' not in r and 'X/C14' in r


def test_recorded_transport(saved):
    a=saved[1]['cases']['M/MR3-N2']
    assert a['clock']=='UTC' and a['monotonic']==6937
    assert [x['ms'] for x in a['events']]==[0,4,146,3055,4164,4172,6658,6673,6906,6939,23727]
    assert a['events'][a['failure']]['code']=='RELAY_FAILURE'
    b=saved[1]['cases']['M/MR4-N2']
    assert b['prior']==[3,4,5] and b['highest']==b['agreement']==2
    assert b['views']==[[f'node{i}',2,'node5'] if i in (2,5) else [f'node{i}',1,'node1'] for i in range(1,6)]
    assert [x['code'] for x in b['events']]==['CONTRIBUTION_RECEIVED']*5+['REJECTED']


@pytest.mark.parametrize('arm,restored,expected', [('C3',1,[100.875,100.875,9.813]),
    ('C9',1,[61.469,61.469,7.328]),('C10',2,[62.703,62.703,7.437])])
def test_recovery_clocks(saved,arm,restored,expected):
    data=saved[1]
    assert data['medians'][arm]==expected
    assert data['medians']['all']==[63.609,63.594,7.437]
    for seed in range(42,47):
        c=data['cases'][f'R/{seed}-{arm}-N2']
        assert c['restored']==restored and c['first']==restored+1
        assert c['progression']==f'0->{restored}->5'
        post=c['events'][c['failure']+1:]
        first=next(e for e in post if e['code']=='CHECKPOINT_PERSISTED')
        assert first['logical']==restored+1
        assert first['ms']==round(c['times'][1]*1000)
        assert next(e for e in post if e['code']=='RECOVERY_COMPLETED')['ms']==round(c['times'][0]*1000)
        assert ('MANIFEST_RESTORED' in [e['code'] for e in post])==(arm=='C9')


def test_leadership_and_replay(saved):
    data,trace=saved
    assert {r['id']:(r['election'],r['checkpoint']) for r in data['leadership']}=={
        'X/L1':(93,172),'X/C11':(93,234),'X/C12':(172,31),'X/L3':(62,203),'X/CF3':(79,219),
        'X/L2':(None,672),'X/CF6':(None,687)}
    assert [e['ms'] for e in trace['cases']['X/C12']['events']][:5]==[-32,0,15,31,172]
    assert {r['id']:r['logical'] for r in data['repeated']}=={'X/C12':2,'X/D10':5}
    assert trace['cases']['X/D10']['events'][1]['code']=='D_REJECTED'
    assert trace['cases']['X/C4']['events'][-1]['code']=='REJECTED'


def test_repeated_position_requires_identical_membership():
    rows=[dict(logical='2',index_term='0@1|1@2',base='b')]
    items=[dict(client=str(n),contribution_id=str(n),digest='d',samples=90) for n in range(5)]
    members=[dict(logical='2',client=str(n),contribution_id=str(n),payload_sha256='d',
                  samples='90',state='applied') for n in range(5)]
    manifest=dict(round=2,base='b',contributions=items)
    check_prefix([(1,manifest),(2,manifest)],rows,members)
    with pytest.raises(HTTPException):
        check_prefix([(1,manifest),(2,dict(manifest,contributions=items[::-1]))],rows,members)


def test_no_stale_archive_fallback(tmp_path):
    root=tmp_path/EXPORT
    (root/'data').mkdir(parents=True)
    copyfile(PROJECT/EXPORT/'SHA256SUMS',root/'SHA256SUMS')
    with pytest.raises(HTTPException) as unavailable:
        traces(tmp_path)
    assert unavailable.value.status_code==503
    (root/'data/events.json.gz').write_bytes(b'damaged')
    with pytest.raises(HTTPException) as changed:
        traces(tmp_path)
    assert changed.value.status_code==409
    assert str(tmp_path) not in changed.value.detail
    with pytest.raises(HTTPException):
        records(tmp_path)
