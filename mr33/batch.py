"""One-shot secondary batch. No automatic formal retry or repair of an open reservation."""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import uuid
from contextlib import chdir
from evidence_v21b.archive import snapshot, verify_snapshot, utc, validate_index
from evidence_v21b.writers import Job
from .assess import assess
from .audit import b, history
from .prepare import (ROOT, HOME, STORE, RESULT, BASE, DEV, FORMAL, PREREQ, LOCK, frozen,
                      load, need, save, sha, index, gate)

QUAL=STORE/'development/qualified.json'
PAUSE=STORE/'pause'


def port_check():
    subprocess.run([sys.executable,'-B','-c','from formal118b_plan import ports; ports()'],cwd=ROOT,check=True)


def preflight(session):
    need(re.fullmatch('[0-9a-f]{32}',session) and __debug__,'session')
    need(not any(k.startswith('EVIDENCE_V2_') or k in ('MR33_CASE','PYTEST_ADDOPTS') for k in os.environ),
         'use a clean shell without experimental overrides')
    root=STORE/'logs'
    logs=[root/f'{session}-{k}.txt' for k in ('focused','standard','strict')]
    counts=[]
    for log in logs:
        data=log.read_bytes()
        text=data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8-sig')
        hits=re.findall(r'^(\d+) passed in ',text,re.M)
        need(len(hits)==1 and text.strip().endswith('exit 0'),'incomplete regression '+log.name)
        counts.append(int(hits[0]))
    need(counts[0]>68 and counts[1]==counts[2]>=475+counts[0],'regression count')
    lock=frozen()
    with chdir(b.ROOT):
        b.preflight()
    rows=history()
    need(sha(rows[-1][0]/'terminal.json')=='a0c0fb1eb7e57c1796de16a1d7e201b615845b4f165d6574b5d69b6959cfd00a','MR terminal')
    port_check()
    save(root/f'{session}-gate.json',dict(source=lock,counts=counts,files=index(logs,ROOT),at=utc()))
    print('Frozen sources, linked ledgers, both suites, environment and ports verified.',flush=True)
    return lock


def launch(d,r):
    cmd=[sys.executable,'-B','-u','run_revision11_8b.py',r['key'],'N2','42']
    env=dict(os.environ,EVIDENCE_V2_KEY=r['key'],EVIDENCE_V2_ATTEMPT=r['attempt'],
             EVIDENCE_V2_PATH=str(d/'events'),MR33_CASE=r['key'])
    job=Job()
    def stop():
        job.k.TerminateJobObject(job.h,124)
    timer=threading.Timer(600+300+480,stop)
    timer.start()
    try:
        with chdir(ROOT):
            r['exit']=job.run(cmd,env,d,False)
        b.cleanup(d,r['exit'])
        r['closed']=True
    finally:
        timer.cancel()
        timer.join()
        job.close()
    raw=ROOT/(d/'launcher.log').read_text().splitlines()[0]
    need(raw.parent==ROOT/BASE and raw.name.startswith(r['key']+'-'),'raw path')
    r['raw']=raw.relative_to(ROOT).as_posix()
    run=ROOT/'work'/load(raw/'record.json')['run']
    need(run.parent==ROOT/'work' and run.name.startswith('loopback-'),'invalid run')
    r['run']=run.name
    return raw,run


def seal(d,r):
    roots=[d]
    if r.get('raw'):
        roots.append(ROOT/r['raw'])
    if r.get('run'):
        roots.append(ROOT/'work'/r['run'])
    paths=[p for root in roots for p in root.rglob('*') if p.is_file()
           and 'flower' not in p.relative_to(root).parts and p.suffix!='.db-shm']
    return snapshot(d/'snapshot.zip',paths,ROOT,[d/'started.json',d/'launcher.log',d/'ownership.jsonl'])


def trial(folder,key,session,lock,previous):
    need(lock==frozen(),'source drift')
    port_check()
    d=folder/key
    start=dict(key=key,session=session,attempt=uuid.uuid4().hex,start=utc(),previous=previous,
               source=lock,phase=folder.name,gate=sha(STORE/'logs'/f'{session}-gate.json'))
    save(folder/f'{key}.reserved.json',start)
    d.mkdir()
    (d/'events').mkdir()
    save(d/'started.json',start)
    r=dict(start,state='unverified')
    print(start,flush=True)
    begin=time.monotonic()
    try:
        raw,run=launch(d,r)
        r['seconds']=time.monotonic()-begin
        need(frozen()==lock,'source drift')
        report=assess(d,r,raw,run)
        save(d/'verified.json',report)
        r.update(state=report['liveness'],report=sha(d/'verified.json'))
    except BaseException:
        r['error']=traceback.format_exc()
        raise
    finally:
        if r.get('closed'):
            try:
                r['snapshot']=seal(d,r)
            except BaseException:
                r.update(state='seal_failed',error=traceback.format_exc())
        save(d/'result.json',r)
        save(d/'terminal.json',dict(previous=previous,result=sha(d/'result.json')))
        print(key,r['state'],flush=True)
    need('snapshot' in r,'unsealed attempt')
    return sha(d/'terminal.json')


def ledger(folder,plan,first,full=True):
    records=[]
    previous=first
    for i,key in enumerate(plan):
        marker=folder/f'{key}.reserved.json'
        d=folder/key
        if not d.exists() and not marker.exists():
            continue
        need(i==len(records),'out of order')
        if not (d/'terminal.json').exists():
            records.append(dict(key=key,state='open_or_interrupted'))
            continue
        r=load(d/'result.json')
        need(load(d/'terminal.json')==dict(previous=previous,result=sha(d/'result.json')),'seal link')
        need(r['previous']==previous and r['key']==key and r['source']==sha(LOCK),'provenance')
        need(load(marker)==load(d/'started.json') and all(r[k]==v for k,v in load(marker).items()),'reservation')
        if full:
            g=STORE/'logs'/(r['session']+'-gate.json')
            need(sha(g)==r['gate'],'session drift')
            validate_index(ROOT,load(g)['files'])
            if 'snapshot' in r:
                verify_snapshot(d/'snapshot.zip',r['snapshot'],ROOT)
        previous=sha(d/'terminal.json')
        records.append(dict(key=key,state=r['state'],attempt=r['attempt'],terminal=previous,
                            seconds=r.get('seconds'),snapshot='snapshot' in r,exit=r.get('exit')))
    need(len(records)==len(list(folder.glob('*.reserved.json'))),'extra reservations')
    return records


def good(rows):
    for r in rows:
        expected='expected_safe_noncompletion' if r['key']=='C4' else 'completed'
        need(r['state']==expected and r['snapshot'],'review required for '+r['key'])
    return {x['key'] for x in rows}


def dependencies(key,done):
    need(set(PREREQ.get(key,[]))<=done,'missing control '+key)


def qualification(rows,lock):
    need(list(r['key'] for r in rows)==DEV and len(good(rows))==len(DEV),'development incomplete')
    gates={k:[r['terminal'] for r in rows if gate(r['key'])==k] for k in ['boundary','delivery','leadership']}
    need(all(gates.values()),'missing family qualification')
    return dict(source=lock,records=rows,gates=gates,formal=FORMAL)


def run(action,review,lock):
    dev=QUAL.parent
    dev.mkdir(exist_ok=True)
    if action=='development':
        folder,plan,first=dev,DEV,lock
    else:
        need(QUAL.exists() and review==sha(QUAL),'review SHA required')
        need(qualification(ledger(dev,DEV,lock),lock)==load(QUAL),'development drift')
        folder,plan,first=STORE/'formal',FORMAL,review
        folder.mkdir(exist_ok=True)
    rows=ledger(folder,plan,first)
    done=good(rows)
    need(len(rows)<len(plan) and (action!='execute' or not rows),'no re-execution')
    need(action!='resume' or rows,'no formal reservation to resume')
    if PAUSE.exists() and action in ('resume','development'):
        PAUSE.rename(STORE/('resumed-'+uuid.uuid4().hex))
    previous=rows[-1]['terminal'] if rows else first
    for key in plan[len(rows):]:
        if PAUSE.exists():
            print('Paused before',key)
            return
        if action!='development':
            dependencies(key,done|{'MR2-N2','MR3-N2','C10','lost'})
        previous=trial(folder,key,os.environ['X33_SESSION'],lock,previous)
        done.add(key)
    rows=ledger(folder,plan,first)
    need(len(good(rows))==len(plan),'incomplete')
    if action=='development':
        save(QUAL,qualification(rows,lock))
        print('STOP. Review development before authorizing formal execution.',sha(QUAL))
    else:
        report(True)


def report(write):
    records={}
    for name,plan,first in [('development',DEV,sha(LOCK)),('formal',FORMAL,sha(QUAL) if QUAL.exists() else None)]:
        folder=STORE/name
        rows=ledger(folder,plan,first,write)
        records[name]=dict(reserved=len(rows),planned=len(plan),rows=rows)
        print(name,len(rows),'/',len(plan),'reserved')
        for row in rows:
            print(row['key'],row['state'],row.get('seconds'))
            if row.get('snapshot') and (folder/row['key']/'verified.json').exists() and write:
                row['report']=load(folder/row['key']/'verified.json')
    if QUAL.exists():
        print('Development review SHA-256',sha(QUAL))
    if write:
        output=STORE/('summary-'+uuid.uuid4().hex+'.json')
        save(output,records)
        print(output)


def main():
    import msvcrt
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['verify','development','execute','resume','status','summary','pause'])
    parser.add_argument('--review')
    args=parser.parse_args()
    if args.action=='pause':
        PAUSE.touch()
        return
    if args.action=='status':
        return report(False)
    with (STORE/'batch.lock').open('a+b') as f:
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        if args.action=='summary':
            return report(True)
        lock=preflight(os.environ['X33_SESSION'])
        if args.action!='verify':
            run(args.action,args.review,lock)


if __name__=='__main__':
    main()
