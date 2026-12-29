"""Windows single-host MR only. No historical runner dispatch."""
import os, sys, json, uuid, time, threading, subprocess, traceback
from pathlib import Path
from evidence_v21b.archive import save, snapshot, verify_snapshot, utc
from evidence_v21b.writers import Job
from .plan import HOME, ROOT, BASE, EV, OUT, DEV, check, matrix, load, need, sha
from .assessment import inspect
from .outputs import summarize

DATA=ROOT/'mr'
PLANS={p['key']:p for p in matrix()}


def preflight():
    check()
    from evidence_v21b.runner import check as parent
    from contextlib import chdir
    with chdir(HOME):
        parent()
    subprocess.run([sys.executable,'-B','run_revision11_8b_batch.py','--preflight'],cwd=EV,check=True)
    need(not (DATA/'formal').is_symlink(),'unexpected destination')


def append(folder,row):
    with (folder/'progress.jsonl').open('a',encoding='utf8') as stream:
        stream.write(json.dumps(dict(at=utc(),**row))+'\n')
        stream.flush()
        os.fsync(stream.fileno())
    print(row,flush=True)


def cleanup(d,code):
    last=json.loads((d/'ownership.jsonl').read_text().splitlines()[-1])
    need(last['owned']==[] and last['exit']==code,'unresolved workers')


def launch(d,row,p):
    cmd=[sys.executable,'-u','run_revision11_8b.py',p['case'],p['mode'],'42']
    env=dict(os.environ,EVIDENCE_V2_KEY=row['key'],EVIDENCE_V2_ATTEMPT=row['attempt'],
             EVIDENCE_V2_PATH=str(d/'events'))
    job=Job()
    expired=threading.Event()
    def stop():
        expired.set()
        job.k.TerminateJobObject(job.h,124)
    # Backstop only. Study still enforces 600/300. Allow setup and teardown separately.
    timer=threading.Timer(600+(300 if p['case']=='MR8' else 0)+480,stop)
    timer.start()
    try:
        row['exit']=job.run(cmd,env,d,False)
        cleanup(d,row['exit'])
        row['closed']=True
    finally:
        timer.cancel()
        timer.join()
        job.close()
    if expired.is_set():
        raise TimeoutError('job backstop')
    raw=ROOT/Path((d/'launcher.log').read_text(errors='replace').splitlines()[0])
    need(raw.parent==ROOT/BASE and raw.name.startswith(p['case']+'-'),'unexpected launcher path')
    row['raw']=raw.relative_to(ROOT).as_posix()
    run=ROOT/'work'/load(raw/'record.json')['run']
    need(run.parent==ROOT/'work' and run.name.startswith('loopback-'),'unexpected run path')
    row['run']=run.name
    return raw,run


def seal(d,row):
    folders=[d]
    required=[d/k for k in ('started.json','launcher.log','ownership.jsonl')]
    if row.get('raw'):
        folders.append(ROOT/row['raw'])
    if row.get('run'):
        run=ROOT/'work'/row['run']
        folders.append(run)
    if 'report' in row:
        required.extend([d/'verified.json',run/'healthy.db',run/'processes.json',run/'attempts.json',
                         ROOT/row['raw']/'record.json',*(run/'state'/f'{x}.json' for x in
                         ('node1','node2','node3','node4','node5'))])
    paths=[f for folder in folders for f in folder.rglob('*') if f.is_file() and
           'flower' not in f.relative_to(folder).parts and f.suffix!='.db-shm']
    return snapshot(d/'snapshot.zip',paths,ROOT,required)


def trial(folder,p,ref,previous):
    d=folder/p['key']
    row=dict(key=p['key'],attempt=uuid.uuid4().hex,freeze=check(),previous=previous,
             session=os.environ['MR_SESSION'],state='started',start=utc())
    save(folder/(p['key']+'.reserved.json'),row)
    d.mkdir()
    (d/'events').mkdir()
    save(d/'started.json',row)
    append(folder,row)
    start=time.monotonic()
    try:
        raw,run=launch(d,row,p)
        row['total_s']=time.monotonic()-start
        need(check()==row['freeze'],'source drift')
        result=inspect(row,p,d,raw,run,ref)
        save(d/'verified.json',result)
        row.update(report=sha(d/'verified.json'),state=result['liveness'])
    except BaseException as e:
        state='interrupted' if isinstance(e,KeyboardInterrupt) else 'failed_verification'
        row.update(error=traceback.format_exc(),state='timeout' if isinstance(e,TimeoutError) else state)
        raise
    finally:
        if row.get('closed'):
            try:
                row['snapshot']=seal(d,row)
            except BaseException:
                row.update(seal_error=traceback.format_exc(),pre_seal=row['state'],state='failed_seal')
        save(d/'result.json',row)
        save(d/'terminal.json',dict(previous=previous,result=sha(d/'result.json')))
        append(folder,dict(key=p['key'],attempt=row['attempt'],state=row['state'],terminal=sha(d/'terminal.json')))
    need(row['state']==p['liveness'],'stopped slot')


def history(folder,keys,verify=True):
    records=[]
    previous=sha(OUT/'freeze.json')
    for i,key in enumerate(keys):
        d=folder/key
        reservation=folder/(key+'.reserved.json')
        if not d.exists() and not reservation.exists():
            continue
        need(i==len(records),'out of order')
        if not (d/'terminal.json').exists():
            records.append((dict(key=key,state='active_or_interrupted'),None))
            continue
        r=load(d/'result.json')
        need(r['previous']==previous and r['key']==key and r['freeze']==sha(OUT/'freeze.json'),'link drift')
        need(load(d/'terminal.json')==dict(previous=previous,result=sha(d/'result.json')),'terminal drift')
        need(load(reservation)==load(d/'started.json') and load(reservation)['attempt']==r['attempt'],'reservation')
        report=None
        if r.get('report'):
            need(sha(d/'verified.json')==r['report'],'report drift')
            report=load(d/'verified.json')
        if verify and 'snapshot' in r:
            verify_snapshot(d/'snapshot.zip',r['snapshot'],ROOT)
        records.append((r,report))
        previous=sha(d/'terminal.json')
    if verify and records and all(r['state']!='active_or_interrupted' for r,_ in records):
        verify_progress(folder,records)
    return records


def verify_progress(folder,records):
    lines=(folder/'progress.jsonl').read_text(encoding='utf8').splitlines()
    need(len(lines)==2*len(records),'incomplete progress history')
    for i,(r,_) in enumerate(records):
        d=folder/r['key']
        start,end=map(json.loads,lines[2*i:2*i+2])
        need(start.pop('at') and end.pop('at'),'missing timestamps')
        need(start==load(d/'started.json') and end==dict(key=r['key'],state=r['state'],
             attempt=r['attempt'],terminal=sha(d/'terminal.json')),'progress mismatch')


def accepted(records):
    for r,report in records:
        need(r['state']==PLANS[r['key']]['liveness'] and report and r.get('closed') and r.get('snapshot'),
             'unverified attempt requires independent review')
    return len(records)


def sequence(folder,keys,resume):
    folder.mkdir(exist_ok=True)
    entries=history(folder,keys)
    need(resume or not entries,'existing slots, no replacement permitted')
    count=accepted(entries)
    if count==len(keys):
        raise ValueError('sequence already complete; no replacement')
    for i in range(count,len(keys)):
        if (DATA/'pause').exists():
            print('Paused between trials')
            return
        from formal118b_plan import ports
        ports()
        reference=load(folder/keys[0]/'verified.json') if i else None
        previous=sha(folder/keys[i-1]/'terminal.json') if i else sha(OUT/'freeze.json')
        try:
            trial(folder,PLANS[keys[i]],reference,previous)
        finally:
            summarize(folder,keys,history(folder,keys,False))
    need(accepted(history(folder,keys))==len(keys),'incomplete')
    if keys==DEV:
        save(folder/'qualified.json',dict(freeze=check(),terminal=sha(folder/keys[-1]/'terminal.json')))
        print('Review development evidence. Qualification digest',sha(folder/'qualified.json'))


def authorize(dev):
    need(accepted(history(dev,DEV))==3,'development required')
    token=dev/'qualified.json'
    need(load(token)==dict(freeze=check(),terminal=sha(dev/DEV[-1]/'terminal.json')),'development drift')
    need(os.environ.get('MR_REVIEW')==sha(token),'supply reviewed qualification SHA-256')


def gate():
    import re
    session=os.environ['MR_SESSION']
    need(re.fullmatch('[0-9a-f]{32}',session),'PowerShell session')
    counts=[]
    for stage in ('focused','standard','strict'):
        b=(OUT/f'{session}-{stage}.txt').read_bytes()
        text=b.decode('utf-16' if b.startswith(b'\xff\xfe') else 'utf-8-sig')
        matches=re.findall(r'^(\d+) passed in ',text,re.M)
        need(text.strip().endswith('exit 0') and len(matches)==1,'missing clean summary')
        counts.append(int(matches[0]))
    need(counts[0]>=33 and counts[1]==counts[2]>=470+counts[0],'regression drift')


def main(action):
    import msvcrt
    dev=DATA/'development'
    formal=DATA/'formal'
    os.chdir(ROOT)
    if action=='status':
        for f,keys in [(dev,DEV),(formal,list(PLANS))]:
            for r,_ in history(f,keys,False):
                print(f.name,r['key'],r['state'],r.get('total_s'))
                log=f/r['key']/'ownership.jsonl'
                if r['state']=='active_or_interrupted' and log.exists():
                    print('Last observation',log.read_text().splitlines()[-1:])
        return
    if action!='summary':
        gate()
    DATA.mkdir(exist_ok=True)
    with (DATA/'batch.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        check()
        if action=='summary':
            for f,keys in [(dev,DEV),(formal,list(PLANS))]:
                if f.exists():
                    summarize(f,keys,history(f,keys))
            return
        preflight()
        if action=='development':
            sequence(dev,DEV,True)
        elif action in ('execute','resume'):
            authorize(dev)
            sequence(formal,list(PLANS),action=='resume')
        else:
            need(action=='verify','unknown action')


if __name__=='__main__':
    main(sys.argv[1])
