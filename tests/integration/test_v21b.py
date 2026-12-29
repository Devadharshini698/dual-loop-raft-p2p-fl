"""Isolated Windows descendant writer checks and prospective ledger invariants."""
from pathlib import Path
import os
import shutil
import sys
import uuid
import pytest
from evidence_v21b.archive import (EXCEPTIONS, KEYS, TAIL, digest, partition, reconcile,
                                   snapshot, validate_index)
from evidence_v21b.ledger import pending, reference, summary
from evidence_v21b.writers import Job, wait_empty


@pytest.fixture
def folder():
    path=Path('work')/uuid.uuid4().hex
    path.mkdir(parents=True)
    yield path
    for p in path.glob('*.zip'):
        p.chmod(0o666)
    shutil.rmtree(path)


@pytest.mark.parametrize('delay',[0,.25])
def test_final_output(folder,delay):
    if os.name!='nt':
        import subprocess
        child=subprocess.Popen([sys.executable,'-c',f'import time;time.sleep({delay});print(1)'],
                               stdout=subprocess.PIPE)
        wait_empty(lambda:child.poll() is None)
        assert child.communicate()[0].strip()==b'1'
        return
    code=f'import time;time.sleep({delay});print("late",flush=True)'
    launch=f'import subprocess,sys;subprocess.Popen([sys.executable,"-c",{code!r}])'
    job=Job()
    try:
        assert job.run([sys.executable,'-c',launch],os.environ,folder,True)==0
        assert job.pids()==[]
        assert (folder/'launcher.log').read_text().strip()=='late'
    finally:
        job.close()


def test_active_writer_blocks():
    with pytest.raises(RuntimeError):
        wait_empty(lambda:[15],0)


def test_mutation(folder):
    p=folder/'sample'
    p.write_bytes(b'one')
    seal=snapshot(folder/'snapshot.zip',[p],folder)
    p.write_bytes(b'two')
    with pytest.raises(ValueError):
        validate_index(folder,seal['files'])


@pytest.mark.parametrize('key',EXCEPTIONS)
def test_known_prefix(key):
    name,n=EXCEPTIONS[key]
    data=b'a'*n
    assert reconcile(key,name,data+TAIL,digest(data))['appended_bytes']==55


@pytest.mark.parametrize('data',[TAIL+b'!',b'other',TAIL*2])
def test_unknown_suffix(data):
    name,n=EXCEPTIONS[KEYS[1]]
    with pytest.raises(ValueError):
        reconcile(KEYS[1],name,b'a'*n+data,digest(b'a'*n))


def plan():
    return [dict(key=k,case=k.split('-')[1],seed=int(k[:2]),mode=k.split('-')[2]) for k in KEYS]


def original():
    return [dict(r,state='verified' if i<6 else 'timeout',total_s=10) for i,r in enumerate(plan()[:7])]


def test_original():
    rows=original()
    assert len(partition(plan(),rows))==18
    assert summary(rows)['timeouts']==1
    rows[-1]['state']='verified'
    with pytest.raises(ValueError):
        partition(plan(),rows)


def test_order():
    with pytest.raises(ValueError):
        partition(plan()[::-1],original())


def test_duplicate():
    r=dict(plan()[7],state='verified')
    with pytest.raises(ValueError):
        pending(plan()[7:],[r,r])


def test_reference():
    assert reference(43,'N0',original())=='43-smoke-N0'
    assert reference(43,'N2',original()) is None
    assert reference(44,'N0',original()) is None


def test_source_drift(folder):
    (folder/'source').write_bytes(b'changed')
    with pytest.raises(ValueError):
        validate_index(folder,{'source':digest(b'old')})


@pytest.mark.parametrize('state',['interrupted','failed_verification','timeout','integrity_violation','verified'])
def test_mandatory_stop(state):
    with pytest.raises(ValueError):
        pending(plan()[7:],[dict(plan()[7],state=state,safety_violation=state=='verified')])


def test_between_trial_resume():
    assert pending(plan()[7:],[dict(plan()[7],state='verified')])==plan()[8:]


def test_interrupted_reservation(folder,monkeypatch):
    from evidence_v21b import ledger
    from evidence_v21b.archive import save, sha
    monkeypatch.setattr(ledger,'OUT',folder)
    save(folder/'amendment.json',{})
    slot=plan()[7]
    save(folder/(slot['key']+'.reservation.json'),dict(previous=sha(folder/'amendment.json')))
    with pytest.raises(ValueError):
        pending([slot],ledger.records(folder,[slot]))
