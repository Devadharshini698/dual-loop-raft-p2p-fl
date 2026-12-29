"""Strict prospective gate for the secondary matrix. A noncompletion cannot qualify as training."""
import json
from collections import Counter
from mr31.verify import read
from evidence_v21b.archive import digest,validate_index,sha
from .prepare import ROOT,need,load
from .boundaries import verify, one, take
from .models import CLIENTS, reconstruct, receipts
from .audit import cost, p


def selections(ev,rid,m):
    hits=sorted(take(ev,'MEMBERSHIP_SELECTED',rid),key=lambda x:x['ns'])
    repeat=ev[0]['experiment']=='C6' and rid==2
    need(len(hits)==1+int(repeat),'unexpected selection count')
    need(all(x['members']==m['contributions'] and x['base']==m['base'] for x in hits),'selection changed')
    if repeat:
        a=one(ev,'CRASH_INJECTION_ARMED',2)
        restart=one(ev,'RECOVERY_STARTED')
        need(hits[0]['boot']==a['boot']!=restart['boot']==hits[1]['boot'] and
             hits[0]['ns']<=a['ns']<=restart['ns']<=hits[1]['ns'],'selection boundary')
    return hits[-1]


def trajectory(chain,ev,n):
    need(len(take(ev,'CHECKPOINT_PERSISTED'))==len(take(ev,'RAFT_AUTHORIZATION_CONFIRMED'))==n,'advance')
    need(len(take(ev,'MEMBERSHIP_SELECTED'))==n+int(ev[0]['experiment']=='C6'),'selection count')
    need(len(take(ev,'MANIFEST_STAGED'))==n,'staging count')
    need(len(take(ev,'AGGREGATE_COMPUTED'))==n+int(ev[0]['experiment']=='C8'),'unexpected computation')
    for rid,r in enumerate(chain,1):
        m=r['manifest']
        expected=digest(json.dumps(m,sort_keys=True,separators=(',',':')).encode())
        selected=selections(ev,rid,m)
        stage=one(ev,'MANIFEST_STAGED',rid)
        auth=one(ev,'RAFT_AUTHORIZATION_CONFIRMED',rid)
        saved=one(ev,'CHECKPOINT_PERSISTED',rid)
        computations=take(ev,'AGGREGATE_COMPUTED',rid)
        changes=take(ev,'MANIFEST_RESTORED',rid)
        need(all(x['manifest']==expected for x in [stage,auth,saved,*computations,*changes]),'manifest mismatch')
        need(auth['index']==r['index'] and auth['term']==r['term'] and saved['checkpoint']==r['checkpoint'],'position')
        need(computations and all(x['aggregate']==r['aggregate'] for x in computations),'weighted aggregate')
        need(selected['ns']<=stage['ns']<=max(x['ns'] for x in computations)<=auth['ns']<=saved['ns'],'stage order')
        for row in m['contributions']:
            collected=[x for x in take(ev,'CONTRIBUTION_COLLECTED',rid) if x['client']==row['client']]
            need(collected and all(all(x[k]==v for k,v in row.items()) for x in collected),'member origin')
            ack,=[x for x in take(ev,'RECEIPT_RECONCILED',rid) if x['client']==row['client']]
            need(ack['ns']>=saved['ns'],'early durable acknowledgement')


def processes(case,record,run,raw,exit_code):
    validate_index(ROOT,record['sources'])
    need((record['seed'],record['case'],record['mode'])==(42,case,'N2'),'configuration')
    lab=load(run/'lab.json')
    need(lab['recovery_policy']=='standard' and [x['node_id'] for x in lab['nodes']]==CLIENTS,'wrong cluster')
    need(record['exit']==exit_code and record['run']==run.name,'unexpected launcher outcome')
    attempts=load(run/'attempts.json')
    need(record['attempts']==attempts and 1<=len(attempts)<=2 and attempts[0]['before']==0,'attempt count')
    if len(attempts)==2:
        need(attempts[1]['before']==attempts[0]['after']<5,'unexpected resubmission')
    meta=load(run/'processes.json')
    procs=meta['processes']
    need(all(x['exit_code'] is not None for x in procs) and record['relay_exit'] is not None,'ownership')
    names=[x['name'] for x in procs]
    need(names[:11]==CLIENTS+['superlink']+[f'supernode{i}' for i in range(5)],'missing process')
    for i,x in enumerate(attempts):
        need(0<x['seconds']<=[601,301][i] and any(y['pid']==x['pid'] and y['exit_code']==x['exit']
             and y['name']=='study'+str(i) for y in procs),'submission identity/deadline')
    if exit_code:
        need(case=='C4' and exit_code==1 and meta['error']=="RuntimeError('incomplete durable trajectory')"
             and record['failure']=="RuntimeError('incomplete execution')",'unexpected failure')
    else:
        need(not meta['error'] and not record.get('failure'),'controller failure')
    logs=[run/'superlink.log',*(run/f'supernode{i}.log' for i in range(5)),raw/'relay.log',raw/'controller.log',
          *(run/f'study{i}.log' for i in range(len(attempts)))]
    text='\n'.join(x.read_text(errors='replace') for x in logs)
    need(not any(x in text for x in ['EVIDENCE_WRITE_FAILED','WinError 10038','TimeoutExpired']),'runtime error')
    return procs,attempts


def retained(ev,chain,run):
    for fit in take(ev,'FIT_VIEW'):
        rid=fit['logical']
        node=fit['client']
        client=load(run/'clients'/node/f'{rid}.json')
        from .models import decode, model
        need(model(decode(client,rid,client['receipt_base']))==fit['model_digest'],'training payload changed')
        need(fit['metrics']['receipt_base']==client['receipt_base'] and fit['metrics']['raft_voter_id']==node,
             'client origin drift')
    for rid,r in enumerate(chain,1):
        for m in r['members']:
            candidates=[e for e in take(ev,'FIT_VIEW',rid) if e['client']==m['client']]
            need(any([e['metrics']['raft_term'],e['metrics']['raft_leader'],m['client']]==m['signature']
                     for e in candidates),'missing original Raft view')
    need(len(take(ev,'FIT_BEGIN'))==len(take(ev,'FIT_VIEW')),'missing training result')


def assess(d,r,raw,run):
    case=r['key']
    rec=load(raw/'record.json')
    procs,attempts=processes(case,rec,run,raw,r['exit'])
    ev=read(d/'events',case,r['attempt'])
    need(not take(ev,'STATUS_READ_FAILED'),'missing native state')
    ref=load(p.F/'MR0-N0/result.json')
    reference=reconstruct(p.ROOT/'work'/ref['run'])
    chain=reconstruct(run,reference)
    n=len(chain)
    need(n==attempts[-1]['after']==rec['verification']['authorized_positions'],'durable progression')
    claims=receipts(run,ev,chain)
    need(len(claims)==5*(n+int(case=='C4')),'unexpected journal count')
    retained(ev,chain,run)
    trajectory(chain,ev,n)
    evidence=verify(case,ev,d,run,raw,rec,chain,procs)
    if case=='C4':
        need(n==1 and r['exit']==1 and one(ev,'REJECTED',2)['reason']=='insufficient_consistent_clients'
             and {e['client'] for e in take(ev,'CONTRIBUTION_COLLECTED',2)}==set(CLIENTS[1:])
             and not take(ev,'RECEIPT_RECONCILED',2),'unexplained relay stop')
    else:
        need(n==5 and r['exit']==0,'incomplete')
        observations=[e for e in take(ev,'EVALUATED',5) if e['split']=='test'
                      and e['ns']>=one(ev,'CHECKPOINT_PERSISTED',5)['ns']]
        need(sorted(e['client'] for e in observations)==CLIENTS and all(e['count']==30 and 0<=e['accuracy']<=1
             for e in observations),'missing evaluation')
    return dict(key=case,attempt=r['attempt'],attempts=attempts,committed=n,unique=5*n,
                acknowledgements=Counter(claims.values()),evidence=evidence,checkpoint=chain[-1]['checkpoint'],
                communication=cost(ev),events=Counter(e['event'] for e in ev),
                accuracy=sum(e['accuracy']*e['count'] for e in observations)/150 if n==5 else None,
                training_complete=n==5,safety='verified observed prefix',
                liveness='completed' if n==5 else 'expected_safe_noncompletion')
