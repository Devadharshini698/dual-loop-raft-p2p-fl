import json
import sqlite3
from types import SimpleNamespace
import numpy as np
import pytest
pytest.importorskip('flwr')
from flwr.common import ndarrays_to_parameters,parameters_to_ndarrays
from flowerapp.dual_loop_flower.checkpoint import RoundCheckpoint
from flowerapp.dual_loop_flower.receipts import digest_arrays
from flowerapp.dual_loop_flower.server_app import RaftGatedFedAvg


def make_round(path):
    check=RoundCheckpoint(path,'job',6)
    strategy=RaftGatedFedAvg(checkpoint=check,min_agreeing_peers=2)
    strategy.receipt_context=dict(receipt_session='job',receipt_round=1,receipt_base=digest_arrays([np.zeros((6,3)),np.zeros(3)]))
    results=[]
    for i in (1,2):
        p=ndarrays_to_parameters([np.full((6,3),float(i)),np.full(3,float(i))])
        result=SimpleNamespace(metrics=dict(strategy.receipt_context, contributor_id=str(i),
                     raft_voter_id=str(i),raft_term=1,raft_leader='1'),num_examples=i,parameters=p)
        results.append((None,result))
    return strategy,results


def test_matched_duplicate_and_order_have_identical_model(tmp_path):
    a,results=make_round(tmp_path/'a.db')
    b,_=make_round(tmp_path/'b.db')
    p,_=a.aggregate_fit(1,results,[])
    q,m=b.aggregate_fit(1,[results[1],results[0],results[0]],[])
    assert m['duplicate_contributions_received']==1
    assert m['accepted_updates']==2
    assert digest_arrays(parameters_to_ndarrays(p))==digest_arrays(parameters_to_ndarrays(q))
    assert b.aggregate_fit(1,results,[])[0] is None
    with sqlite3.connect(tmp_path/'b.db') as db:
        receipts=json.loads(db.execute('SELECT receipts FROM completed_round').fetchone()[0])
    assert len(receipts)==2 and all(r['tensors'] for r in receipts)


@pytest.mark.parametrize('key,bad',[('receipt_round',0),('receipt_base','wrong'),('receipt_session','other')])
def test_wrong_identity_cannot_commit(tmp_path,key,bad):
    a,results=make_round(tmp_path/'a.db')
    results[0][1].metrics[key]=bad
    assert a.aggregate_fit(1,results,[])[0] is None
    assert a.checkpoint.load() is None


def test_abort_after_receipt_insert_rolls_back_both_records(tmp_path):
    a,results=make_round(tmp_path/'a.db')
    with sqlite3.connect(tmp_path/'a.db') as db:
        db.execute("CREATE TRIGGER inject BEFORE INSERT ON checkpoint BEGIN SELECT RAISE(ABORT,'fault'); END")
    with pytest.raises(sqlite3.IntegrityError):
        a.aggregate_fit(1,results,[])
    assert a.checkpoint.load() is None
    with sqlite3.connect(tmp_path/'a.db') as db:
        assert db.execute('SELECT COUNT(*) FROM completed_round').fetchone()==(0,)

def test_process_death_during_checkpoint_transaction(tmp_path):
    import subprocess
    import sys
    import time
    path = tmp_path/'crash.db'
    marker = tmp_path/'checkpoint-entered'
    script = """
import pathlib,sys,time
import numpy as np
from flowerapp.dual_loop_flower.checkpoint import RoundCheckpoint
check=RoundCheckpoint(sys.argv[1],'job',6)
original=check._connect
def connect():
    db=original()
    def pause():
        pathlib.Path(sys.argv[2]).touch()
        time.sleep(60)
        return 0
    db.create_function('pause_for_test',0,pause)
    db.execute('CREATE TEMP TRIGGER pause BEFORE INSERT ON checkpoint BEGIN SELECT pause_for_test(); END')
    return db
check._connect=connect
check.save(1,1,'node1',[np.zeros((6,3)),np.zeros(3)],base='base',receipts=[{'client':'a'}])
"""
    proc=subprocess.Popen([sys.executable,'-c',script,str(path),str(marker)])
    try:
        deadline=time.monotonic()+15
        while not marker.exists() and proc.poll() is None and time.monotonic()<deadline:
            time.sleep(.05)
        assert marker.exists()
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)
    assert RoundCheckpoint(path,'job',6).load() is None
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT COUNT(*) FROM completed_round').fetchone()==(0,)

def test_reopen_validates_recoverable_receipt_payloads(tmp_path):
    a,results=make_round(tmp_path/'a.db')
    a.aggregate_fit(1,results,[])
    reopened=RoundCheckpoint(tmp_path/'a.db','job',6)
    assert len(reopened.load_receipts(1))==2
    with sqlite3.connect(tmp_path/'a.db') as db:
        records=json.loads(db.execute('SELECT receipts FROM completed_round').fetchone()[0])
        records[0]['samples']+=1
        db.execute('UPDATE completed_round SET receipts=?',(json.dumps(records),))
    with pytest.raises(ValueError,match='digest mismatch'):
        reopened.load_receipts(1)
