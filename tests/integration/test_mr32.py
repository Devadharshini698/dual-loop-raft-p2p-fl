"""Disposable controls only. No native or planned suffix trial is submitted."""
from types import SimpleNamespace
import pytest
from mr32.audit import split
from mr32.continuation import KEYS,b
from mr31.verify import rejection,only_recovery,route_for
from work.mr3.flowerapp.dual_loop_flower.server_app import distinct_voter_signature


def fixture():
    items=[dict(client=f'node{i}',term=t,leader='node1' if t==1 else 'node5',route='direct',
                committed=False,replay=False) for i,t in enumerate([1,2,1,1,2],1)]
    group=[dict(event='CONTRIBUTION_COLLECTED',seq=j) for j in range(5)]
    group.append(dict(event='REJECTED',seq=6,reason='no_consensus',selected=0,failures=0))
    return items,group


def signature(rows):
    return distinct_voter_signature([(None,SimpleNamespace(metrics=dict(raft_term=x['term'],
        raft_leader=x['leader'],raft_voter_id=x['client']))) for x in rows],3)


def test_mixed_snapshot():
    items,group=fixture()
    assert split(items,group)['reason']=='no_consensus'
    assert signature(items) is None
    assert signature(items+[items[-1]]) is None
    items[0].update(term=2,leader='node5')
    assert signature(items)==(2,'node5')


@pytest.mark.parametrize('bad',['missing','wrong_term','duplicated','commit','ack','staged','replay','late'])
def test_guard(bad):
    items,g=fixture()
    if bad=='missing': g.pop(0)
    if bad=='wrong_term': items[0]['term']=2
    if bad=='duplicated': items[1]['client']='node1'
    if bad=='commit': items[0]['committed']=True
    if bad=='ack': g.append(dict(event='RECEIPT_RECONCILED'))
    if bad=='staged': g.append(dict(event='MANIFEST_STAGED'))
    if bad=='replay': items[0]['replay']=True
    if bad=='late': g[0]['seq']=7
    with pytest.raises(ValueError): split(items,g)


def test_fixed_suffix():
    assert KEYS==list(b.PLANS)[9:] and len(KEYS)==8
    assert b.PLANS['MR5-N1']['progression']==[0,0]
    assert b.PLANS['MR5-N2']['schedule']=={str(i):[i] for i in range(1,6)}
    assert b.PLANS['MR6-N2']['schedule']=={'3':[1,2]}
    assert route_for(b.PLANS['MR7-N2'],True)=='unavailable'
    assert b.PLANS['MR8-N1']['progression']==[0,2,10]
    assert b.PLANS['MR8-N2']['progression']==[0,10]


def test_two_missing():
    e=dict(event='REJECTED',selected=3,reason='insufficient_consistent_clients',failures=0)
    assert rejection([e],['a','b'])==e
    with pytest.raises(ValueError): rejection([e],['a'])


def test_restore_boundary():
    events=[dict(event='SERVER_STARTED',boot='first'),dict(event='RECOVERY_STARTED',boot='next',logical=2),
            dict(event='RECOVERY_COMPLETED',boot='next',logical=3,restored=2)]
    items=[dict(logical=3,DIRECT_FAILURE=100)]
    only_recovery(events,[{}, {}, {},dict(checkpoint_ns=1000100)],items)
    assert items[0]['renewed_ms']==1
    events[-1]['restored']=1
    with pytest.raises(ValueError): only_recovery(events,[],[])


def test_unreviewed_stop():
    with pytest.raises(ValueError):
        b.accepted([(dict(key=KEYS[1],state='failed_verification'),None)])
