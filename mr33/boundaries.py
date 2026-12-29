"""Fail closed on missing or ambiguous fault evidence. Read observations only."""
import json
from collections import Counter
from .models import CLIENTS
from .prepare import GROUP, CONTROL, load, need
from .peer_probe import LEADERS


def take(events,name,rid=None):
    return [e for e in events if e['event']==name and (rid is None or e['logical']==rid)]


def one(events,name,rid=None):
    hits=take(events,name,rid)
    need(len(hits)==1,f'{name} round {rid}, got {len(hits)}')
    return hits[0]


def target(events,name,rid=2):
    row,=[e for e in take(events,name,rid) if e.get('client')=='node1']
    return row


def death(case,events,d,run,raw):
    marker=load((raw if case in ('C4','C5') else run)/(case+'.json'))
    a=one(events,'CRASH_INJECTION_ARMED',2)
    need(a['point']==case==marker['point'] and marker['round']==2 and marker['session']=='healthy','case mismatch')
    need(a['pid']==marker['pid'] and a['boot']==marker['boot'] and a['client']==marker['client'],'crash owner')
    observed=load(d/'events/exit.json')
    need(observed['journal']==f"{a['pid']}-{a['boot']}.jsonl" and observed['exit']==86,'exit missing')
    before=[x for x in events if x['boot']==a['boot'] and x['seq']<a['seq']]
    need(a['seq']==len([x for x in events if x['boot']==a['boot']]),'activity after death')
    names=dict(C1='FIT_VIEW',C2='FRAME_SENT',C4='RELAY_IN',C5='FRAME_SENT',C6='MEMBERSHIP_SELECTED',
               C7='MANIFEST_STAGED',C8='AGGREGATE_COMPUTED',C13='FRAME_SENT',C14='CHECKPOINT_PERSISTED',D8='FRAME_SENT')
    last=before[-1]
    need(last['event']==names[case] and last['logical']==2,'boundary mismatch')
    if case in ('C1','C2','D8','C13'):
        need(a['client']=='node1' and a['role']=='client','client identity')
    if case in ('C2','D8','C5','C13'):
        need(last['route']==dict(C2='direct',D8='direct',C5='forwarded',C13='receipt')[case]
             and not last['reply'],'wrong frame boundary')
    return a,observed


def client(case,ev,a):
    if case=='C13':
        ack=target(ev,'RECEIPT_RECONCILED')
        req=[e for e in take(ev,'FRAME_SENT',2) if e['token']==ack['contribution_id'] and e['reply']]
        need(ack['boot']!=a['boot'] and ack['ns']>=a['ns'] and len(req)>=2,'client reconciliation not observed')
        return
    views=sorted([e for e in take(ev,'FIT_VIEW',2) if e['client']=='node1'],key=lambda x:x['ns'])
    need(len(views)==2 and views[0]['boot']==a['boot']!=views[1]['boot'] and views[1]['ns']>=a['ns']
         and views[1]['replay'] and views[0]['model_digest']==views[1]['model_digest'],'lost original update')
    first=[e for e in take(ev,'CLIENT_SUBMITTED',2) if e['boot']==a['boot']]
    need(len(first)==int(case!='C1'),'wrong transmission count')
    if case=='D8':
        received=[e for e in take(ev,'CONTRIBUTION_RECEIVED',2) if e['client']=='node1']
        need(len(received)==2 and min(e['ns'] for e in received)<=a['ns']<=max(e['ns'] for e in received),
             'post-restart arrival missing')


def crash(case,ev,d,run,raw,record):
    a,obs=death(case,ev,d,run,raw)
    if case in ('C4','C5'):
        token=one(ev,'RELAY_IN',2)['token']
        route=[x for x in ev if x.get('token')==token]
        need(one(route,'RELAY_IN')['boot']==a['boot'] and one(route,'DIRECT_FAILURE')['error']=='ConnectionRefusedError',
             'relay identity')
        need(len(take(route,'CONTRIBUTION_VALIDATED'))==int(case=='C5'),'relay boundary')
        need(len(take(route,'RELAY_FAILURE'))==1 and record['relay_exit']==86,'relay exit')
        need(not any(e['reply'] and e['route']=='via_relay' for e in take(route,'FRAME_SENT')),'unexpected reply')
    elif case in ('C1','C2','D8','C13'):
        client(case,ev,a)
    else:
        offset=2 if case=='C14' else 1
        replacement=one(ev,'RECOVERY_STARTED')
        need(a['role']=='server' and replacement['boot']!=a['boot'] and replacement['logical']==offset
             and replacement['ns']>=a['ns'],'server replacement')
        need(len(take(ev,'MANIFEST_RESTORED',2))==int(case in ('C7','C8')),'unexpected staging')
        need(record['attempts'][0]['after']==offset and len(record['attempts'])==2,'restart offset')
    return dict(crash=a,observed_exit=obs)


def duplicate(case,ev):
    challenge=one(ev,'D_CHALLENGE',2)
    reason={'D9':'conflicting contribution',**dict.fromkeys(['D10','D11','D12'],'context mismatch')}
    refused=one(ev,'D_REJECTED',2)
    need(challenge['token']==refused['token']==one(ev,'D_CLOSED',2)['token']
         and refused['reason']==reason.get(case,'closed round or invalid route'),'no receiver-side rejection')
    anchor={'D4':'MEMBERSHIP_SELECTED','D5':'MANIFEST_STAGED','D6':'CHECKPOINT_PERSISTED',
            'C14':'RECOVERY_STARTED','CF5':'RECEIPT_EOF'}.get(case)
    if anchor:
        need(one(ev,anchor,2)['ns']<=challenge['ns'] and
             target(ev,'CLIENT_SUBMITTED')['token']==challenge['token'],'late duplicate mismatch')
    if case=='D10':
        need(target(ev,'CLIENT_SUBMITTED',1)['token']==challenge['token'],'previous round not replayed')
    if case in ('D9','D11','D12'):
        need(target(ev,'CLIENT_SUBMITTED')['token']!=challenge['token'],'challenge unchanged')
    return dict(challenge=challenge,refusal=refused)


def parallel(case,ev):
    token=target(ev,'CLIENT_SUBMITTED')['token']
    hits=[e for e in ev if e.get('token')==token]
    arrivals=sorted(take(hits,'CONTRIBUTION_VALIDATED'),key=lambda e:e['seq'])
    routes=[e['route'] for e in arrivals]
    need(sorted(routes)==['direct','forwarded'] and len(take(hits,'RELAY_IN'))==1,'missing delivery')
    need(len(take(hits,'D_REPLY'))==len(take(hits,'D_SEND'))==2,'pair evidence')
    need(one(ev,'DEDUPLICATED',2)['duplicates']==1 and one(ev,'DEDUPLICATED',2)['unique']==5,'duplicate handling')
    times=sorted(e['ns'] for e in take(hits,'D_SEND'))
    if case=='D3':
        need(times[1]<=min(e['ns'] for e in take(hits,'D_REPLY')),'no observed overlapping requests')
    else:
        need(routes[0]==('direct' if case=='D1' else 'forwarded'),'incorrect arrival order')
    return dict(routes=routes,send_skew_ms=(times[1]-times[0])/1e6,
                arrival_skew_ms=(arrivals[-1]['ns']-arrivals[0]['ns'])/1e6)


def leadership(case,ev,run,chain,processes):
    rows=[json.loads(s) for f in run.glob('peer-*.jsonl') for s in f.read_text().splitlines()]
    need({x['node'] for x in rows}<=set(CLIENTS),'foreign voter')
    elections=[x for x in rows if x['phase']=='election']
    need(elections and len({x['term'] for x in elections})==len(elections),'election conflict')
    for node in CLIENTS:
        terms=[x['term'] for x in rows if x['node']==node]
        need(terms==sorted(terms),'term decreased')
    for x in elections:
        need(3<=len(set(x['voters']))==len(x['voters']) and set(x['voters'])<=set(CLIENTS),'election votes')
    for i,r in enumerate(chain,1):
        x,=[x for x in rows if x['phase']=='commit' and x['round']==i]
        need(x['manifest']==r['manifest'] and x['index']==x['commit']==r['index'] and x['term']==r['term']
             and 3<=len(set(x['acks']))==len(x['acks']) and set(x['acks'])<=set(CLIENTS),'majority')
        need(any(v['node']==x['node'] and v['term']==x['term'] for v in elections),'unknown leader')
    fix=load(run/'replacement.json')
    need(len(fix['stopped'])==len(fix['new_pids'])==(1 if case in LEADERS else 3),'wrong victims')
    for dead,pid in zip(fix['stopped'],fix['new_pids'],strict=True):
        need(any(x['pid']==dead['pid'] and x['name']==dead['node'] and x['exit_code']==dead['exit']!=0
                 for x in processes),'no termination')
        need(any(x['pid']==pid and x['name']==dead['node']+'-restored' for x in processes),'no restart')
    rid=4 if case in ('CF6','L3') else 2
    if case in LEADERS:
        death=load(run/'leader-death.json')
        need(death in rows and death['phase']==LEADERS[case] and death['round']==rid
             and death['node']==fix['stopped'][0]['node'] and fix['stopped'][0]['exit']==86,'leader boundary')
        need(any(x['node']!=death['node'] and x['term']>death['term'] and x['ns']>=death['ns']
                 for x in elections),'no independent successor')
        stamp=death['ns']
    else:
        x,=[x for x in rows if x['phase']=='minority']
        need(len(set(x['acks']))==2 and x['round']==rid and x['commit']<x['index']
             and fix['observed']<=x['ns']<=fix['restart']<=one(ev,'RAFT_AUTHORIZATION_CONFIRMED',rid)['ns'],'minority')
        stamp=fix['observed']
    return dict(replacement=fix,elections=elections,intervention_ns=stamp,peer_events=rows)


def verify(case,ev,d,run,raw,record,chain,processes):
    result={}
    crash_case=case in CONTROL+['C14','D8']
    need(len(take(ev,'CRASH_INJECTION_ARMED'))==int(crash_case),'unexpected process death')
    if crash_case:
        result.update(crash(case,ev,d,run,raw,record))
    if case in ['D1','D2','D3']:
        result.update(parallel(case,ev))
    if case in ['CF5','lost']:
        lost=one(ev,'DURABLE_REPLY_DROPPED',2)
        eof=one(ev,'RECEIPT_EOF',2)
        ack=target(ev,'RECEIPT_RECONCILED')
        need(lost['identity']==eof['identity']==ack['contribution_id'] and lost['digest']==eof['digest']==ack['digest']
             and lost['ns']<=eof['ns']<=ack['ns'],'lost durable reply or subsequent reconciliation unverified')
    if case in ['D4','D5','D6','D9','D10','D11','D12','CF5','C14']:
        result.update(duplicate(case,ev))
    if case in GROUP:
        result.update(leadership(case,ev,run,chain,processes))
    expected={'C4':[2],'C5':[2],'CF3':[2],'L3':[2,4],'CF6':[2,4]}.get(case,[])
    failures=take(ev,'DIRECT_FAILURE')
    need(sorted(x['logical'] for x in failures)==expected and all(x['error']=='ConnectionRefusedError'
         for x in failures),'unexpected direct failure')
    if case in ('CF3','L3','CF6'):
        for rid in expected:
            hit=target(ev,'CONTRIBUTION_COLLECTED',rid)
            need(hit['route']=='forwarded' and hit['token']==one(ev,'DIRECT_FAILURE',rid)['token']
                 and hit['ns']<=result['intervention_ns'],'missing combined exposure')
    return result
