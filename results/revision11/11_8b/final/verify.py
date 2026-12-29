"""Standalone offline verification of exported evidence. No training, sockets or native launches."""
from pathlib import Path
from hashlib import sha256
import csv,json,gzip,struct,base64,io
import numpy as np

O=Path(__file__).resolve().parent
D=O/'data'
if not __debug__:raise RuntimeError('Assertions must be enabled')
def sha(b):return sha256(b).hexdigest()
def packed(a):return json.dumps(a,sort_keys=True,separators=(',',':')).encode()
def data(name):
    p=D/(name+'.json')
    return json.loads(p.read_bytes() if p.exists() else gzip.decompress((D/(name+'.json.gz')).read_bytes()))
def table(name):
    with (D/(name+'.csv')).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))
def model(arr):
    return sha(b''.join(str(t.shape).encode()+np.ascontiguousarray(t,dtype='<f8').tobytes() for t in arr))
def read_members():
    out={}
    for digest,encoded in data('tensors').items():
        arrays=[np.load(io.BytesIO(base64.b64decode(t,validate=True)),allow_pickle=False) for t in encoded]
        assert [t.shape for t in arrays]==[(6,3),(3,)] and all(np.isfinite(t).all() for t in arrays)
        assert sha(struct.pack('<Q',90)+model(arrays).encode())==digest
        out[digest]=arrays
    return out

def verify_trial(row):
    key=row['id']; n=row['completed']; active=row['mode']!='N0'
    raw=events[key]; chain=logs[key]; ev=lambda what:[x for x in raw if x['event']==what]
    assert sha(packed(raw))==seals[key]['canonical_events_sha256']
    assert len(raw)==int(seals[key]['event_count'])
    prefix=[x for x in prefixes if x['id']==key]
    assert len(prefix)==len({x['node'] for x in prefix})==5
    assert all(sha(packed(chain))==p['prefix_sha256'] and int(p['commit_index'])+1==len(chain) for p in prefix)
    byround=[q for q in rounds if q['id']==key]
    assert len(chain)==row['physical_manifests']==n+int(key in ('X/D10','X/C12'))
    assert len(byround)==n==len(ev('CHECKPOINT_PERSISTED'))
    assert set(q['round'] for _,q in chain)==set(range(1,n+1))
    arrays=[np.zeros((6,3)),np.zeros(3)]
    ids=set();last=None
    for i,q in enumerate(byround,1):
        base=model(arrays)
        pos=[(j,t,m) for j,(t,m) in enumerate(chain) if m['round']==i]
        assert '|'.join(f'{j}@{t}' for j,t,_ in pos)==q['index_term']
        manifest=pos[0][2]
        assert all(m==manifest for j,t,m in pos)
        assert sha(packed(manifest))==q['manifest_sha256'] and int(q['logical'])==i
        assert manifest['base']==q['base']==base and manifest['aggregation']=='fedavg-v1'
        assert manifest['session']=='healthy' and manifest['type']=='flower_round'
        members=manifest['contributions']
        assert [m['client'] for m in members]==[f'node{z}' for z in range(1,6)]
        for m in members:
            cid=m['contribution_id']
            assert cid==sha(repr(('healthy',i,base,m['client'])).encode()) and cid not in ids
            assert m['samples']==90 and m['digest'] in tensors
            item=membership[key,cid]
            assert item['payload_sha256']==m['digest'] and item['state']=='applied'
            assert int(item['logical'])==i and item['client']==m['client'] and int(item['samples'])==90
            ids.add(cid)
        arrays=[sum(tensors[m['digest']][b]*m['samples'] for m in members)/450 for b in (0,1)]
        out=io.BytesIO()
        np.savez(out,weights=arrays[0],bias=arrays[1])
        last=sha(out.getvalue())
        assert last==q['checkpoint_sha256'] and model(arrays)==q['aggregate_sha256']
        cp,=[e for e in ev('CHECKPOINT_PERSISTED') if e['logical']==i]
        assert cp['checkpoint']==last and cp['manifest']==q['manifest_sha256']
        auth=[e for e in ev('RAFT_AUTHORIZATION_CONFIRMED') if e['logical']==i]
        assert all([e['term'],manifest]==chain[e['index']] and e['manifest']==cp['manifest'] for e in auth)
        assert any(e['boot']==cp['boot'] and e['seq']<cp['seq'] for e in auth)
        if row['key']==q['reference']:refs[q['reference'],i]=(arrays,last,manifest)
        a,h,m=refs[q['reference'],i]
        assert last==h and m==manifest and all(np.array_equal(x,y) for x,y in zip(a,arrays,strict=True))
    assert row['checkpoint_sha256']==last and len(ids)==row['members']==n*5
    receipts=ev('RECEIPT_RECONCILED')
    assert len(receipts)==(row['acknowledged'] or 0)
    assert len(clients[key])==len(receipts)+(row['pending'] or 0)
    assert {a['contribution_id'] for a in receipts}==(ids if active else set())
    for rec in clients[key]:
        cid=rec['contribution_id'];j=rec['receipt_round'];base=rec['receipt_base']
        assert rec['receipt_session']=='healthy' and cid==sha(repr(('healthy',j,base,rec['client'])).encode())
        assert rec['digest']==membership[key,cid]['payload_sha256'] and rec['digest'] in tensors
        assert sha(packed(dict(rec,tensors=encoded[rec['digest']])))==journal_hashes[key,cid]
        if cid in ids:
            hit,=[a for a in receipts if a['contribution_id']==cid]
            assert rec['state']=='committed' and hit['base']==base==byround[j-1]['base']
            assert hit['logical']==j and all(hit[f]==rec[f] for f in ('digest','client','samples'))
        else:assert rec['state']=='pending' and j==n+1 and base==model(arrays)
    if active:assert len(ids)==len(receipts)
    frames=ev('FRAME_SENT')
    assert (len(frames) or None)==row['frames']
    assert (sum(e['size'] for e in frames) or None)==row['frame_bytes']
    if frames:
        assert len(ev('DIRECT_FAILURE'))==row['direct_failures']
        assert all(e['error']=='ConnectionRefusedError' for e in ev('DIRECT_FAILURE'))
    if key.startswith('M/') and active:
        refused=[x for x in refusals if x['id']==key]
        assert len(refused)==len(ev('DIRECT_FAILURE'))
        for e in ev('DIRECT_FAILURE'):
            s,=[x for x in ev('CLIENT_SUBMITTED') if x['token']==e['token'] and x['boot']==e['boot']]
            cid=s['contribution_id']
            f,=[x for x in refused if x['contribution_id']==cid]
            assert (cid in ids)==(f['committed']=='True')
            if f['received_route']=='forwarded':
                assert cid in ids
                a,=[x for x in ev('CONTRIBUTION_RECEIVED') if x['token']==e['token'] and x['route']=='forwarded']
                assert a['ns']==int(f['receive_ns']) and e['ns']==int(f['refusal_ns'])
                assert float(f['refusal_to_receive_ms'])==(a['ns']-e['ns'])/1e6
        assert sum(f['received_route']=='forwarded' for f in refused)==row['forwarded']
    if key.startswith('R/') and row['exit_to_progress_s'] is not None:
        p=proofs[key]['worker'];ex=sessions[key]['exit']
        assert ex['exit']==86 and ex['ns']==p['exit_ns']
        assert ex['journal']==str(p['old_pid'])+'-'+p['old_boot']+'.jsonl'
        assert p['new_boot']!=p['old_boot']
        assert abs((ev('RECOVERY_COMPLETED')[0]['ns']-ex['ns'])/1e9-row['exit_to_progress_s'])<.001
        assert abs((ev('RECOVERY_COMPLETED')[0]['ns']-ev('RECOVERY_STARTED')[0]['ns'])/1e9-row['restart_to_progress_s'])<.001
        assert ev('CRASH_INJECTION_ARMED')[0]['logical']==2
    if key.startswith('X/'):
        p=proofs[key]['proof'].get(row['key'],{})
        if row['key'] in ('D1','D2','D3'):
            removed,=[e for e in ev('DEDUPLICATED') if e['logical']==2]
            assert (removed['unique'],removed['duplicates'])==(5,1)
            assert len(ev('D_SEND'))==len(ev('D_REPLY'))==2
        if row['key'] in ('C14','CF5','D4','D5','D6','D9','D10','D11','D12'):
            ch,=ev('D_CHALLENGE')
            deny,=ev('D_REJECTED')
            assert deny['token']==ch['token'] and deny['logical']==2
            if key=='X/C14':assert 'D7' in proofs[key]['proof']
            if row['key'] in ('D10','D11','D12'):
                assert p['rejection']==deny['reason']=='context mismatch'
                assert not p['new_receipt_for_challenge'] and p['token']==deny['token']
                assert any(f['frame_sha']==p['frame_sha'] and f['size']==p['size'] for f in frames)
        if 'worker' in p:
            arm,=ev('CRASH_INJECTION_ARMED')
            assert p['exit']==sessions[key]['exit'] and p['exit']['exit']==86
            assert p['worker']==arm['pid'] and arm['logical']==2
            assert max(e['seq'] for e in raw if e['boot']==arm['boot'])==arm['seq']
        if 'elections' in p:
            assert all(len(set(e['voters']))>=3 for e in p['elections'])
            assert all(len(set(e['acks']))>=3 for e in p['commits'])
            if 'minority' in p:assert len(set(p['minority']['acks']))==2 and p['minority']['commit']<p['minority']['index']
            obs=p['replacement']['observed']
            led,=[a for a in leaders if a['id']==key]
            if led['election_ms']:
                successor=max(p['elections'],key=lambda e:e['term'])
                assert (successor['ns']-obs)/1e6==float(led['election_ms'])
            end,=[e for e in ev('CHECKPOINT_PERSISTED') if e['logical']==int(led['target'])]
            assert (end['ns']-obs)/1e6==float(led['target_checkpoint_ms'])

def main():
    lines=(O/'SHA256SUMS').read_text(encoding='utf8').splitlines()
    for line in lines:
        h,p=line.split('  ',1);assert sha((O/p).read_bytes())==h,p
    print(len(lines),'export checksums OK')
    j=json.loads((O/'FINAL_RESULTS.json').read_bytes())
    assert j['combined_sha256']=='de2f97dbae5db17328ccc7ddb47ce7b270451b91b0a308cf717dbf42815faf7b'
    rows=j['trials']
    with (O/'FINAL_RESULTS.csv').open(encoding='utf8',newline='') as f:
        for a,b in zip(rows,csv.DictReader(f),strict=True):
            assert all(b[k]==('' if v is None else str(v)) for k,v in a.items())
    manifest=data('combined_redacted')
    assert manifest['reserved']==manifest['planned']==28 and manifest['unstarted']==[]
    assert [a['slot']['attempt'] for a in manifest['original']+manifest['suffix']]==[x['attempt'] for x in rows[42:]]
    for name in ('id','attempt','run'):assert len({r[name] for r in rows})==len(rows)==70
    for r in rows:verify_trial(r)
    for g,n in zip(('R','M','X'),(25,17,28),strict=True):
        sub=[q for q in rows if q['id'].startswith(g+'/')]
        assert len(sub)==n
        print(g,n,'slots,',sum(q['completed'] for q in sub),'checkpoints,',sum(q['acknowledged'] or 0 for q in sub),'reconciled')
    costs=table('delivery_cost')
    pairs=[x for x in costs if x['route']=='forwarded']
    assert len(pairs)==16
    for p in pairs:
        direct,=[d for d in costs if d['key']=='MR1-N1' and d['contribution_id']==p['contribution_id']]
        assert int(p['total_bytes'])-int(direct['total_bytes'])==1063
    print('Exported evidence checks passed. No native experiment executed.')

if __name__=='__main__':
    events=data('events');logs=data('prefix');clients=data('client_records');proofs=data('proofs')
    leaders=table('leadership');refusals=table('refusals')
    membership={(m['id'],m['contribution_id']):m for m in table('members')}
    prefixes=table('prefixes');rounds=table('rounds');encoded=data('tensors');tensors=read_members()
    seals={v['id']:v for v in table('provenance')}
    sessions={v['id']:v for v in data('sessions')}
    journal_hashes={(v['id'],v['contribution_id']):v['canonical_sha256'] for v in table('receipts')}
    refs={}
    main()
