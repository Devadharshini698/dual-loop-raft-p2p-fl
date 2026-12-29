"""Offline negative controls. No formal or development trial is launched."""
import json, shutil, struct, uuid
from pathlib import Path
import pytest
from mr3a.plan import matrix, digest, save, ROOT
from mr3a.batch import accepted, cleanup, history, PLANS
from mr3a.transport import validate_view,delivery,frame,check_frames,account
from mr3a.verify import context,rejection,validate_counts,verify_lifecycle
from mr3a.outputs import comparisons, communication
from evidence_v21b.archive import snapshot,verify_snapshot


@pytest.fixture
def folder():
    d=Path('work')/uuid.uuid4().hex
    d.mkdir()
    yield d
    for p in d.glob('*.zip'):
        p.chmod(0o666)
    shutil.rmtree(d)


def test_plan():
    plans=list(matrix())
    assert len(plans)==len(PLANS)==17
    assert sum(p['liveness']=='safe_noncompletion' for p in plans)==7
    for i in range(1,9):
        a,b=[PLANS[f'MR{i}-N{n}'] for n in (1,2)]
        assert a['schedule']==b['schedule'] and a['seed']==b['seed']==42
    assert PLANS['MR5-N1']['progression']==[0,0]
    assert PLANS['MR8-N1']['progression']==[0,2,10]


def path():
    member=dict(client='node1',samples=90,contribution_id='x',digest='d')
    events=[dict(event='CLIENT_SUBMITTED',base='b',**member),
            dict(event='DIRECT_ATTEMPT',blocked=True,port=52000,ns=1),
            dict(event='DIRECT_FAILURE',error='ConnectionRefusedError',ns=2),
            dict(event='RELAY_ATTEMPT',port=23932,ns=3),dict(event='RELAY_IN',pid=7)]
    for i,name in enumerate(('RECEIVED','VALIDATED','COLLECTED')):
        events.append(dict(event='CONTRIBUTION_'+name,base='b',seq=i,pid=4,route='forwarded',**member))
    return [dict(e,token='t') for e in events],member


@pytest.mark.parametrize('change',['no_ingress','false_route','origin','relay','no_failure','not_blocked',
                                    'duplicate','no_client','wrong_base','no_authority','socket_timeout'])
def test_delivery(change):
    e,m=path()
    delivery(e,'t','forwarded',m,4,7,52000)
    if change=='no_ingress': e.pop(4)
    if change=='false_route': e[-1]['route']='direct'
    if change=='origin': e[0]['client']='node2'
    if change=='relay': e[4]['pid']=9
    if change=='no_failure': e.pop(2)
    if change=='not_blocked': e[1]['blocked']=False
    if change=='duplicate': e.append(e[-1])
    if change=='no_client': e.pop(0)
    if change=='wrong_base': e[0]['base']='q'
    if change=='no_authority': e.pop(-2)
    if change=='socket_timeout': e[2]['error']='TimeoutError'
    with pytest.raises(ValueError):
        delivery(e,'t','forwarded',m,4,7,52000)


@pytest.mark.parametrize('key,value',[('receipt_round',2),('receipt_session','other'),('receipt_base','old'),
                                      ('raft_voter_id','node3'),('raft_term',-1),('raft_leader','')])
def test_binding(key,value):
    m=dict(raft_term=1,raft_voter_id='node1',raft_leader='node2',raft_boot_id=1,
           node_id='node1',contributor_id='node1',receipt_round=3,receipt_base='b',receipt_session='healthy')
    v=dict(client='node1',metrics=m,model_digest='a')
    member=dict(samples=90,client='node1',contribution_id=digest(repr(('healthy',3,'b','node1')).encode()),
                digest=digest(struct.pack('<Q',90)+b'a'))
    validate_view(v,3,'b',member)
    m[key]=value
    with pytest.raises(ValueError):
        validate_view(v,3,'b',member)


def test_wrong_bytes():
    data=dict(pending='key')
    b=frame(data)
    expected=[('via_relay',True,data,4)]
    actual=dict(event='FRAME_SENT',route='via_relay',reply=True,pid=4,frame_sha=digest(b),size=len(b))
    assert account([actual],expected)['ack_bytes']==len(b)
    for invalid in [[],[actual,actual],[dict(actual,size=1)],[dict(actual,pid=1)],[dict(actual,frame_sha='')]]:
        with pytest.raises(ValueError):
            check_frames(invalid,expected)


def test_rejection():
    e=dict(event='REJECTED',failures=0,reason='insufficient_consistent_clients',selected=4)
    assert rejection([e],['node1'])==e
    for g in [[dict(e,failures=1)],[dict(e,selected=5)],[dict(e,reason='timeout')],
              [e,dict(event='CHECKPOINT_PERSISTED')]]:
        with pytest.raises(ValueError):
            rejection(g,['node1'])


def test_authorization():
    with pytest.raises(ValueError):
        verify_lifecycle([dict(event='CHECKPOINT_PERSISTED')],{},[])


def test_duplicate_logical():
    with pytest.raises(ValueError):
        validate_counts(PLANS['MR5-N1'],[dict(event='CHECKPOINT_PERSISTED')]*2,[],1)


def test_timeout():
    with pytest.raises(TimeoutError):
        context({},PLANS['MR2-N1'],{},1,'TimeoutExpired')


def test_broken_resumption():
    rec=dict(seed=42,case='MR8',mode='N1',attempts=[dict(before=0,after=2),dict(before=3,after=10)],
             args='--peer-seed 42 --application-seed 42 --study-case MR8 --study-rounds 10 --recovery-policy standard --delivery-mode N1'.split())
    with pytest.raises(ValueError,match='progression'):
        context(rec,PLANS['MR8-N1'],{},0,'')


@pytest.mark.parametrize('last',[dict(owned=[1234],exit=0),dict(owned=[],exit=2)])
def test_orphan(folder,last):
    (folder/'ownership.jsonl').write_text(json.dumps(last))
    with pytest.raises(ValueError):
        cleanup(folder,0)


def test_no_exit(folder):
    with pytest.raises(FileNotFoundError):
        cleanup(folder,0)


def test_snapshot(folder):
    f=folder/'log'
    f.write_bytes(b'log')
    z=folder/'evidence.zip'
    meta=snapshot(z,[f],folder)
    with pytest.raises(FileExistsError):
        save(f,{})
    f.write_bytes(b'extra')
    with pytest.raises(ValueError):
        verify_snapshot(z,meta,folder)


def test_no_retry(folder,monkeypatch):
    monkeypatch.setattr('mr3a.batch.OUT',folder)
    save(folder/'freeze.json',{})
    key='MR0-N0'
    save(folder/(key+'.reserved.json'),{})
    with pytest.raises(ValueError):
        accepted(history(folder,[key]))


def test_no_missing_as_zero():
    assert communication([dict(route='native',replay=False,payload_bytes=90)])['total_bytes'] is None
    assert all(p['N2_minus_N1_total_bytes'] is None for p in comparisons([]))


def test_receipt_socket(folder,monkeypatch):
    from work.mr3.flowerapp.dual_loop_flower import contribution_transport as t, journal
    import threading
    monkeypatch.setenv('EVIDENCE_V2_PATH',str(folder.resolve()))
    monkeypatch.setenv('EVIDENCE_V2_KEY','unit')
    monkeypatch.setenv('EVIDENCE_V2_ATTEMPT','test')
    monkeypatch.setattr(journal,'SEQ',0)
    request=dict(route='receipt',id='cid',round=3)
    reply=dict(state='committed',id='cid')
    with t.LocalEndpoint(0,lambda obj:reply if obj==request else {}) as endpoint:
        worker=threading.Thread(target=endpoint.handle_request)
        endpoint.timeout=3
        worker.start()
        assert t.exchange(endpoint.server_address[1],request)==reply
        worker.join(5)
        assert not worker.is_alive()
    from mr3a.verify import read
    events=read(folder,'unit','test')
    assert all(e['logical']==3 and e['token']=='cid' for e in events)
    pid=events[0]['pid']
    data=account(events,[('receipt',False,request,pid),('receipt',True,reply,pid)])
    assert data['total_bytes']==len(frame(request))+len(frame(reply))


def test_forwarding_proof_with_separate_launcher():
    from mr3a.transport import frames,proof,encoded
    e,m=path()
    view=dict(logical=1,boot='a',pid=1,client='node1',metrics=dict(receipt_base='b'),replay=False)
    row=dict(tensors=['tensor'],samples=90)
    body=dict(metrics=view['metrics'],count=90,tensors=row['tensors'],version=1)
    token=digest(encoded(body))
    e=[dict(x,token=token,boot='a',ns=j+1,pid=x.get('pid',1)) for j,x in enumerate(e)]
    for route,reply,obj,pid in frames('forwarded',body,token,m,1,4,7,9,1):
        b=frame(obj)
        e.append(dict(event='FRAME_SENT',token='x' if route=='receipt' else token,
                      route=route,reply=reply,pid=pid,size=len(b),frame_sha=digest(b)))
    e.append(dict(event='RECEIPT_RECONCILED',pid=9,ns=15,base='b',**m))
    data=proof(e,view,row,m,'forwarded',4,100,52000,True)
    assert data['relay_worker']==7 and data['frames']==6
    e.pop(-2)
    with pytest.raises(ValueError):
        proof(e,view,row,m,'forwarded',4,100,52000,True)


def test_mr8_deferred_eval():
    from mr3a.assessment import heldout
    rows=[dict(event='EVALUATED',client='node'+str(i),logical=10,split='test',
               count=30,accuracy=v,ns=n) for i in range(1,6) for n,v in [(1,0),(4,1)]]
    assert heldout(rows,10,3)==1
    assert heldout(rows,2,None) is None
    with pytest.raises(ValueError):
        heldout(rows[:-1],10,3)
