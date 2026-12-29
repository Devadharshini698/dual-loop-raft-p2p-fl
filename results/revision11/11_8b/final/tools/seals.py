"""Recheck the archived offline verifiers. Run from the original research root. No live launches."""
import sys,os,json,csv,hashlib,io,contextlib,datetime
from pathlib import Path
HOME=Path.cwd()
sys.path.insert(0,str(HOME))
TMP=Path(__file__).resolve().parent
R=HOME/'results/revision11/11_8b'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda p:json.loads(p.read_bytes())
def output(k,v):
    with (TMP/k).open('x',encoding='utf8') as f:json.dump(v,f,indent=2,allow_nan=False)
def norm(v):return json.loads(json.dumps(v))
def extension():
    from mr33_f2 import batch as b
    from mr33.prepare import frozen,budgets
    p=b.STORE/'formal-f2-summary-fae9e24df45a42219c849fae9b8d2454.json'
    assert sha(p)=='de2f97dbae5db17328ccc7ddb47ce7b270451b91b0a308cf717dbf42815faf7b'
    t=load(p)
    budgets()
    assert frozen()==t['source']
    o=b.h.identity(t['qualification'],t['revision'])
    assert t['original']==o['formal'] and t['F1_summary']==sha(b.h.SUMMARY)
    assert t['development_review']==o['development_review']
    assert b.h.reassess()==t['reassessment']==load(b.h.RECORD)
    b.h.prior.qualification(t['qualification'])
    rows=b.suffix(t['revision'])
    assert b.b.good(rows)==set(b.h.TAIL)
    assert len(t['suffix'])==len(rows)==11 and t['reserved']==t['planned']==28 and t['unstarted']==[]
    assert t['shared']=={'C14':'D7'}
    for slot,rec in zip(rows,t['suffix'],strict=True):
        d=b.FOLDER/slot['key']
        assert rec==dict(slot=slot,report=load(d/'verified.json'),error=load(d/'result.json').get('error'))
    print('F1, D10, F2, gate histories, historical seals and suffix independently replayed')
    output('x_index.json',[str((b.FOLDER if i>=17 else b.first.FOLDER)/r['slot']['key']) for i,r in enumerate(t['original']+t['suffix'])])
def multiround():
    from mr33 import audit as a
    hist=a.history()
    ref=None
    computed=[]
    for i,(d,r,v) in enumerate(hist):
        report,state=a.validate(d,r,v,hist[0][2] if i else None)
        chain,t,rounds,items,traffic=a.trial(d,r,report,state,ref)
        if not i:ref=chain
        assert norm(t)==load(R/'mr33/audit.json')['trials'][i],r['key']
        computed.append((d,t,rounds,items,traffic))
        print(r['key'],state,t['completed'])
    for name,i in [('trials',1),('rounds',2),('preservation',3),('communication',4)]:
        seq=[x[1] for x in computed] if i==1 else [item for x in computed for item in x[i]]
        f=io.StringIO()
        writer=csv.DictWriter(f,list(dict.fromkeys(k for r in seq for k in r)))
        writer.writeheader()
        writer.writerows(seq)
        assert list(csv.DictReader(io.StringIO(f.getvalue())))==list(csv.DictReader((R/f'mr33/{name}.csv').read_text().splitlines())),name
    output('m_index.json',[str(x[0]) for x in computed])
def recovery():
    from cohort_closure import audit as a
    rows,prov,excluded=a.reconstruct()
    prior=load(R/'closure_v21c/audit.json')
    assert {r['attempt'] for r in excluded}==set(prior['excluded'])
    assert all(prior['provenance'][k]==prov[k] for k in prior['provenance'])
    print('first 7, continuation 18, excluded diagnostics/development',len(excluded))
    import uuid
    with contextlib.nullcontext(TMP/('scratch-'+uuid.uuid4().hex[:8])) as td:
        td.mkdir()
        work=Path(td)
        os.chdir(work)
        for i,r in enumerate(rows):
            a.copy_trial(r,work)
            if r['mode']=='N0':control=arr=None
            report,models,events,bd=a.trial(r,control,arr)
            if r['mode']=='N0':control,arr=report,models
            detail=a.details(r,report,events,bd)
            assert detail==prior['trials'][i],r['key']
            assert norm(report['trajectory'])==prior['evidence'][r['key']]['trajectory']
            print(r['key'],r['state'],detail['rounds'])
        os.chdir(HOME)
    output('r_index.json',[str((a.EV/r['journal']).parent) for r in rows])
if __name__=='__main__':
    assert __debug__
    {'x':extension,'m':multiround,'r':recovery}[sys.argv[1]]()
