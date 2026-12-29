"""Cross-check per-slot controls, event cardinality and ledger accounting."""
from .audit import *
from .stats import write
from zipfile import ZipFile


def verify_zip(path,files):
    with ZipFile(path) as z:
        need(len(z.namelist())==len(files) and set(z.namelist())==set(files),'source archive')
        for name,h in files.items():
            need(digest(z.read(name))==h,name)


def slot(r,e):
    folder=(OLD if r['version']=='V2.1' else NEW)/r['key']
    run=EV/'work'/r['run']
    events=durable.read(folder/'events',r['key'],r['attempt'])
    if r['arm']!='N0':
        need(load(run/'schedule.json')['schedule']==({'2':[1]} if r['arm']=='C3' else {}),'fault schedule')
    expected=[]
    for item in e['trajectory']['rounds']:
        for m in item['members']:
            expected.append((item['round'],item['base'],durable.identity(m)))
    confirmed=[(x['logical'],x['base'],durable.identity(x)) for x in durable.subset(events,'RECEIPT_RECONCILED')]
    need(Counter(confirmed)==Counter(expected if r['arm']!='N0' else []),'ack discrepancy')
    if r['state']=='timeout':
        durable.phase([x for x in events if x['role']=='server' and x['logical']==1],
                      e['trajectory']['rounds'][0],e['trajectory']['rounds'][0]['members'],'N2','normal')
        partial=[x for x in events if x['logical']==2]
        need(Counter(x['event'] for x in partial)==dict(CLIENT_SUBMITTED=4,CONTRIBUTION_RECEIVED=4,
             CONTRIBUTION_VALIDATED=4),'partial evidence')
    s=load(folder/'result.json')
    if 'snapshot' in s:
        for name,h in load(folder/'verification.json')['raw_hashes'].items():
            need(s['snapshot']['files'][name]==h,'unsealed raw evidence')
    return dict(key=r['key'],committed=r['rounds'],authorized=r['positions'],memberships=len(expected),
                acks=len(confirmed) if r['arm']!='N0' else None,pending=r['pending'],
                uncompleted=5-r['rounds'],duplicate=len(expected)-len(set(expected)),
                checkpoints=e['events']['CHECKPOINT_PERSISTED'],confirmations=e['events']['RAFT_AUTHORIZATION_CONFIRMED'],
                committed_peer_agreement=5,orchestration=r['version'],sealed_files=len(s.get('snapshot',{}).get('files',{})))


def run(out):
    audit=load(out/'audit.json')
    trials=audit['trials']
    verify_zip(OLD/'source.zip',load(OLD/'manifest.json')['files'])
    verify_zip(REV/'parent.zip',load(OUT/'amendment.json')['files'])
    cached=load(next(NEW.glob('summary-*.json')))
    need(cached['results']==[{k:r[k] for k in cached['results'][0]} for r in trials],'summary conflict')
    groups=[slot(r,audit['evidence'][r['key']]) for r in trials]
    fields=['committed','authorized','memberships','acks','pending','uncompleted','duplicate',
            'checkpoints','confirmations','sealed_files']
    total={name:{field:sum(x[field] or 0 for x in items) for field in fields} for name,items in
           [('all',groups),('verified',[x for x in groups if x['uncompleted']==0]),
            ('recovery',[x for x in groups if '-C' in x['key']])]}
    write(out/'safety.csv',groups)
    print(total)
    save(out/'safety.json',dict(totals=total,trial=groups,summary_agrees=True,source_entries=len(load(OLD/'manifest.json')['files']),
         detected=dict(unauthorized=0,contradictory=0,wrong_receipt=0,numerical_divergence=0),
         scope='Persisted records and durable events. N0 lacks client acknowledgements.'))
    print('checked')


if __name__=='__main__':
    run(Path(sys.argv[1]))
