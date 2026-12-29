"""Independent immutable SQLite and prefix audit, without transport verifier."""
from mr3a.batch import DATA, ROOT, load
from mr3a.verify import read
import hashlib, sqlite3, io, base64, struct, json
import numpy as np

h=lambda b:hashlib.sha256(b).hexdigest()
def model(arr):
 return h(b''.join(str(a.shape).encode()+np.ascontiguousarray(a,dtype='<f8').tobytes() for a in arr))

def reconstruct(k,n,baseline):
 d=DATA/'formal'/k
 r=load(d/'result.json')
 run=ROOT/'work'/r['run']
 assert (run/'healthy.db-wal').stat().st_size==0
 db=sqlite3.connect((run/'healthy.db').as_uri()+'?mode=ro&immutable=1',uri=True)
 states=[load(run/'state'/f'node{i}.json') for i in range(1,6)]
 logs=[s['log'][:s['commit_index']+1] for s in states]
 assert all(x==logs[0] for x in logs)
 entries=[x for t,x in logs[0] if isinstance(x,dict) and x.get('type')=='flower_round']
 rows=db.execute('select round,base,receipts,digest from completed_round order by round').fetchall()
 assert len(entries)==len(rows)==n
 arrays=[np.zeros((6,3)),np.zeros(3)]
 seen=set()
 for j,(rid,base,receipts,ck) in enumerate(rows):
  assert rid==j+1 and base==model(arrays)
  members=json.loads(receipts)
  assert entries[j]['base']==base and entries[j]['round']==rid and entries[j]['aggregation']=='fedavg-v1'
  assert [x['client'] for x in members]==['node'+str(i) for i in range(1,6)]
  values=[]
  for x,y in zip(members,entries[j]['contributions'],strict=True):
   assert all(x[f]==y[f] for f in ('contribution_id','client','digest','samples'))
   cid=h(repr(('healthy',rid,base,x['client'])).encode())
   assert cid==x['contribution_id'] and cid not in seen and x['samples']==90
   seen.add(cid)
   val=[np.load(io.BytesIO(base64.b64decode(v)),allow_pickle=False) for v in x['tensors']]
   assert h(struct.pack('<Q',90)+model(val).encode())==x['digest']
   values.append(val)
  arrays=[sum(x[q]*90 for x in values)/450 for q in range(2)]
  buf=io.BytesIO();np.savez(buf,weights=arrays[0],bias=arrays[1])
  assert h(buf.getvalue())==ck
  if k=='MR0-N0':baseline.append((entries[j],ck))
  else:assert baseline[j]==(entries[j],ck)
 assert db.execute('select round,digest,payload from checkpoint').fetchall()==[(n,ck,buf.getvalue())]
 assert db.execute('pragma integrity_check').fetchone()==('ok',)
 assert db.execute('select count(*) from staged_round').fetchone()==(n,)
 db.close()
 return dict(key=k,completed=n,positions=len(entries),unique=len(seen),checkpoint=ck,
             chain=[c for m,c in baseline],committed=entries)


def independent():
 if not __debug__:
  raise RuntimeError('Assertions required')
 baseline=[]
 ref=reconstruct('MR0-N0',10,baseline)
 result=reconstruct('MR3-N2',10,baseline)
 d=DATA/'formal'/'MR3-N2'
 r=load(d/'result.json')
 run=ROOT/'work'/r['run']
 events=read(d/'events',r['key'],r['attempt'])
 acks=[e for e in events if e['event']=='RECEIPT_RECONCILED']
 assert len(acks)==len(list((run/'clients').glob('*/*.json')))==50
 for entry in result['committed']:
  for row in entry['contributions']:
   c=load(run/'clients'/row['client']/f"{entry['round']}.json")
   assert c['state']=='committed' and c['receipt_base']==entry['base']
   assert all(c[field]==v for field,v in row.items())
   assert sum(e['logical']==entry['round'] and all(e[field]==v for field,v in row.items()) for e in acks)==1
 result.update(reference=ref['checkpoint'],acks=len(acks))
 return result
