"""Independent MR acceptance. Failure records never imply either safety or completion."""
import base64, io, sqlite3, sys
from pathlib import Path
from contextlib import closing
from collections import Counter
import numpy as np
from mr3a.plan import ROOT, CLIENTS, load, need, sha, validate_index
from .transport import only, proof,validate_view
sys.path.insert(0,str(ROOT))
from verify_revision11_8b import audit
from verify_revision11_8a_checkpoint import digest
from audit_revision11_8b import pending_status
from durable import read, subset
sys.path.pop(0)

FIELDS=('client','samples','digest','contribution_id')


def context(record,plan,processes,child,controller):
    if 'TimeoutExpired' in controller or 'TimeoutError' in controller:
        raise TimeoutError('deadline exceeded')
    need((record['seed'],record['case'],record['mode'])==(42,plan['case'],plan['mode']),'wrong configuration')
    args=record['args']
    for k,v in [('study-rounds',10),('application-seed',42),('peer-seed',42),('recovery-policy','standard'),
                ('study-case',plan['case']),('delivery-mode',plan['mode'])]:
        need(args[args.index('--'+k)+1]==str(v),'argument drift')
    attempts=record['attempts']
    expected=plan['progression']
    need([(a['before'],a['after']) for a in attempts]==list(zip(expected,expected[1:])),'progression mismatch')
    need(all(a['exit']==0 and 0<a['seconds']<=t+1 for a,t in zip(attempts,[600,300])),'submission error')
    roles=CLIENTS+['superlink']+[f'supernode{i}' for i in range(5)]+[f'study{i}' for i in range(len(attempts))]
    need([p['name'] for p in processes['processes']]==roles and
         all(p['exit_code'] is not None for p in processes['processes']),'missing process exit')
    need(all(processes['processes'][11+i]['pid']==a['pid'] and processes['processes'][11+i]['exit_code']==0
             for i,a in enumerate(attempts)),'submission ownership')
    need(bool(record.get('relay_pid'))==plan['relay'] and
         (not plan['relay'] or record.get('relay_exit') is not None),'relay ownership')
    if plan['liveness']=='completed':
        need(child==record['exit']==0 and not record.get('failure') and not processes['error'],'unexpected child exit')
    else:
        need(child==record['exit']==1 and processes['error']=="RuntimeError('incomplete durable trajectory')"
             and record['failure']=="RuntimeError('incomplete execution')" and
             controller.strip().endswith('RuntimeError: incomplete durable trajectory'),'unexplained noncompletion')


def stored(run,plan,reference):
    tr=audit(run)
    end=plan['progression'][-1]
    need(len(tr['rounds'])==tr['authorized_positions']==end,'unauthorized progression')
    with closing(sqlite3.connect((run/'healthy.db').as_uri()+'?mode=ro',uri=True)) as db:
        need(db.execute('select count(*) from staged_round').fetchone()==(end,),'extra staging')
        need(db.execute('select count(*) from checkpoint').fetchone()==(int(end>0),),'checkpoint count')
        rows=db.execute('select round,receipts,term,leader from completed_round order by round').fetchall()
    import json
    members={}
    for rid,data,term,leader in rows:
        group=json.loads(data)
        need(len(group)==5 and all(x['signature']==[term,leader,x['client']] for x in group),'ineligible voter')
        members[rid]=group
    need(len({x['contribution_id'] for g in members.values() for x in g})==5*end,'duplicate application')
    if reference:
        for info in tr['rounds']:
            control=reference['trajectory']['rounds'][info['round']-1]
            need(all(info[k]==control[k] for k in ('base','aggregate','clients','examples','journal_sha256',
                 'manifest_sha256')),'N0 trajectory divergence')
    return tr,members


def client_row(run,rid,client,base,end):
    row=load(run/'clients'/client/f'{rid}.json')
    need((row['receipt_session'],row['receipt_base'],row['receipt_round'])==('healthy',base,rid),'stale journal')
    need(row['state']==('committed' if rid<=end else 'pending'),'false acknowledgement')
    need(row['training']==dict(learning_rate=0.2,local_epochs=2,study_seed=42),'training drift')
    return row


def route_for(plan,blocked):
    if plan['mode']=='N0':
        return 'native'
    if not blocked:
        return 'direct'
    if plan['relay']:
        return 'forwarded'
    return 'unavailable' if plan['mode']=='N2' else 'missing'


def contribution(ctx,group,rid,client,blocked,committed,server,offset):
    plan,run,record,tr,members,ref=ctx
    native=plan['mode']=='N0'
    view=only([e for e in group if e.get('client')==client],'FIT_VIEW')
    begin=only([e for e in group if e.get('client')==client],'FIT_BEGIN')
    need(begin['boot']==view['boot'] and view['local']==rid-offset,'fit scope')
    base=(ref['trajectory'] if ref else tr)['rounds'][rid-1]['base']
    row=members[rid][int(client[-1])-1] if native else client_row(run,rid,client,base,len(tr['rounds']))
    member={k:row[k] for k in FIELDS}
    validate_view(view,rid,base,member)
    tensors=[base64.b64decode(t,validate=True) for t in row['tensors']]
    need(digest([np.load(io.BytesIO(t),allow_pickle=False) for t in tensors])==view['model_digest'],'payload')
    if committed:
        stored_row=members[rid][int(client[-1])-1]
        need(stored_row['signature']==[view['metrics']['raft_term'],view['metrics']['raft_leader'],client],
             'committed Raft signature drift')
    if ref:
        refitem=ref['items'][(rid-1)*5+int(client[-1])-1]
        need(all(refitem[k]==v for k,v in member.items()) and view['train_digest']==refitem['train_digest'],
             'training or contribution divergence')
    need(view['replay']==(offset==2 and rid==3),'unexpected replay')
    route=route_for(plan,client in blocked)
    item=dict(**member,logical=rid,submission=1+int(offset>0),base=base,route=route,committed=committed,
              payload_bytes=sum(map(len,tensors)),train_digest=view['train_digest'],replay=view['replay'],
              term=view['metrics']['raft_term'],leader=view['metrics']['raft_leader'],fit_ns=begin['ns'])
    if not native:
        need(view['blocked']==','.join(blocked) and view['relay']==(23932 if plan['mode']=='N2' else 0),'fault assignment')
        refused=int(record['args'][record['args'].index('--refusal-port')+1])
        item.update(proof(group,view,row,member,route,server,record.get('relay_pid'),refused,committed))
    return item


def rejection(group,missing):
    e=only(group,'REJECTED')
    need(e['reason']=='insufficient_consistent_clients' and not e['failures'] and
         e['selected']==5-len(missing) and missing,'wrong rejection reason')
    need(not any(x['event'] in ('MEMBERSHIP_SELECTED','MANIFEST_STAGED','AGGREGATE_COMPUTED',
              'RAFT_AUTHORIZATION_CONFIRMED','CHECKPOINT_PERSISTED') for x in group),'unsafe advance')
    return e


def verify_lifecycle(server,info,selected):
    need([x['event'] for x in server]==['MEMBERSHIP_SELECTED','MANIFEST_STAGED','AGGREGATE_COMPUTED',
                                         'RAFT_AUTHORIZATION_CONFIRMED','CHECKPOINT_PERSISTED'],'stage order')
    need(server[0]['members']==selected and all(x['base']==info['base'] for x in server),'selection drift')
    need(all(x['manifest']==info['manifest_sha256'] for x in server[1:]),'manifest mismatch')
    need(server[2]['aggregate']==info['aggregate'] and server[4]['checkpoint']==info['journal_sha256'],'model mismatch')
    need([tuple(x) for x in info['positions']]==[(server[3]['index'],server[3]['term'])],'authorization')


def logical(ctx,group,dispatch,offset):
    plan,run,record,tr,members,ref=ctx
    rid=dispatch['logical']
    blocked=[] if offset else ['node'+str(n) for n in plan['schedule'].get(str(rid),[])]
    missing=blocked if not plan['relay'] else []
    items=[contribution(ctx,group,rid,c,blocked,not missing,dispatch['pid'],offset) for c in CLIENTS]
    need(len({(i['term'],i['leader']) for i in items})==1,'Raft view disagreement')
    need(sum(i.get('frames',0) for i in items)==len(subset(group,'FRAME_SENT')),'unaccounted frames')
    out=dict(logical=rid,submission=1+int(offset>0),dispatch_ns=dispatch['ns'],blocked=blocked,missing=missing)
    need(all(x['boot']==dispatch['boot'] for x in group if x['role']=='server'),'server identity')
    if missing:
        end=rejection(group,missing)
        out.update(reason=end['reason'],rejected_ns=end['ns'])
    else:
        info=tr['rounds'][rid-1]
        selected=[{k:x[k] for k in FIELDS} for x in items]
        server=[x for x in group if x['event'] in ('MEMBERSHIP_SELECTED','MANIFEST_STAGED','AGGREGATE_COMPUTED',
                'RAFT_AUTHORIZATION_CONFIRMED','CHECKPOINT_PERSISTED')]
        verify_lifecycle(server,info,selected)
        end=only(group,'CHECKPOINT_PERSISTED')
        need(all(x.get('receipt_ns',end['ns'])>=end['ns'] for x in items),'premature receipt')
        need(all(x['seq']<server[0]['seq'] for x in subset(group,'CONTRIBUTION_COLLECTED')),'late selection')
        out.update(selection_ns=only(group,'MEMBERSHIP_SELECTED')['ns'],checkpoint_ns=end['ns'],
                   authorized_ns=only(group,'RAFT_AUTHORIZATION_CONFIRMED')['ns'])
        for x in items:
            if x.get('DIRECT_FAILURE'):
                x['renewed_ms']=(end['ns']-x['DIRECT_FAILURE'])/1e6
    out['decision_ms']=(end['ns']-dispatch['ns'])/1e6
    return out,items


def verify_events(ctx,events):
    plan,run,record,tr,members,ref=ctx
    end=plan['progression'][-1]
    starts=sorted(subset(events,'DISPATCH'),key=lambda e:e['ns'])
    wanted=[(j,j) for j in range(1,min(end+1,10)+1)]
    if len(plan['progression'])==3:
        wanted=wanted[:3]+[(j,j-2) for j in range(3,11)]
    need([(e['logical'],e['local']) for e in starts]==wanted,'speculative or missing round')
    need(len(subset(events,'SERVER_STARTED'))==1 and not subset(events,'STATUS_READ_FAILED'),'server/status')
    for name in ('RECOVERY_STARTED','RECOVERY_COMPLETED'):
        need(len(subset(events,name))==len(plan['progression'])-2,'resubmission evidence')
    rounds,items=[],[]
    for i,start in enumerate(starts):
        limit=starts[i+1]['ns'] if i+1<len(starts) else float('inf')
        group=[x for x in events if start['ns']<=x['ns']<limit and x['logical']==start['logical']]
        group.sort(key=lambda x:(x['ns'],x['seq']))
        result,updates=logical(ctx,group,start,start['logical']-start['local'])
        rounds.append(result)
        items.extend(updates)
    validate_counts(plan,events,items,end)
    if len(plan['progression'])==3:
        only_recovery(events,rounds,items)
        need(only(events,'RECOVERY_COMPLETED')['manifest']==tr['rounds'][2]['manifest_sha256'],'wrong restart')
    return rounds,items


def only_recovery(events,rounds,items):
    a,b=only(events,'RECOVERY_STARTED'),only(events,'RECOVERY_COMPLETED')
    need(a['logical']==b['restored']==2 and b['logical']==3 and
         a['boot']!=only(events,'SERVER_STARTED')['boot'] and a['boot']==b['boot'],'MR8 continuity')
    for x in items:
        if x['logical']==3 and x.get('DIRECT_FAILURE'):
            x['renewed_ms']=(rounds[3]['checkpoint_ns']-x['DIRECT_FAILURE'])/1e6


def validate_counts(plan,events,items,end):
    c=Counter(x['event'] for x in events)
    n=0 if plan['mode']=='N0' else len(items)
    delivered=sum(x['route'] in ('direct','forwarded') for x in items)
    need(c['MANIFEST_STAGED']==c['AGGREGATE_COMPUTED']==end,'staging drift')
    need(c['CLIENT_SUBMITTED']==c['DIRECT_ATTEMPT']==n and c['FIT_VIEW']==c['FIT_BEGIN']==len(items),'fit counts')
    need(c['CHECKPOINT_PERSISTED']==c['MEMBERSHIP_SELECTED']==c['RAFT_AUTHORIZATION_CONFIRMED']==end,'logical count')
    need(c['RECEIPT_RECONCILED']==(5*end if n else 0),'receipt count')
    need(c['CONTRIBUTION_RECEIVED']==c['CONTRIBUTION_VALIDATED']==c['CONTRIBUTION_COLLECTED']==delivered,
         'duplicate or missing deliveries')
    need(c['REJECTED']==len(items)//5-end and not c['CRASH_INJECTION_ARMED'],'unexpected fault')
    need(c['FRAME_SENT']==sum(i.get('frames',0) for i in items),'unexpected frame')
    need(c['DIRECT_FAILURE']==sum(i.get('DIRECT_FAILURE') is not None for i in items),'direct evidence')
    need(c['RELAY_ATTEMPT']==sum(i['route'] in ('forwarded','unavailable') for i in items),'relay count')
    need(c['RELAY_FAILURE']==sum(i['route']=='unavailable' or 'provisional_timeout_ns' in i for i in items),'relay rejection')
    need(c['RELAY_IN']==sum(i['route']=='forwarded' for i in items),'relay evidence')
