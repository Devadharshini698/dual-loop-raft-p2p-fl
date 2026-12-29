"""Offline 11.8B.2C. Never run a native process or open original databases in SQLite."""
import os, sys, json, shutil, uuid, sqlite3, base64, io, struct
from contextlib import closing
from collections import Counter
from pathlib import Path
import numpy as np
from evidence_v21b.archive import (EV, HOME, OLD, BASE, OUT, KEYS, digest, load, need,
                                   save, sha, utc, validate_index, verify_snapshot)
from evidence_v21b.runner import check, regression_gate, REV, DIAG, NEW, records, pending
sys.path.insert(0,str(EV))
import durable
from formal118b_verify import verify, compare
from audit_revision11_8b import inspect


def matrix(rows):
    need([r['key'] for r in rows]==KEYS,'formal order or duplicate')
    for col in ('attempt','run','raw','journal'):
        need(len({r[col] for r in rows})==25,col)
    for i,r in enumerate(rows):
        need(r['key']==f"{r['seed']}-{r['case']}-{r['mode']}" and not r.get('diagnostic'),'identity')
        need(r['state']==('timeout' if i==6 else 'verified'),'unexpected outcome')


def reconstruct():
    a=check()
    os.chdir(EV)
    later=records(NEW,a['remaining'])
    need(not pending(a['remaining'],later),'unfinished')
    rows=a['records']+later
    matrix(rows)
    progress=[json.loads(l) for l in (OLD/'progress.jsonl').read_text().splitlines()]
    need([(e['key'],e['attempt'],e['state']) for e in progress if e['state']!='running']
         ==[(r['key'],r['attempt'],r['state']) for r in rows[:7]],'old progress')
    need({p.name for p in NEW.glob('*.reservation.json')}=={r['key']+'.reservation.json' for r in later},'reservation')
    for r in later:
        need(r['revision']==sha(REV/'revision.json') and r['writers_closed'],'revision/writers')
    for sid in {r['session'] for r in later}:
        os.environ['V21B_CHECKS']=sid
        regression_gate()
    diag=records(DIAG/'attempt-2',[dict(key='dev-43-smoke-N2')])
    need(diag[0]['state']=='verified','diagnostic qualification')
    excluded=[load(p) for p in [*DIAG.glob('*/dev-43-smoke-N2/result.json'),
              *OLD.parent.glob('development-*/dev-*/result.json')]]
    dirs={p.parent.relative_to(EV).as_posix() for p in OLD.parent.glob('*/record.json')}
    need(len(excluded)==4 and len(dirs)==29 and dirs=={r['raw'] for r in rows+excluded},'unaccounted launch')
    return rows,a,excluded


def weights(receipts,round_id,base):
    from verify_revision11_8a_checkpoint import digest as tensor_hash
    need(sorted(x['client'] for x in receipts)==[f'node{i}' for i in range(1,6)],'client set')
    arrays=[np.zeros((6,3)),np.zeros(3)]
    for x in receipts:
        parts=[np.load(io.BytesIO(base64.b64decode(v,validate=True)),allow_pickle=False) for v in x['tensors']]
        need(len(parts)==2 and x['samples']==90,'budget')
        need(digest(struct.pack('<Q',90)+tensor_hash(parts).encode())==x['digest'],'payload')
        need(digest(repr(('healthy',round_id,base,x['client'])).encode())==x['contribution_id'],'identity')
        for a,b in zip(arrays,parts):
            need(a.shape==b.shape and np.isfinite(b).all(),'tensor')
            a+=b*90
    return [x/450 for x in arrays]


def database(run,report,reference):
    tr=report['trajectory']
    models=[]
    ids=[]
    with closing(sqlite3.connect(run/'healthy.db')) as db:
        rows=db.execute('select round,base,receipts,digest from completed_round order by round').fetchall()
        need(db.execute('select count(*) from checkpoint').fetchone()==(1,),'checkpoint count')
        need(len(rows)==len(tr['rounds'])==tr['authorized_positions'],'positions')
        for i,((rid,base,payload,h),info) in enumerate(zip(rows,tr['rounds'])):
            group=json.loads(payload)
            ids.extend(x['contribution_id'] for x in group)
            need(rid==i+1 and h==info['journal_sha256'],'round')
            arrays=weights(group,rid,base)
            models.append(arrays)
            if reference is not None:
                delta=np.concatenate([(x-y).flatten() for x,y in zip(arrays,reference[i])])
                need(np.all(delta==0),'reference array difference')
                info.update(n0_max_abs=float(abs(delta).max()),n0_l2=float(np.linalg.norm(delta)))
            info['members']=[{k:x[k] for k in ('client','samples','contribution_id','digest')} for x in group]
        stored=db.execute('select payload from checkpoint').fetchone()[0]
        with np.load(io.BytesIO(stored),allow_pickle=False) as latest:
            delta=np.concatenate([(x-latest[k]).flatten() for x,k in zip(arrays,['weights','bias'])])
            need(np.all(delta==0),'final error')
            tr['latest_l2']=float(np.linalg.norm(delta))
    need(len(set(ids))==len(ids)==5*len(rows),'duplicate')
    return models


def boundary(events,r,report):
    if r['case']=='smoke':
        return {}
    marker=report['trigger']
    start=durable.one(events,'RECOVERY_STARTED')
    end=durable.one(events,'RECOVERY_COMPLETED')
    armed=durable.one(events,'CRASH_INJECTION_ARMED')
    obs=load(Path(r['journal'])/'exit.json')
    need(armed['ns']<=obs['ns']<=start['ns']<=end['ns'],'exit order')
    replacement=start
    if r['case']=='C3':
        replacement=next(e for e in events if e['event']=='CLIENT_SUBMITTED' and e['logical']==2
                         and e['pid']==report['replacement_client'] and e['client']=='node1')
    need(replacement['boot']!=armed['boot'] and replacement['pid']!=armed['pid'],'restart')
    return dict(trigger_round=marker['round'],target=armed['role'],old_pid=armed['pid'],old_boot=armed['boot'],
                new_pid=replacement['pid'],new_boot=replacement['boot'],exit_code=obs['exit'],
                old_server=report['servers'][0],new_server=report['servers'][1],armed_utc=armed['utc'],
                exit_ns=obs['ns'],restored=start['logical'],next_round=end['logical'],
                exit_to_progress_s=(end['ns']-obs['ns'])/1e9,restart_to_progress_s=(end['ns']-start['ns'])/1e9)


def trial(r,control,arrays):
    directory=Path(r['journal']).parent
    run=Path('work')/r['run']
    path=Path(r['raw'])/'record.json'
    record=load(path)
    events=durable.read(directory/'events',r['key'],r['attempt'])
    need(record['run']==r['run'] and record['seed']==r['seed'],'link')
    args=record['args']
    for option,value in [('peer-seed',r['seed']),('application-seed',r['seed']),('recovery-policy','standard'),
                         ('study-case',r['case']),('delivery-mode',r['mode']),('study-rounds',5)]:
        need(args[args.index('--'+option)+1]==str(value),'configuration')
    if r['state']=='verified':
        report=verify(path,r['case'],r['mode'],r['seed'],control,r)
        saved=load(directory/'verification.json')
        for name in set(saved)-{'raw_hashes','logs'}:
            need(json.loads(json.dumps(report[name]))==saved[name],r['key']+' '+name)
        need(r['child_exit']==0,'child failure')
    else:
        report=inspect(path)
        need('timed out after 600 seconds' in r['error'] and report['exit']!=0,'timeout proof')
        need(report['trajectory']['authorized_positions']==1 and
             report['trajectory']['rounds'][0]['aggregate']==control['trajectory']['rounds'][0]['aggregate'],'timeout')
        need(Counter(x['state'] for x in report['journal'])==dict(committed=5,pending=4),'partial')
        need(all(x['receipt_matches']==int(x['state']=='committed') for x in report['journal']),'partial receipts')
    models=database(run,report,arrays)
    return report,models,events,boundary(events,r,report)


def details(r,report,events,b):
    tr=report['trajectory']
    n=len(tr['rounds'])
    counts=Counter(e['event'] for e in events)
    journal=report['journal']
    ack=counts['RECEIPT_RECONCILED']
    need(counts['CHECKPOINT_PERSISTED']==n and ack==(5*n if r['mode']=='N2' else 0),'applications')
    need(counts['RAFT_AUTHORIZATION_CONFIRMED']==n+int(r['case']=='C9'),'authorization')
    need([e['logical'] for e in sorted(durable.subset(events,'CHECKPOINT_PERSISTED'),key=lambda e:e['ns'])]
         ==list(range(1,n+1)),'advancement')
    arm=r['case'] if r['case']!='smoke' else r['mode']
    processes=load(Path('work')/r['run']/'processes.json')['processes']
    need(all(p['exit_code'] is not None for p in processes),'direct children')
    if 'snapshot' in r:
        tail=json.loads((Path(r['journal']).parent/'ownership.jsonl').read_text().splitlines()[-1])
        need(tail['owned']==[] and tail['exit']==0,'live job')
    return dict(key=r['key'],seed=r['seed'],arm=arm,version='B.1' if 'snapshot' in r else 'V2.1',
        state=r['state'],attempt=r['attempt'],run=r['run'],total_s=r['total_s'],initial_s=r.get('initial_s'),
        resubmission_s=r.get('resubmission_s'),rounds=n,positions=tr['authorized_positions'],memberships=n*5,
        client_acks=ack if r['mode']=='N2' else None,pending=sum(x['state']=='pending' for x in journal),
        checkpoint=tr['final']['checkpoint_sha256'],max_error=max(tr['final']['absolute_errors']),
        progression='->'.join(['0']+[str(a['after']) for a in report['attempts']]) if report['attempts'] else '0->1 (timeout)',
        job_empty=True if 'snapshot' in r else None, **b)


def copy_trial(r,workspace):
    paths=[Path(r['raw']),Path(r['journal']).parent,Path('work')/r['run']]
    for folder in paths:
        for p in (EV/folder).rglob('*'):
            if not p.is_file() or p.name=='snapshot.zip' or 'flower' in p.relative_to(EV/folder).parts:
                continue
            dest=workspace/p.relative_to(EV)
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(p,dest)
            need(sha(p)==sha(dest),'copy')
    for name,h in load(EV/r['raw']/'record.json')['sources'].items():
        need(sha(EV/name)==h,'source change')
        dest=workspace/name
        dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():
            shutil.copyfile(EV/name,dest)


def execute(out):
    need(__debug__,'assertions required')
    rows,a,excluded=reconstruct()
    print('verified inventory',len(rows),flush=True)
    work=HOME/'work'/('closure-'+uuid.uuid4().hex[:8])
    work.mkdir()
    os.chdir(work)
    table=[]
    evidence={}
    for r in rows:
        copy_trial(r,work)
        if r['mode']=='N0':
            control=arrays=None
        report,models,events,b=trial(r,control,arrays)
        if r['mode']=='N0':
            control,arrays=report,models
        table.append(details(r,report,events,b))
        evidence[r['key']]=dict(trajectory=report['trajectory'],events=Counter(e['event'] for e in events),
            trigger=report['trigger'],raw=r['raw'],verification=r.get('verification_sha256'),
            archive=r.get('snapshot',{}).get('archive'),processes=load(Path('work')/r['run']/'processes.json')['processes'])
        print(r['key'],flush=True)
    os.chdir(HOME)
    save(out/'audit.json',dict(utc=utc(),trials=table,evidence=evidence,excluded=[r['attempt'] for r in excluded],
        provenance={k:a[k] for k in ['archive','manifest','plan','progress','diffs']},
        revision=sha(REV/'revision.json'),terminal=sha(NEW/KEYS[-1]/'terminal.json')))


if __name__=='__main__':
    execute(Path(sys.argv[1]).resolve())
