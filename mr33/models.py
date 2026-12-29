"""Read-only, independent native model/receipt verification. No execution imports."""
import base64
import io
import json
import sqlite3
import struct
from contextlib import closing
import numpy as np
from evidence_v21b.archive import digest, load, need

CLIENTS = ['node'+str(i) for i in range(1, 6)]


def model(arrays):
    return digest(b''.join(str(a.shape).encode()+np.ascontiguousarray(a, dtype='<f8').tobytes() for a in arrays))


def decode(row, rid, base):
    identity = digest(repr(('healthy', rid, base, row['client'])).encode())
    need(identity == row['contribution_id'] and row['samples'] == 90, 'identity or sample count')
    tensors = [np.load(io.BytesIO(base64.b64decode(s, validate=True)), allow_pickle=False) for s in row['tensors']]
    need([a.shape for a in tensors] == [(6, 3), (3,)] and all(np.isfinite(a).all() for a in tensors), 'tensor')
    need(row['digest'] == digest(struct.pack('<Q', 90)+model(tensors).encode()), 'payload mismatch')
    return tensors


def states(run):
    states = [load(run/'state'/f'{n}.json') for n in CLIENTS]
    need(not any(s.get('snapshot') for s in states), 'compacted history')
    prefixes = [s['log'][:s['commit_index']+1] for s in states]
    need(all(x == prefixes[0] for x in prefixes), 'different final committed prefixes')
    return [(i,t,x) for i,(t,x) in enumerate(prefixes[0]) if isinstance(x,dict) and x.get('type')=='flower_round']


def read_db(run):
    path = run/'healthy.db'
    wal = run/'healthy.db-wal'
    need(not wal.exists() or wal.stat().st_size == 0, 'non-empty WAL needs separate recovery audit')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)) as db:
        need(db.execute('pragma integrity_check').fetchall()==[('ok',)], 'database integrity')
        rows = db.execute('select experiment,round,base,term,leader,digest,receipts from completed_round order by round')
        stages = db.execute('select session,round,manifest,payloads from staged_round order by round')
        return list(rows), list(stages), db.execute('select round,digest,payload from checkpoint').fetchall()


def weighted(members, rid, base, seen):
    need([x['client'] for x in members] == CLIENTS, 'required membership')
    tensors = [decode(x,rid,base) for x in members]
    ids = {x['contribution_id'] for x in members}
    need(len(ids)==5 and not seen.intersection(ids), 'duplicate logical application')
    seen.update(ids)
    arrays = [sum(x['samples']*t[q] for t,x in zip(tensors,members,strict=True))/450 for q in range(2)]
    archive = io.BytesIO()
    np.savez(archive, weights=arrays[0], bias=arrays[1])
    return arrays, archive.getvalue()


def reconstruct(run, reference=None):
    rows, stages, latest = read_db(run)
    entries = states(run)
    need(len(entries)==len(rows)==len(stages), 'positions, stages, receipts')
    arrays = [np.zeros((6,3)), np.zeros(3)]
    chain, seen, payload = [], set(), b''
    for rid, (row, stage, pos) in enumerate(zip(rows,stages,entries,strict=True), 1):
        session, number, base, term, leader, ck, raw = row
        need((session,number,base)==('healthy',rid,model(arrays)), 'missing predecessor or incorrect base')
        need(stage[:2]==row[:2] and json.loads(stage[3])==json.loads(raw), 'stage changed')
        manifest, members = json.loads(stage[2]), json.loads(raw)
        signatures = [m['signature'] for m in members]
        need(signatures==[[term,leader,c] for c in CLIENTS], 'voter mismatch')
        expected = [{k:x[k] for k in ('client','samples','digest','contribution_id')} for x in members]
        need(manifest==pos[2]==dict(type='flower_round',aggregation='fedavg-v1',session=session,
             round=rid,base=base,contributions=expected), 'inconsistent authorization')
        arrays, payload = weighted(members,rid,base,seen)
        need(digest(payload)==ck, 'journal SHA-256')
        if reference is not None:
            ref = reference[rid-1]
            need(ref['manifest']==manifest and ref['checkpoint']==ck, 'not matched to healthy control')
            need(all(np.array_equal(a,b) for a,b in zip(arrays,ref['arrays'],strict=True)), 'numerical difference')
        chain.append(dict(manifest=manifest, checkpoint=ck, arrays=arrays, index=pos[0], term=pos[1],
                          aggregate=model(arrays), members=members))
    need(latest==([(len(chain),digest(payload),payload)] if chain else []), 'latest checkpoint')
    return chain


def receipts(run, events, chain, native=False):
    records = [load(p) for p in (run/'clients').glob('*/*.json')]
    claims = [x for x in events if x['event']=='RECEIPT_RECONCILED']
    if native:
        need(not records and not claims, 'unexpected journal in N0')
        return {}
    known = {m['contribution_id']:m for r in chain for m in r['members']}
    found = {}
    for r in records:
        cid, rid, base = r['contribution_id'],r['receipt_round'],r['receipt_base']
        need(r['receipt_session']=='healthy' and r['client'] in CLIENTS and cid not in found, 'client binding')
        need(load(run/'clients'/r['client']/f'{rid}.json')==r,'wrong journal location')
        decode(r,rid,base)
        hits = [x for x in claims if x['contribution_id']==cid]
        if cid in known:
            need(r['state']=='committed' and len(hits)==1 and hits[0]['logical']==rid
                 and hits[0]['base']==base==chain[rid-1]['manifest']['base'], 'receipt state')
            need(all(r[k]==known[cid][k] for k in ('client','samples','tensors','digest')), 'receipt payload')
            need(all(hits[0][k]==r[k] for k in ('client','samples','digest')), 'false acknowledgement')
        else:
            need(r['state']=='pending' and not hits and rid==len(chain)+1, 'uncommitted claim')
        found[cid]=r['state']
    need(set(known)<=found.keys() and len(claims)==len(known), 'receipt coverage')
    return found
