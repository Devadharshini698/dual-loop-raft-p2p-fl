"""One pinned historical negative. No eligibility override for future trials."""
from collections import Counter
from unittest.mock import patch
import json
import sqlite3
from mr31 import continuation as prev
from mr31.verify import (stored,contribution,logical,read,only,subset,validate_counts,
                         CLIENTS,context,validate_index)
from mr31.assessment import reconcile
from mr3a.outputs import communication
from mr3a.batch import ROOT,OUT,PLANS,cleanup,load,need,save,sha,history

A=OUT.parent/'mr32'
KEY='MR4-N2'
D=prev.TAIL/KEY
PIN='313025babf995bbf5dd27a5fc4c90f4e33b490dd33eb4504d94440174cd96cff'
ATTEMPT='ed5f99bf0d40455896e6ba17ada2fb6e'
PARENT='2c929e9c40717219f81896532b770ddf72be248831250e3344859ba13c7de75f'


def split(items,group):
    need(sorted(i['client'] for i in items)==CLIENTS,'participant mismatch')
    votes=Counter((i['term'],i['leader']) for i in items)
    need(votes=={(1,'node1'):3,(2,'node5'):2},'unexpected voter views')
    e=only(group,'REJECTED')
    need(e['reason']=='no_consensus' and e['selected']==e['failures']==0,'wrong rejection')
    need(all(not i['committed'] and not i['replay'] and i['route']=='direct' for i in items),'wrong outcome')
    arrivals=subset(group,'CONTRIBUTION_COLLECTED')
    need(len(arrivals)==5 and all(x['seq']<e['seq'] for x in arrivals),'collection')
    need(not any(subset(group,k) for k in ('MANIFEST_STAGED','MEMBERSHIP_SELECTED','AGGREGATE_COMPUTED',
             'RAFT_AUTHORIZATION_CONFIRMED','CHECKPOINT_PERSISTED','RECEIPT_RECONCILED')),'unsafe advance')
    return e


def inspect_events(ctx,events):
    starts=sorted(subset(events,'DISPATCH'),key=lambda x:x['ns'])
    need([(x['logical'],x['local']) for x in starts]==[(i,i) for i in range(1,11)],'dispatch')
    boot=only(events,'SERVER_STARTED')['boot']
    need(all(e['boot']==boot for e in events if e['role']=='server'),'server replacement')
    need(not any(subset(events,k) for k in ('STATUS_READ_FAILED','RECOVERY_STARTED','RECOVERY_COMPLETED',
                                           'RELAY_FAILURE','MANIFEST_RESTORED')),'unexpected event')
    rounds,items=[],[]
    for i,start in enumerate(starts):
        end=starts[i+1]['ns'] if i<9 else float('inf')
        group=sorted([e for e in events if start['ns']<=e['ns']<end and e['logical']==i+1],
                     key=lambda e:(e['ns'],e['seq']))
        if i<9:
            result,updates=logical(ctx,group,start,0)
        else:
            updates=[contribution(ctx,group,10,c,[],False,start['pid'],0) for c in CLIENTS]
            e=split(updates,group)
            result=dict(logical=10,submission=1,dispatch_ns=start['ns'],blocked=[],missing=[],
                        rejected_ns=e['ns'],reason=e['reason'],decision_ms=(e['ns']-start['ns'])/1e6)
        rounds.append(result)
        items.extend(updates)
    validate_counts(ctx[0],events,items,9)
    need(len({i['contribution_id'] for i in items})==50,'identity reused')
    return rounds,items


def sources(r,run,raw,rec):
    plan=PLANS[KEY]
    validate_index(ROOT,rec['sources'])
    need(load(run/'schedule.json')['schedule']==plan['schedule'],'schedule drift')
    need(load(run/'lab.json')['recovery_policy']=='standard','policy')
    procs=load(run/'processes.json')
    control=(raw/'controller.log').read_text(errors='replace')
    need(rec['attempts']==load(run/'attempts.json'),'attempts')
    try:
        context(rec,plan,procs,r['exit'],control)
    except ValueError as exc:
        need(str(exc)=='progression mismatch','other mismatch')
    else:
        raise ValueError('original failure absent')
    # Independently check the observed incomplete controller contract, never alter PLANS.
    context(rec,dict(plan,progression=[0,9],liveness='incomplete'),procs,r['exit'],control)
    cleanup(D,1)
    paths=[run/'superlink.log',run/'study0.log',raw/'relay.log',*(run/f'supernode{i}.log' for i in range(5))]
    text='\n'.join(p.read_text(errors='replace') for p in paths)
    need('no_consensus' in text and not (D/'events/exit.json').exists(),'missing outcome')
    need(not any(x in text for x in ['EVIDENCE_WRITE_FAILED','FIT_FAILURE','WinError','Traceback','Exit Code: 800']),
         'worker error')


def election(run,events):
    data=[json.loads(line) for line in (run/'runs/demo/node5.jsonl').read_text().splitlines()]
    vote=next(x for x in data if x['event']=='leader_elected' and x['term']==2)
    trigger=next(x for x in data if x['event']=='election_timeout' and x['term']==1)
    fits=sorted([x for x in subset(events,'FIT_VIEW') if x['logical']==10],key=lambda x:x['utc'])
    need(fits[0]['utc']<trigger['utc']<vote['utc']<fits[-1]['utc'],'election timing')
    return [trigger,vote,*fits,only(events,'REJECTED')]


def audit():
    need(prev.frozen()==PARENT and sha(D/'terminal.json')==PIN,'historical drift')
    rows=history(prev.TAIL,prev.KEYS)
    need(len(rows)==2 and prev.b.accepted(rows[:1])==1,'wrong ledger')
    r,v=rows[1]
    need(r['attempt']==ATTEMPT and r['state']=='failed_verification' and r['closed'] and r['snapshot']
         and v is None,'wrong slot')
    run=ROOT/'work'/r['run']
    raw=ROOT/r['raw']
    rec=load(raw/'record.json')
    sources(r,run,raw,rec)
    events=read(D/'events',KEY,ATTEMPT)
    ref=load(prev.F/'MR0-N0/verified.json')
    connect=sqlite3.connect
    need((run/'healthy.db-wal').stat().st_size==0,'nonempty WAL')
    def immutable(path,**kw):
        need(path.endswith('?mode=ro') and kw['uri'],'read-only')
        return connect(path+'&immutable=1',**kw)
    with patch.object(sqlite3,'connect',immutable):
        tr,members=stored(run,dict(progression=[0,9]),ref)
        rounds,items=inspect_events((PLANS[KEY],run,rec,tr,members,ref),events)
        journals=reconcile(run,items,'N2')
    via=[i for i in items if i['route']=='forwarded']
    need([(i['logical'],i['client']) for i in via]==[(3,'node1'),(4,'node1'),(5,'node1')],'wrong rescue')
    log=(raw/'relay.log').read_text(errors='replace')
    for i in via:
        for label in ('RELAY_INGRESS','RELAY_EGRESS_ACK'):
            need(log.count(f"{label} {i['relay_worker']} {i['token']} ")==1,'relay log')
    return dict(key=KEY,attempt=ATTEMPT,terminal=PIN,original=r['state'],classification='B',
        state='unexpected_safe_noncompletion',expected=[0,10],actual=[0,9],attempts=rec['attempts'],
        rounds=rounds,items=items,journals=journals,trajectory=tr,communication=communication(items),
        observations=election(run,events),counts=Counter(x['event'] for x in events),final_accuracy=None)

