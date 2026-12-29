"""MR ledger and client outcome verification after all writers exit."""
from .verify import (ROOT, CLIENTS, load, need, validate_index, read, subset, context, stored,
                     verify_events, pending_status, only)


def reconcile(run,items,mode):
    status=pending_status(run)
    if mode=='N0':
        need(not status,'unexpected client storage')
        return []
    latest={(x['logical'],x['client']):x for x in items}
    need(len(status)==len(latest),'missing or surplus journal')
    for s in status:
        item=latest.pop((s['round'],s['node']))
        need(item['digest']==s['digest'] and s['receipt_matches']==int(item['committed'])
             and s['state']==('committed' if item['committed'] else 'pending'),'wrong durable state')
    need(not latest,'unreconciled journal')
    return status


def heldout(events,end,last):
    if end!=10:
        return None
    group=[e for e in subset(events,'EVALUATED') if e['ns']>=last and e['logical']==10 and e['split']=='test']
    need(sorted(x['client'] for x in group)==CLIENTS and all(x['count']==30 and
         0<=x['accuracy']<=1 for x in group),'held-out observations')
    return sum(x['count']*x['accuracy'] for x in group)/150


def inspect(row,plan,d,raw,run,ref):
    need((ref is None)==(plan['mode']=='N0'),'missing or invalid reference')
    rec=load(raw/'record.json')
    validate_index(ROOT,rec['sources'])
    context(rec,plan,load(run/'processes.json'),row['exit'],(raw/'controller.log').read_text(errors='replace'))
    need(rec['attempts']==load(run/'attempts.json'),'attempt log drift')
    logs=[run/'superlink.log',*(run/f'supernode{i}.log' for i in range(5)),raw/'relay.log',
          *(run/f'study{i}.log' for i in range(len(rec['attempts'])))]
    text='\n'.join(p.read_text(errors='replace') for p in logs)
    need(not any(x in text for x in ('EVIDENCE_WRITE_FAILED','FIT_FAILURE','Exit Code: 800','WinError 10038')),
         'worker failure')
    events=read(d/'events',row['key'],row['attempt'])
    lab=load(run/'lab.json')
    need(lab['recovery_policy']=='standard' and [n['node_id'] for n in lab['nodes']]==
         ['node1','node2','node3','node4','node5'],'cluster mismatch')
    tr,members=stored(run,plan,ref)
    need(len(rec['verification']['rounds'])==len(tr['rounds']),'audit disagreement')
    rounds,items=verify_events((plan,run,rec,tr,members,ref),events)
    journals=reconcile(run,items,plan['mode'])
    need(len({x.get('relay_worker') for x in items if x['route']=='forwarded'})<=1,'multiple relay workers')
    need(not (d/'events'/'exit.json').exists(),'unexpected exit 86')
    for i in items:
        if i['route']=='forwarded':
            token=i['token']
            if 'provisional_timeout_ns' in i:
                need(text.count(f"RELAY_FAILED {token} TimeoutError(")==1,'timeout console evidence')
            relay=(raw/'relay.log').read_text(errors='replace')
            need(f"RELAY_INGRESS {i['relay_worker']} {token} " in relay and
                 f"RELAY_EGRESS_ACK {i['relay_worker']} {token} " in relay,'relay process evidence missing')
    end=len(tr['rounds'])
    return dict(trajectory=tr,rounds=rounds,items=items,journals=journals,attempts=rec['attempts'],
                final_accuracy=heldout(events,end,rounds[-1].get('checkpoint_ns')),completed=end,first_incomplete=end+1 if end<10 else None,
                safety='verified retained prefix',liveness=plan['liveness'],evidence_count=len(events),
                observed_schedule=[dict(round=x['logical'],submission=x['submission'],clients=x['blocked'])
                                   for x in rounds if x['blocked']])
