"""Isolated protocol and offline gate checks. No formal reservations or native training."""
import ast
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import json
import shutil
from types import SimpleNamespace
import uuid
import pytest
from mr33 import prepare as spec
from mr33 import batch, boundaries
from mr33.models import model, decode
from mr33.audit import cost, paired


@contextmanager
def sandbox():
    root=spec.HOME/'work'/('test33-'+uuid.uuid4().hex)
    root.mkdir()
    try:
        yield root
    finally:
        shutil.rmtree(root)


def test_complete_inventory():
    plans=spec.matrix()
    assert len(plans)==28 and len({x['key'] for x in plans})==28
    assert {x['key'] for x in plans}|{'D7'}==set(spec.FORMAL)|{'D7'}
    assert all(x['native'] and x['mode']=='N2' and x['rounds']==5 for x in plans)
    assert next(x for x in plans if x['key']=='C14')['also']==['D7']
    assert not (set(spec.FORMAL)&{'C3','C9','C10','smoke','MR0','MR4'})


def test_overlay_scope():
    files,_=spec.files()
    parent=spec.load(spec.OUT/'freeze.json')['runtime']
    delta={k for k,v in files.items() if spec.digest(v)!=parent.get(k)}
    assert len(delta)==10 and not any(k.startswith('src/') for k in delta)
    assert not any(k.endswith(('checkpoint.py','receipts.py','replication.py','manifest_commit.py')) for k in delta)
    assert files['study118b.py'].count(b'(600,300)')==1
    assert b'if args.study_case in' in files['run_loopback_flower_resume.py']
    assert set(spec.GROUP)<=set(spec.FORMAL)


@pytest.mark.parametrize('case',list(spec.PREREQ))
def test_prerequisite_controls(case):
    deps=set(spec.PREREQ[case])
    for name in deps:
        with pytest.raises(ValueError):
            batch.dependencies(case,deps-{name})
    batch.dependencies(case,deps)


def test_dependency_order():
    done={'C10','lost','MR3-N2','MR2-N2'}
    for k in spec.FORMAL:
        batch.dependencies(k,done)
        done.add(k)


@pytest.mark.parametrize('state',['open_or_interrupted','unverified','failed','timeout','seal_failed','completed'])
def test_no_replacement(state):
    with pytest.raises(ValueError):
        batch.good([dict(key='C1',state=state,snapshot=False)])


def test_evidence_bound_development_review():
    rows=[dict(key=k,state='completed' if k!='C4' else 'expected_safe_noncompletion',
               snapshot=True,terminal=str(i)) for i,k in enumerate(spec.DEV)]
    q=batch.qualification(rows,'lock')
    assert all(q['gates'].values()) and q['formal']==spec.FORMAL
    with pytest.raises(ValueError):
        batch.qualification(rows[:-1],'lock')
    with pytest.raises(ValueError):
        batch.qualification(rows[::-1],'lock')
    rows[0]['state']='expected_safe_noncompletion'
    with pytest.raises(ValueError):
        batch.qualification(rows,'lock')


def test_torn_reservation():
    with sandbox() as root:
        spec.save(root/'C1.reserved.json',{})
        rows=batch.ledger(root,['C1'],'lock')
        assert rows==[dict(key='C1',state='open_or_interrupted')]
        with pytest.raises(ValueError):
            batch.good(rows)


def test_out_of_order_reservation():
    with sandbox() as root:
        spec.save(root/'C2.reserved.json',{})
        with pytest.raises(ValueError):
            batch.ledger(root,['C1','C2'],'lock')


def test_frame_accounting():
    frames=[dict(event='FRAME_SENT',route=k,reply=reply,size=10)
            for k in ('direct','receipt','via_relay','forwarded') for reply in (True,False)]
    t=cost(frames)
    assert (t['total_bytes'],t['provisional_reply_bytes'],t['durable_reply_bytes'])==(80,30,10)
    with pytest.raises(ValueError):
        cost([dict(event='FRAME_SENT',route='invalid',reply=False,size=1)])


def test_missing_denominator():
    t={k:1 for k in 'completed members seconds pending total_bytes bytes_per_round accuracy direct_failures forwarded'.split()}
    out=paired(dict(t,key='MR5-N1',accuracy=None,bytes_per_round=None),t)
    assert out['N2_minus_N1']['accuracy'] is None and out['N2_minus_N1']['bytes_per_round'] is None


def test_rejected_evidence_needs_receiver():
    with pytest.raises(ValueError):
        boundaries.duplicate('D6',[dict(event='D_CHALLENGE',logical=2,token='test')])


def test_invalid_payload():
    with pytest.raises(ValueError):
        decode(dict(client='node1',samples=90,contribution_id='wrong'),2,'base')


def test_real_socket_guards():
    """Receiver integrity with actual TCP and generated bodies. No registration or FL run."""
    from check_revision11_8b_delivery import trial
    for i in [1,2,3,4,9,10,11,12]:
        row=trial('D'+str(i))
        assert row['unique']==1 and row['duplicates']==int(i<4)


def test_prospective_real_socket_probes():
    import os
    import subprocess
    import sys
    files,_=spec.files()
    with sandbox() as root:
        for k,data in files.items():
            if k.startswith('flowerapp/dual_loop_flower/') or k=='check_revision11_8b_delivery.py':
                path=root/k
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_bytes(data)
        env={k:v for k,v in os.environ.items() if not k.startswith(('EVIDENCE_','MR33_'))}
        proc=subprocess.run([sys.executable,'-B','-c',SOCKETS],cwd=root,env=env,timeout=45,
                            capture_output=True,text=True)
        assert proc.returncode==0,proc.stdout+proc.stderr
        assert 'PROBES_OK' in proc.stdout


SOCKETS="""
from check_revision11_8b_delivery import Collector, message, exchange
from flowerapp.dual_loop_flower import probes
from flowerapp.dual_loop_flower.contribution_transport import LocalEndpoint
import threading, json
from pathlib import Path
def relay(msg):
    return exchange(port,dict(msg,route='forwarded'))
with LocalEndpoint(0,relay) as endpoint:
    relay_port=endpoint.server_address[1]
    worker=threading.Thread(target=endpoint.serve_forever)
    worker.start()
    collector=Collector(0,relay_port,'',0)
    port=collector.endpoint.server_address[1]
    ctx=dict(receipt_session='healthy',receipt_round=2,receipt_base='base')
    body=message(ctx,'direct')['body']
    root=Path.cwd()
    (root/'prior-body.json').write_text(json.dumps(message(dict(ctx,receipt_round=1),'direct')['body']))
    try:
        for case in ['D1','D2','D3']:
            collector.begin(ctx)
            probes.send_pair(case,port,relay_port,body)
            routes=list(collector.pending.values())[0][1]
            assert sorted(routes)==['direct','forwarded']
            if case!='D3':
                assert routes[0]==('direct' if case=='D1' else 'forwarded')
        collector.begin(ctx)
        original=exchange(port,probes.frame(body,'direct'))
        for case in ['D9','D10','D11','D12']:
            probes.challenge(port,probes.invalid(case,body,root),case)
            assert list(collector.pending)==[original['pending']]
        collector.collect([])
        probes.challenge(port,body,'D6')
        assert not collector.pending
        print('PROBES_OK')
    finally:
        collector.close()
        endpoint.shutdown()
        worker.join()
"""

def test_selection_can_repeat_only_across_pre_stage_crash():
    from mr33.assess import selections
    original=dict(experiment='C6',event='MEMBERSHIP_SELECTED',logical=2,boot='first',ns=100,members=['a'],base='b')
    crash=dict(event='CRASH_INJECTION_ARMED',logical=2,boot='first',ns=110)
    resumed=dict(event='RECOVERY_STARTED',logical=1,boot='new',ns=120)
    replacement=dict(original,boot='new',ns=130)
    expected=dict(contributions=['a'],base='b')
    events=[original,crash,resumed,replacement]
    assert selections(events,2,expected)==replacement
    for bad in [dict(members=['b']),dict(base='c'),dict(boot='first'),dict(ns=90)]:
        with pytest.raises(ValueError):
            selections(events[:-1]+[dict(replacement,**bad)],2,expected)
    with pytest.raises(ValueError):
        selections([dict(original,experiment='C7'),*events[1:]],2,expected)
    with pytest.raises(ValueError):
        selections(events[:-1],2,expected)
