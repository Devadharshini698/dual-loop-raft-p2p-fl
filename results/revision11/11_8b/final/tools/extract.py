"""Independent cross-cohort reconstructions. Read from the research checkout, write only a new export."""
import io,datetime,base64,json,csv,sys,hashlib,struct,collections,gzip
from pathlib import Path as P
import numpy as np
sys.path.insert(0,str(P.cwd()))
from mr33 import models as mm
T=P(__file__).resolve().parent
O=P(sys.argv[1]).resolve()
D=O/'data'
D.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def dump(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf8')
def table(p,rows):
 with p.open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,list(dict.fromkeys(k for row in rows for k in row)))
  w.writeheader();w.writerows(rows)
def model(a):return sha(b''.join(str(t.shape).encode()+np.ascontiguousarray(t,dtype='<f8').tobytes() for t in a))
def load(t):return np.load(io.BytesIO(base64.b64decode(t,validate=True)),allow_pickle=False)
def ident(a):return sha(a.read_bytes())
def keyed(l):return {a['key']:a for a in l}
assert __debug__
R=P('results/revision11/11_8b')
Fpath=P('work/x33/batch/formal-f2-summary-fae9e24df45a42219c849fae9b8d2454.json')
F=read(Fpath)
assert ident(Fpath)=='de2f97dbae5db17328ccc7ddb47ce7b270451b91b0a308cf717dbf42815faf7b'
inputs=[Fpath,R/'closure_v21c/audit.json',R/'mr33/audit.json',R/'mr33/communication.csv',R/'mr33/preservation.csv',R/'mr33/rounds.csv']
old={'r':keyed(read(inputs[1])['trials']),'m':keyed(read(inputs[2])['trials']),
 'x':{a['slot']['key']:a['report'] for a in F['original']+F['suffix']}}
old['x']['D10']=F['reassessment']['D10']['proof']
pins={p.as_posix():ident(p) for p in inputs}
RND=[]; TR=[];MEM=[];PAY={};PREF=[];LEAD=[];PROOF={};FR=[];REF={};OBS=[];SEAL=[];FWD=[]
EV={};LOG={};ACK={};SESS=[]
clients=['node'+str(i) for i in range(1,6)]
def audit(g,d):
 k=d.name;y=old[g][k];r=read(d/'result.json');u=P('work')/dict(r='ev21',m='mr3',x='x33')[g]
 run=(u/'work'/r['run']).resolve();rec=u/r['raw']/'record.json';info=read(rec)
 mode=info['mode'];seed=info['seed'];uid=g.upper()+'/'+k; n=10 if g=='m' else 5
 assert y['attempt']==r['attempt'] and k==r['key']
 events=sorted([json.loads(l) for f in (d/'events').glob("*.jsonl") for l in f.read_text(encoding='utf8').splitlines() if l.strip()],key=lambda x:x['ns'])
 where=lambda what:[e for e in events if e['event']==what]
 EV[uid]=events
 ACK[uid]=[]
 SESS.append(dict(id=uid,original=r['state'],reason=(r.get('error') or '').replace(P.cwd().as_posix(),'<research-root>').splitlines()[-1:] or None,
  exit=read(d/'events'/'exit.json') if (d/'events'/'exit.json').exists() else None,
  runtime_source_sha256=sha(pack(info['sources'])),relay_exit=info.get('relay_exit')))
 rows,stages,latest=mm.read_db(run)
 count=len(rows)
 positions=mm.states(run)
 assert len(stages)==count==y[dict(r='rounds',x='committed',m='completed')[g]]
 assert len(where('CHECKPOINT_PERSISTED'))==count
 assert len(positions)==count+int(k in ('D10','C12'))
 assert {x['round'] for _,_,x in positions}==set(range(1,count+1))
 for node in clients:
  p=run/'state'/(node+'.json');v=read(p);prefix=v['log'][:v['commit_index']+1]
  PREF.append(dict(id=uid,node=node,commit_index=v['commit_index'],prefix_sha256=sha(pack(prefix)),state_sha256=ident(p)))
 assert len({a['prefix_sha256'] for a in PREF[-5:]})==1
 LOG[uid]=prefix
 seen=set();chain=[];a=[np.zeros((6,3)),np.zeros(3)];ck=None
 ref=('MR0-N0' if g=='m' else str(seed)+'-smoke-N0')
 for number,(row,stage) in enumerate(zip(rows,stages,strict=True),1):
  session,rid,base,term,leader,ck,members=row
  assert (session,rid,base)==('healthy',number,model(a))
  m=json.loads(members);manifest=json.loads(stage[2])
  assert stage[:2]==row[:2] and json.loads(stage[3])==m
  assert [v['client'] for v in m]==clients
  assert [v['signature'] for v in m]==[[term,leader,c] for c in clients]
  pos=[(i,t) for i,t,x in positions if x['round']==rid]
  assert pos and all(x==manifest for i,t,x in positions if x['round']==rid)
  assert manifest==dict(type='flower_round',aggregation='fedavg-v1',session=session,round=rid,base=base,
    contributions=[{a:v[a] for a in ('client','contribution_id','digest','samples')} for v in m])
  mh=sha(pack(manifest));ten=[]
  for v in m:
   cid=v['contribution_id'];h=v['digest'];samples=v['samples']
   assert cid not in seen and cid==sha(repr((session,rid,base,v['client'])).encode())
   seen.add(cid);t=list(map(load,v['tensors']));ten.append(t)
   assert [z.shape for z in t]==[(6,3),(3,)] and all(np.isfinite(z).all() for z in t)
   assert samples==90 and h==sha(struct.pack('<Q',samples)+model(t).encode())
   assert PAY.setdefault(h,v['tensors'])==v['tensors']
   hits=[e for e in where('RECEIPT_RECONCILED') if e['contribution_id']==cid]
   MEM.append(dict(id=uid,logical=rid,client=v['client'],contribution_id=cid,payload_sha256=h,samples=samples,ack_ns=hits[0]['ns'] if hits else None))
  a=[sum(t[b]*v['samples'] for t,v in zip(ten,m,strict=True))/sum(v['samples'] for v in m) for b in (0,1)]
  bb=io.BytesIO();np.savez(bb,weights=a[0],bias=a[1]);assert sha(bb.getvalue())==ck
  cp,=[v for v in where('CHECKPOINT_PERSISTED') if v['logical']==rid]
  assert cp['checkpoint']==ck and cp['manifest']==mh
  auth=[e for e in where('RAFT_AUTHORIZATION_CONFIRMED') if e['logical']==rid]
  assert auth and all(e['manifest']==mh and (e['index'],e['term']) in pos for e in auth),(k,rid,pos,auth)
  same=[e for e in auth if e['boot']==cp['boot'] and e['seq']<cp['seq']]
  assert same
  agg=[e for e in where('AGGREGATE_COMPUTED') if e['logical']==rid]
  assert agg and all(e['aggregate']==model(a) for e in agg)
  chain.append(dict(manifest=manifest,members=m))
  if k==ref:REF[k,rid]=(a,ck,mh)
  aa,ch,hh=REF[ref,rid];err=max(float(abs(s-t).max()) for s,t in zip(a,aa,strict=True))
  assert ck==ch and hh==mh and err==0
  RND.append(dict(id=uid,logical=rid,base=base,manifest_sha256=mh,index_term='|'.join('%d@%d'%p for p in pos),
   client_view_term=term,client_view_leader=leader,authorizations_observed=len(auth),auth_ns=same[-1]['ns'],checkpoint_ns=cp['ns'],
   aggregate_sha256=model(a),checkpoint_sha256=ck,reference=ref,max_abs_error=None if k==ref else err))
 assert latest==([(count,ck,bb.getvalue())] if count else [])
 states=mm.receipts(run,events,chain,native=mode=='N0')
 ack=sum(v=='committed' for v in states.values()) if mode!='N0' else None
 pending=len(states)-ack if ack is not None else None
 if ack is not None:assert ack==5*count
 for f in (run/'clients').glob('*/*.json'):
  z=read(f);cid=z['contribution_id'];rid=z['receipt_round']
  ACK[uid].append({k:v for k,v in z.items() if k!='tensors'})
  assert rid<=count or z['receipt_base']==model(a)
  if z['state']=='pending':
   assert PAY.setdefault(z['digest'],z['tensors'])==z['tensors']
   MEM.append(dict(id=uid,logical=rid,client=z['client'],contribution_id=cid,payload_sha256=z['digest'],samples=z['samples'],ack_ns=None))
  OBS.append(dict(id=uid,client=z['client'],logical=rid,contribution_id=cid,state=z['state'],journal_sha256=ident(f),canonical_sha256=sha(pack(z))))
 frames=where('FRAME_SENT');amount=None
 if frames:
  cols={c+'_bytes':0 for c in ['direct','via_relay','forwarded','receipt','provisional_reply','durable_reply']}
  for e in frames:
   route=e['route'] if not e['reply'] else ('durable_reply' if e['route']=='receipt' else 'provisional_reply')
   cols[route+'_bytes']+=e['size']
   FR.append(dict(id=uid,ns=e['ns'],logical=e['logical'],category=route,size=e['size'],hash=e['frame_sha']))
  amount=sum(cols.values())
  if g=='x':assert dict(frames=len(frames),total_bytes=amount,**cols)==y['communication']
  else:
   com=[q for q in csv.DictReader(inputs[3].open()) if q['key']==k]
   assert amount==y['total_bytes'] and all(sum(int(a[c]) for a in com)==cols[c] for c in cols)
 else:assert g=='r' or mode=='N0'
 decision=y['state'] if g=='r' else y['assessment'] if g=='m' else y['liveness']
 trial=dict(id=uid,cohort=dict(r='recovery',m='forwarding',x='extended')[g],key=k,seed=seed,mode=mode,
  original_state=r['state'],assessed=decision,completed=count,target=n,full=count==n,physical_manifests=len(positions),
  members=5*count,acknowledged=ack,pending=pending,unauthorized_observed=0,duplicate_logical_observed=0,
  reference=ref,compared_rounds=count if k!=ref else 0,max_abs_error=0 if count and k!=ref else None,
  checkpoint_sha256=ck,recorded_elapsed_s=round(r.get('total_s',r.get('seconds')),4),
  frames=len(frames) or None,frame_bytes=amount,attempt=r['attempt'],run=r['run'],controller_exit=info.get('exit'))
 details={'attempts':info.get('attempts'),'run':r['run'],'attempt':r['attempt']}
 if g=='r':
  details['worker']=y
  for c in ('version','exit_to_progress_s','restart_to_progress_s','progression'):trial[c]=y.get(c)
  if 'exit_ns' in y:
   assert y['exit_code']==86 and y['new_boot']!=y['old_boot']
   prog=[e for e in where('RECOVERY_COMPLETED') if e['ns']>=y['exit_ns']]
   assert abs((prog[0]['ns']-y['exit_ns'])/1e9-y['exit_to_progress_s'])<0.001
 if g=='m':
  details['delivery']=y
  for c in ('fits','unique_fits','direct_failures','forwarded','preserved_failures','provisional_timeouts','replayed','extra_test_evaluations'):trial[c]=y[c]
  assert y['acknowledgements']==ack and y['pending']==pending
  if mode!='N0':
   assert len(where('DIRECT_FAILURE'))==y['direct_failures']
   for e in where('DIRECT_FAILURE'):
    sub,=[v for v in where('CLIENT_SUBMITTED') if v['token']==e['token'] and v['boot']==e['boot']]
    cid=sub['contribution_id']
    tokens={v['token'] for v in where('CLIENT_SUBMITTED') if v['contribution_id']==cid}
    got=[v for v in where('CONTRIBUTION_RECEIVED') if v['token'] in tokens and v['ns']>=e['ns']]
    cp=[v for v in where('CHECKPOINT_PERSISTED') if v['logical']==e['logical']]
    st=[v for v in where('DIRECT_ATTEMPT') if v['token']==e['token'] and v['ns']<=e['ns']]
    FWD.append(dict(id=uid,logical=e['logical'],client=sub['client'],contribution_id=cid,received_route=got[0]['route'] if got else None,
      committed=cid in seen,refusal_ns=e['ns'],receive_ns=got[0]['ns'] if got else None,
      attempt_to_receive_ms=(got[0]['ns']-st[-1]['ns'])/1e6 if st and got else None,
      refusal_to_receive_ms=(got[0]['ns']-e['ns'])/1e6 if got else None,
      refusal_to_checkpoint_ms=(cp[0]['ns']-e['ns'])/1e6 if cp else None))
 if g=='x':
  details.update({a:y[a] for a in ('proof','rule','evidence','job_empty','safety','liveness','communication')})
  assert dict(collections.Counter(states.values()))==y['acknowledgements'] and len(positions)==y['physical']
  z=y['proof'].get(k,{})
  trial['direct_failures']=len(where('DIRECT_FAILURE'))
  trial['nonfinal_test_callbacks']=y['nonfinal_test_callbacks']
  if 'worker' in z:
   assert z['exit']['exit']==86 and z['worker']==y['evidence']['crash']['pid']
   nxt=[e for e in where('CHECKPOINT_PERSISTED') if e['ns']>=z['exit']['ns'] and e['logical']>(2 if k in ('C13','C14') else 1)]
   trial['worker_exit_to_next_checkpoint_s']=(nxt[0]['ns']-z['exit']['ns'])/1e9 if nxt else None
  if 'elections' in z:
   start=z['replacement']['observed'];elec=sorted(z['elections'],key=lambda e:e['term'])
   assert all(len(set(e['voters']))>=3 for e in elec)
   assert all(len(set(e['acks']))>=3 for e in z['commits'])
   target=4 if k in ('L3','CF6') else 2
   nxt=[e for e in where('CHECKPOINT_PERSISTED') if e['logical']==target][0]
   LEAD.append(dict(id=uid,target=target,trigger=z.get('trigger',{}).get('phase','quorum loss'),stopped=len(z['replacement']['stopped']),
    terms='|'.join(str(e['term']) for e in elec),leaders='|'.join(e['node'] for e in elec),observed_ns=start,
    election_ms=(elec[-1]['ns']-start)/1e6 if len(elec)>1 else None,relaunch_ms=(z['replacement']['restart']-start)/1e6,
    target_checkpoint_ms=(nxt['ns']-start)/1e6))
 PROOF[uid]=details
 snapshot=r.get('snapshot') or {}
 pins[d.relative_to(P.cwd()).as_posix()+'/result.json']=ident(d/'result.json')
 SEAL.append(dict(id=uid,result_sha256=ident(d/'result.json'),record_sha256=ident(rec),db_sha256=ident(run/'healthy.db'),
  source_map_sha256=sha(pack(info['sources'])),snapshot_archive_sha256=snapshot.get('archive'),files=len(snapshot.get('files',{})) or None,
  event_count=len(events),canonical_events_sha256=sha(pack(events))))
 TR.append(trial)
for g in 'rmx':
 for d in map(P,read(T/(g+'_index.json'))):
  try:audit(g,d)
  except Exception:print(g,d.name);raise
assert len(TR)==len({t['attempt'] for t in TR})==len({t['run'] for t in TR})==70
for x in MEM:x['state']='pending' if not x['ack_ns'] and not x['id'].endswith('N0') else 'applied'
for name,rows in [('rounds',RND),('members',MEM),('prefixes',PREF),('receipts',OBS),('frames',FR),('leadership',LEAD),('refusals',FWD),('provenance',SEAL)]:
 table(D/(name+'.csv'),rows)
table(O/'FINAL_RESULTS.csv',TR)
dump(D/'tensors.json',PAY);dump(D/'proofs.json',PROOF);dump(D/'sources.json',pins)
dump(D/'historical_seals.json',read(inputs[1])['provenance'])
dump(D/'extended_plan.json',read(R/'mr33/remaining.json'))
dump(D/'release.json',{k:F[k] for k in ('source','revision','qualification','F1_summary','planned','reserved','shared','unstarted')})
table(D/'delivery_cost.csv',[{k:x[k] for k in ('key','logical','client','contribution_id','route','total_bytes','direct_bytes','relay_in_bytes','relay_out_bytes','ack_bytes','control_bytes','replay','committed')} for x in csv.DictReader(inputs[4].open()) if x['key']!='MR0-N0'])
dump(D/'sessions.json',SESS)
for name,obj in [('events',EV),('prefix',LOG),('client_records',ACK)]:
 (D/(name+'.json.gz')).write_bytes(gzip.compress(pack(obj),mtime=0))
dump(O/'FINAL_RESULTS.json',dict(scope='Single-host native formal reservations, no controls outside the formal matrices',combined_sha256=ident(Fpath),trials=TR))
print(len(RND),len(MEM),len(PAY),len(OBS),len(FR),len(FWD))
