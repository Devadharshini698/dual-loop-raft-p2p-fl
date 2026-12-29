"""Compare each native journal entry to independently weighted client tensors."""
import base64
import hashlib
import io
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import numpy as np

from verify_revision11_8a_checkpoint import check_round, digest, verify


def committed(run):
    states = [json.loads((run/'state'/f'node{i}.json').read_text()) for i in range(1,6)]
    logs = [s['log'][:s['commit_index']+1] for s in states]
    if any(log != logs[0] for log in logs):
        raise ValueError('prefix disagreement or convergence incomplete')
    return [(i,t,v) for i,(t,v) in enumerate(logs[0])
            if isinstance(v,dict) and v.get('type')=='flower_round']


def validate(row, entries, previous, expected, stage):
    session,rid,base,raw,stored = row
    records = json.loads(raw)
    assert session=='healthy' and rid==expected and base==digest(previous)
    assert sorted(r['client'] for r in records)==[f'node{i}' for i in range(1,6)]
    assert all(r['samples']==90 for r in records)
    assert len({r['signature'][2] for r in records})==5
    matches = [(i,t,m) for i,t,m in entries if m['round']==rid and m['session']==session]
    assert matches and all(m==stage for i,t,m in matches)
    assert stage['base']==base
    assert stage['contributions']==[{k:r[k] for k in ('client','digest','samples','contribution_id')}
                                    for r in records]
    arrays, info = check_round(records,session,rid,base)
    archive=io.BytesIO()
    np.savez(archive,weights=arrays[0],bias=arrays[1])
    if hashlib.sha256(archive.getvalue()).hexdigest()!=stored:
        raise ValueError('reconstructed archive differs, inspect serialization and arrays')
    encoding=json.dumps(stage,sort_keys=True,separators=(',',':')).encode()
    info.update(session=session,base=base,aggregate=digest(arrays),positions=[(i,t) for i,t,_ in matches],
                manifest_sha256=hashlib.sha256(encoding).hexdigest(),journal_sha256=stored)
    return arrays,info


def audit(run):
    if not __debug__:
        raise RuntimeError('enable assertions')
    path=run/'healthy.db'
    entries=committed(run)
    final=verify(path)
    previous=[np.zeros((6,3)),np.zeros(3)]
    reports=[]
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        rows=db.execute('SELECT experiment,round,base,receipts,digest FROM completed_round ORDER BY round')
        for row in rows:
            stage,raw=db.execute('SELECT manifest,payloads FROM staged_round WHERE session=? AND round=?',
                                 row[:2]).fetchone()
            assert json.loads(raw)==json.loads(row[3])
            previous,info=validate(row,entries,previous,len(reports)+1,json.loads(stage))
            reports.append(info)
    return dict(rounds=reports,final=final,authorized_positions=len(entries))


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
