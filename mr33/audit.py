"""Independent 17-slot audit. No native process launch or historical writes."""
import csv
import json
import os
import re
import sqlite3
from collections import Counter
from contextlib import chdir
from unittest.mock import patch
from statistics import median
import numpy as np
from mr32 import continuation as c
from mr31.assessment import inspect, read
from mr3a.plan import ROOT, OUT, HOME, load, need, sha, save, index
from .models import reconstruct, receipts, model, CLIENTS

b, p = c.b, c.prev
FINAL = c.TAIL/'summary-1798487434742840900'
DEST = OUT.parent/'mr33'
CATEGORIES = ['direct','via_relay','forwarded','receipt','provisional_reply','durable_reply']


def history():
    need(__debug__ and load(c.TAIL/'anchor.json')==c.link(c.frozen()), 'freeze/link')
    with patch.dict(os.environ,MR_REVIEW=p.QUAL), chdir(ROOT):
        need(c.qualify()=='3cd4c7f0cfd1aef164a4d6f615a997f4ddb9c200098fbba5d9ee5cff870bff63','pin')
    pairs=[]
    for f,keys,n in [(p.F,list(b.PLANS),7),(p.TAIL,p.KEYS,2),(c.TAIL,c.KEYS,8)]:
        slots=b.history(f,keys)
        need(len(slots)==len(list(f.glob('*.reserved.json')))==sum(q.is_dir() for q in f.glob('MR*-N*'))==n,'extra slot')
        pairs.extend((f/r['key'],r,v) for r,v in slots)
    need([r['key'] for _,r,_ in pairs]==list(b.PLANS),'matrix mismatch')
    for field in ['key','attempt','run','raw']:
        need(len({r[field] for _,r,_ in pairs})==17,'duplicate '+field)
    return pairs


def validate(d, r, v, ref):
    k=r['key']
    b.cleanup(d,r['exit'])
    need(r['closed'] and r['snapshot']['files'] and r['freeze']==p.BASE,'unsealed')
    if k==c.KEY:
        return load(c.A/'negative.json'),'unexpected_safe_noncompletion'
    if k==p.K:
        reviewed=load(p.A/'reassessment.json')
        return reviewed['report'],reviewed['state']
    run=ROOT/'work'/r['run']
    need((run/'healthy.db-wal').stat().st_size==0,'nonempty WAL')
    real=sqlite3.connect
    def immutable(path,**kw):
        need(kw['uri'] and path.endswith('?mode=ro'),'read only')
        return real(path+'&immutable=1',**kw)
    with patch.object(sqlite3,'connect',immutable):
        result=inspect(r,b.PLANS[k],d,ROOT/r['raw'],run,ref)
    need(json.loads(json.dumps(result))==v and v['liveness']==r['state'],'historical mismatch '+k)
    return result,r['state']


def metrics(events, chain):
    if len(chain)!=10:
        return None
    last=max(x['ns'] for x in events if x['event']=='CHECKPOINT_PERSISTED')
    w,bias=chain[-1]['arrays']
    correct=0
    for i,client in enumerate(CLIENTS):
        for split,n in [(0,90),(2,30)]:
            gen=np.random.default_rng(np.random.SeedSequence(42,spawn_key=(i,split)))
            y=gen.choice(3,n,p=[.7 if j==i%3 else .15 for j in range(3)])
            x=3*np.eye(3,6)[y]+gen.normal(0,.55,(n,6))
            if split==0:
                need({e['train_digest'] for e in events if e['event']=='FIT_VIEW' and e['client']==client}
                     =={model([x,y])},'wrong training seed')
        hits=int(np.sum((x@w+bias).argmax(axis=1)==y))
        tests=[e for e in events if e['event']=='EVALUATED' and e['split']=='test' and e['client']==client and e['ns']>=last]
        need(len(tests)==1 and tests[0]['accuracy']==hits/30 and tests[0]['logical']==10,'evaluation')
        correct+=hits
    return correct/150


def cost(events):
    frames=[e for e in events if e['event']=='FRAME_SENT']
    sizes=Counter()
    for e in frames:
        category=e['route']
        if e['reply']:
            category='durable_reply' if category=='receipt' else 'provisional_reply'
        need(category in CATEGORIES,'unknown frame')
        sizes[category]+=e['size']
    return dict(frames=len(frames),total_bytes=sum(sizes.values()),**{x+'_bytes':sizes[x] for x in CATEGORIES})


def expand(key,v,events,chain,states):
    native=key.endswith('N0')
    rounds,contrib,traffic=[],[],[]
    for j,x in enumerate(v['rounds']):
        rid=x['logical']
        limit=v['rounds'][j+1]['dispatch_ns'] if j+1<len(v['rounds']) else float('inf')
        group=[e for e in events if x['dispatch_ns']<=e['ns']<limit and e['logical']==rid]
        fits=[t for t in v['items'] if t['logical']==rid and t['submission']==x['submission']]
        ident=dict(key=key,submission=x['submission'],logical=rid)
        ok='checkpoint_ns' in x
        y=chain[rid-1] if ok else {}
        need(len(fits)==5 and all(t['committed']==ok for t in fits),'attempt mismatch')
        rounds.append(dict(**ident,completed=ok,reason=x.get('reason'),decision_ms=x['decision_ms'],
            blocked=' '.join(x['blocked']),dispatch_ns=x['dispatch_ns'],authorization_ns=x.get('authorized_ns'),
            end_ns=x.get('checkpoint_ns',x.get('rejected_ns')),raft_index=y.get('index'),raft_term=y.get('term'),
            checkpoint=y.get('checkpoint'),aggregate=y.get('aggregate'),base=fits[0]['base'],
            members=5*int(ok),max_absolute_error=0 if ok else None,l2_error=0 if ok else None))
        frame=cost(group)
        need(frame['total_bytes']==sum(t.get('total_bytes',0) for t in fits),'bytes')
        traffic.append(dict(**ident,**{k:None if native else val for k,val in frame.items()},
            replay_subset_bytes=None if native else sum(t['replay_bytes'] for t in fits)))
        for t in fits:
            fail=t.get('DIRECT_FAILURE')
            arrival=t.get('CONTRIBUTION_RECEIVED')
            cid=t['contribution_id']
            row=dict(key=key,**t,final_journal=states.get(cid),preserved=states.get(cid)=='committed' or native,
                     failure_to_receive_ms=(arrival-fail)/1e6 if fail and arrival else None)
            contrib.append(row)
    need(cost(events)['frames']==sum(x['frames'] or 0 for x in traffic),'unassigned frames')
    return rounds,contrib,traffic


def trial(d,r,v,state,ref):
    k=r['key']
    run=ROOT/'work'/r['run']
    chain=reconstruct(run,ref)
    events=read(d/'events',k,r['attempt'])
    native=k.endswith('N0')
    claims=receipts(run,events,chain,native)
    need(metrics(events,chain)==v['final_accuracy'],'final test accuracy')
    rows,items,traffic=expand(k,v,events,chain,claims)
    failures=[x for x in items if x.get('DIRECT_FAILURE')]
    relay=[x for x in failures if x['route']=='forwarded' and x['committed']]
    sizes=cost(events)
    n=len(chain)
    need(len({i['contribution_id'] for i in items})==len(claims) or native,'journal count')
    need(len([e for e in events if e['event']=='CHECKPOINT_PERSISTED'])==n,'duplicate')
    result=dict(key=k,attempt=r['attempt'],original_state=r['state'],assessment=state,exit=r['exit'],
        session=r['session'],native_run=r['run'],seconds=r['total_s'],submissions=len(v['attempts']),
        completed=n,progress=n/10,members=5*n,fits=len(items),unique_fits=len({i['contribution_id'] for i in items}),
        pending=list(claims.values()).count('pending') if not native else None,
        acknowledgements=list(claims.values()).count('committed') if not native else None,
        rejected_round_attempts=len(rows)-n,direct_failures=len(failures) if not native else None,
        forwarded=len(relay) if not native else None,preserved_failures=sum(i['preserved'] for i in failures),
        provisional_timeouts=sum('provisional_timeout_ns' in i for i in items),
        replayed=sum(i['replay'] for i in items),unavailable=sum(i['route']=='unavailable' for i in items),
        total_bytes=sizes['total_bytes'] if not native else None,bytes_per_round=sizes['total_bytes']/n if n and not native else None,
        relay_body_bytes=sizes['via_relay_bytes']+sizes['forwarded_bytes'] if not native else None,
        median_failure_to_receive_ms=median(i['failure_to_receive_ms'] for i in relay) if relay else None,
        median_failure_to_checkpoint_ms=median(i['renewed_ms'] for i in relay) if relay else None,
        max_error=0 if n else None,accuracy=v['final_accuracy'],checkpoint=chain[-1]['checkpoint'] if n else None,
        terminal=sha(d/'terminal.json'),seal=r['snapshot']['archive'],sealed_files=len(r['snapshot']['files']),
        extra_test_evaluations=sum(e['event']=='EVALUATED' and e['split']=='test' for e in events)-5*int(n==10),
        events=len(events),ownership='empty at exit',prefix_agreement=True)
    return chain,result,rows,items,traffic


def paired(a,b):
    fields='completed members seconds pending total_bytes bytes_per_round accuracy direct_failures forwarded'.split()
    delta={x:b[x]-a[x] if a[x]!=None and b[x]!=None else None for x in fields}
    return dict(case=a['key'].split('-')[0],N1=a,N2=b,N2_minus_N1=delta)


def compute():
    pairs=history()
    baseline=None
    trials,rounds,items,traffic=[],[],[],[]
    with (FINAL/'trials.csv').open(encoding='utf-8-sig') as stream:
        existing=list(csv.DictReader(stream))
    for i,((d,r,v),old) in enumerate(zip(pairs,existing,strict=True)):
        report,state=validate(d,r,v,pairs[0][2] if i else None)
        chain,t,x,y,z=trial(d,r,report,state,baseline)
        if not i:
            baseline=chain
        need(old['attempt']==t['attempt'] and old['key']==t['key'] and int(old['completed'])==t['completed']
             and (old['total_bytes'] or None)==(str(t['total_bytes']) if i else None),'summary conflict')
        trials.append(t)
        rounds.extend(x)
        items.extend(y)
        traffic.extend(z)
        print(t['key'],t['assessment'],t['completed'],flush=True)
    return trials,rounds,items,traffic


def table(path,rows):
    with path.open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)


def export(path):
    trials,rounds,items,traffic=compute()
    path.mkdir()
    for name,data in zip(['trials','rounds','preservation','communication'],[trials,rounds,items,traffic]):
        table(path/(name+'.csv'),data)
    save(path/'pairs.json',[paired(trials[i],trials[i+1]) for i in range(1,17,2)])
    save(path/'audit.json',dict(seed=42,protocol=sha(b.ROOT/b.BASE/'protocol.json'),freeze=p.BASE,
        revisions=[c.PARENT,c.frozen()],source=sha(HOME/'mr33/audit.py'),reconstruction=sha(HOME/'mr33/models.py'),
        historical_summary=sha(FINAL/'trials.csv'),trials=trials,safety='No observed violations in retained evidence',
        scope='Native loopback. One seed. Independent reconstruction of every committed prefix.',
        training_complete=sum(x['completed']==10 for x in trials),duplicate_applications=0,unauthorized_advances=0,
        totals={k:sum(t[k] or 0 for t in trials) for k in ['completed','members','pending','fits','unique_fits',
        'acknowledgements','rejected_round_attempts','forwarded','direct_failures','total_bytes','sealed_files']}))


if __name__=='__main__':
    export(DEST)
