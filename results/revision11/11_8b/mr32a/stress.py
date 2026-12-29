"""Fixed plan. Run from checkout via runpy.run_path, once per stage."""
import json, os, sys, threading, traceback, uuid, hashlib, platform
from pathlib import Path
from physical_testbed.store import replace_file
from run_loopback_peer import read_outage
from evidence_v21.status_input import _open_snapshot

OUT=Path(__file__).resolve().parent
def data(n):
    return dict(id=f'fault-{n}',start=1,end=1000,**{'from':'node1','to':['node2']})


def record(errors,op,exc):
    errors.append(dict(operation=op,errno=getattr(exc,'errno',None),
        winerror=getattr(exc,'winerror',None),path=getattr(exc,'filename',None),
        target=getattr(exc,'filename2',None),trace=traceback.format_exc()))


def exercise(root,mode):
    root.mkdir()
    path=root/'outage.json'
    tmp=root/'outage.tmp'
    path.write_text(json.dumps(data(0)))
    errors=[]
    counts=[0,0,0]
    def writer(n=100):
        try:
            for i in range(1,n+1):
                op='temp write'
                tmp.write_text(json.dumps(data(i)))
                op='replace'
                replace_file(tmp,path)
                counts[0]+=1
        except Exception as exc:
            record(errors,op,exc)
    def reader(j):
        try:
            for _ in range(150):
                obj,targets=read_outage(path)
                assert obj==data(int(obj['id'][6:])) and targets==['node2']
                counts[j]+=1
        except Exception as exc:
            record(errors,'read/validate',exc)
    if mode=='parallel':
        threads=[threading.Thread(target=writer),*(threading.Thread(target=reader,args=(i,)) for i in (1,2))]
        for t in threads:t.start()
        for t in threads:t.join(10)
        assert not any(t.is_alive() for t in threads)
    else:
        with open(path,opener=_open_snapshot if mode=='shared' else None) as stream:
            writer(1)
            assert json.load(stream)==data(0)
    final=json.loads(path.read_text())
    assert final==data(counts[0])
    return dict(mode=mode,path=str(root),counts=counts,errors=errors)


def run(stage):
    assert stage in ('before','after') and __debug__ and os.name=='nt'
    h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
    with (OUT/(stage+'.jsonl')).open('x',encoding='utf8') as log:
        print(json.dumps(dict(platform=platform.platform(),python=sys.version,
              script=h(__file__),reader=h('run_loopback_peer.py'),writer=h('physical_testbed/store.py'),
              parallel=20,readers=2,reads=150,writes=100,held_each=3)),file=log,flush=True)
        for mode in ('ordinary','shared','parallel'):
            failures=0
            for _ in range(20 if mode=='parallel' else 3):
                root=Path('work')/('race-'+uuid.uuid4().hex)
                result=exercise(root,mode)
                try:
                    for name in ('outage.json','outage.tmp'):
                        (root/name).unlink(missing_ok=True)
                    root.rmdir()
                except OSError as exc:
                    record(result['errors'],'cleanup',exc)
                print(json.dumps(result),file=log,flush=True)
                failures+=bool(result['errors'])
            print(stage,mode,failures,flush=True)
