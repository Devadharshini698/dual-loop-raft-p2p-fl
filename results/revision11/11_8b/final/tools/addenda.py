from pathlib import Path as P
import csv,json,hashlib,sys,statistics as st,math,re,gzip,io
sys.path.insert(0,str(P.cwd()))
from mr33 import models as m
O=P(sys.argv[1])
D=O/'data';T=O/'tables';T.mkdir(exist_ok=True)
def read(f):return json.loads(f.read_bytes())
def data(t):return list(csv.DictReader((D/(t+'.csv')).open(encoding='utf8')))
def dump(n,seq):
 with (T/(n+'.csv')).open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,list(seq[0]));w.writeheader();w.writerows(seq)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
b=P('work/x33/batch');src=b/'formal-f2-summary-fae9e24df45a42219c849fae9b8d2454.json'
assert sha(src)==read(O/'FINAL_RESULTS.json')['combined_sha256']
full=read(src)
def redact(x):
 if isinstance(x,dict):return {k:redact(v) for k,v in x.items()}
 if isinstance(x,list):return [redact(v) for v in x]
 if isinstance(x,str):return x.replace(str(P.cwd()),'<research-root>').replace(P.cwd().as_posix(),'<research-root>')
 return x
san=redact(full)
assert 'Users' not in str(san)
(D/'combined_redacted.json.gz').write_bytes(gzip.compress(json.dumps(san,sort_keys=True).encode(),mtime=0))
tr=read(O/'FINAL_RESULTS.json')['trials']
d={q['key']:q for q in tr}
rounds=data('rounds')
dev=b/'development/smoke/result.json'
control=m.reconstruct((P('work/x33/work')/read(dev)['run']).resolve())
assert len(control)==5
for v in rounds:
 if v['id'].startswith('X/') or (v['id']=='M/MR0-N0' and int(v['logical'])<=5):
  z=control[int(v['logical'])-1]
  assert z['checkpoint']==v['checkpoint_sha256'] and z['aggregate']==v['aggregate_sha256']
  assert hashlib.sha256(json.dumps(z['manifest'],separators=(',',':'),sort_keys=True).encode()).hexdigest()==v['manifest_sha256']
(D/'control_crosscheck.json').write_text(json.dumps(dict(development_only=read(dev)['run'],result_sha256=sha(dev),
  checkpoints=[x['checkpoint'] for x in control],excluded_from_formal_totals=True),indent=2))
rec=[]
for a in ['N0','N2','C3','C9','C10','Crash subset','Entire cohort']:
 sel=[q for q in tr[:25] if (q['key'].split('-')[1]=='smoke' and q['mode']==a) or a in q['key'].split('-')[1:2] or a=='Entire cohort' or (a=='Crash subset' and q['exit_to_progress_s'] is not None)]
 n=len(sel);y=sum(q['full'] for q in sel);z=1.959963984540054;p=y/n
 half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n);mid=(p+z*z/(2*n))/(1+z*z/n)
 out=dict(arm=a,n=n,completed=y,timeouts=n-y,rounds=sum(q['completed'] for q in sel),wilson_low_pct=round(100*(mid-half),2),wilson_high_pct=round(100*(mid+half),2))
 for c in ['recorded_elapsed_s','exit_to_progress_s','restart_to_progress_s']:
  arr=[q[c] for q in sel if q[c]!=None]
  out[c+'_n']=len(arr)
  for f in [min,st.median,max,st.mean,st.stdev]:out[c+'_'+f.__name__]=round(f(arr),4) if arr else None
 rec.append(out)
dump('01_recovery',rec)
pairs=[]
for i,title in enumerate(['Healthy','One refusal','Alternating','Consecutive','Rotating','Two simultaneous','Both unavailable','Restoration'],1):
 pre=f'MR{i}-';a=d[pre+'N1'];bb=d[pre+'N2'];delta=bb['completed']-a['completed']
 pairs.append(dict(schedule=pre[:-1],condition=title,N1_rounds=a['completed'],N2_rounds=bb['completed'],delta_rounds=delta,N1_s=a['recorded_elapsed_s'],N2_s=bb['recorded_elapsed_s'],N1_bytes=a['frame_bytes'],N2_bytes=bb['frame_bytes'],delta_bytes=bb['frame_bytes']-a['frame_bytes'],N1_refusals=a['direct_failures'],N2_refusals=bb['direct_failures'],N2_recovered=bb['forwarded'],N1_pending=a['pending'],N2_pending=bb['pending']))
dump('02_forwarding',pairs)
fr=data('frames');tot=[]
for g,q in [('M-N1',[v for v in tr[25:42] if v['mode']=='N1']),('M-N2',[v for v in tr[25:42] if v['mode']=='N2']),('X',tr[42:])]:
 ff=[x for x in fr if x['id'] in [v['id'] for v in q]]
 z={x:sum(int(p['size']) for p in ff if p['category']==x) for x in sorted(set(p['category'] for p in fr))}
 n=sum(v['completed'] for v in q);bts=sum(z.values())
 assert bts==sum(v['frame_bytes'] for v in q)
 tot.append(dict(group=g,n=len(q),completed_rounds=n,frames=len(ff),**z,total_bytes=bts,bytes_per_completed_round=round(bts/n,2)))
dump('03_communication',tot)
dump('04_leadership',data('leadership'))
ev=json.loads(gzip.decompress((D/'events.json.gz').read_bytes()))
xproof=read(D/'proofs.json')
rows=[]
for item in read(D/'extended_plan.json'):
 k=item['key'];q=d[k];evs=ev[q['id']];v=xproof[q['id']]
 row=dict(key=k,alias='+'.join(item['also']),boundary=item['question'],protocol_requirement=item['required'],initial=q['original_state'],audit=q['assessed'],
          rounds=q['completed'],positions=q['physical_manifests'],memberships=q['members'],acks=q['acknowledged'],pending=q['pending'],
          send_bytes=q['frame_bytes'],worker_exit_to_new_checkpoint_s=q.get('worker_exit_to_next_checkpoint_s'),
          worker_exit_code=v['evidence'].get('observed_exit',{}).get('exit'),
          direct_refusals=q['direct_failures'],rejection='|'.join(e['reason'] for e in evs if e['event']=='D_REJECTED'),
          duplicate_logical_applications=q['duplicate_logical_observed'],unauthorized=q['unauthorized_observed'])
 rows.append(row)
dump('05_extended_controls',rows)
dup=[]
for k in ('D1','D2','D3','D4','D5','D6','C14','D8','D9','D10','D11','D12','CF5'):
 p=xproof['X/'+k];q=p['proof'].get('D7' if k=='C14' else k,{})
 es=ev['X/'+k]
 dup.append(dict(case=k,logical=2,evidence='D7' if k=='C14' else k,send_skew_ms=p['evidence'].get('send_skew_ms'),arrival_skew_ms=p['evidence'].get('arrival_skew_ms'),wire_round=q.get('wire_round'),frame_bytes=q.get('size'),reason=q.get('reason',q.get('rejection')),checkpoint_events=sum(e['logical']==2 and e['event']=='CHECKPOINT_PERSISTED' for e in es),authorized_members=5,receipt_events=sum(e['event']=='RECEIPT_RECONCILED' and e['logical']==2 for e in es)))
dump('06_replay',dup)
cf=[]
for n,cases in enumerate([[str(i)+'-C3-N2' for i in range(42,47)],['C4'],['CF3'],[str(i)+'-C9-N2' for i in range(42,47)],['CF5'],['CF6']],1):
 qs=[d[key] for key in cases]
 cf.append(dict(control='CF'+str(n),trial_links=' '.join(q['id'] for q in qs),n=len(qs),full=sum(q['full'] for q in qs),completed_rounds=sum(q['completed'] for q in qs),target=sum(q['target'] for q in qs),acks=sum(q['acknowledged'] for q in qs),pending=sum(q['pending'] for q in qs)))
dump('07_combined',cf)
print(tot)
print('event check',[(p['case'],p['receipt_events']) for p in dup])
print('control',read(dev)['run'])
print('R/M/X events',[sum(len(ev[q['id']]) for q in a) for a in (tr[:25],tr[25:42],tr[42:])])
print('cohorts',[(q['arm'],q['completed'],q['n']) for q in rec])
