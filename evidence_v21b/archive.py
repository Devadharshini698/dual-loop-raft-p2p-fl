"""Pinned original seven. Run from the publication checkout."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

HOME = Path(__file__).resolve().parents[1]
EV = HOME/'work/ev21'
BASE = Path('results/revision11/11_8b')
OUT = HOME/BASE/'continuation_v21b'
OLD = EV/BASE/'formal_evaluation'
MANIFEST = 'b7b7541fc0b3088ec7427a8b50c97c166862489b3a9aea9b030a54c66ba1c4e8'
ARCHIVE = '127182f3474fd357d8c64cc70fa9854ca8d7e1f37a12439d2cd71a6b27a4ff86'
KEYS = [f'{s}-{arm}' for s in range(42,47)
        for arm in ('smoke-N0','smoke-N2','C3-N2','C9-N2','C10-N2')]
TAIL = b'\x1b[92mINFO \x1b[0m:      SuperExec terminated gracefully.\r\n'
EXCEPTIONS = {'42-smoke-N2':('work/loopback-319f4bd7/supernode1.log',8514),
              '42-C9-N2':('work/loopback-56034c39/supernode2.log',8693),
              '42-C10-N2':('work/loopback-2e03da65/supernode1.log',7143)}


def utc():
    return datetime.now(timezone.utc).isoformat()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path, obj):
    with path.open('x', encoding='utf8') as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def member(path, root):
    """Accept root-relative names and existing cwd paths underneath the designated root."""
    path=Path(path)
    need('..' not in path.parts and (path.is_absolute() or not path.anchor),'unsafe evidence path')
    base=Path(root).resolve(strict=True)
    if path.is_absolute():
        candidate=path
    elif path.absolute().is_relative_to(base):
        candidate=path.absolute()
    else:
        candidate=base/path
    rel=candidate.relative_to(base)
    current=base
    for part in rel.parts:
        need(':' not in part and '\\' not in part and not part.endswith((' ','.')),'unsafe member')
        current=current/part
        need(not current.is_symlink() and not getattr(current,'is_junction',lambda:False)(),
             'linked evidence path')
    real=current.resolve(strict=True)
    name=real.relative_to(base).as_posix()
    need(real.is_file(),'mandatory file missing '+name)
    return name,real


def index(paths, root):
    files={}
    seen=set()
    for p in sorted(map(Path,paths)):
        name,real=member(p,root)
        need(name.casefold() not in seen,'duplicate member '+name)
        seen.add(name.casefold())
        files[name]=sha(real)
    return files


def validate_index(root, hashes):
    for name, expected in hashes.items():
        _,path=member(Path(root)/name,root)
        need(sha(path)==expected, 'changed evidence or source '+name)


def reconcile(key, name, data, expected):
    path, length = EXCEPTIONS[key]
    need(name==path and data[length:]==TAIL and digest(data[:length])==expected, 'unexplained drift '+name)
    return dict(key=key,path=name,original_length=length,original_sha256=expected,
                length=len(data),sha256=digest(data),appended_bytes=len(TAIL),exact_suffix=TAIL.decode(),
                prefix_verified=True,classification='late normal SuperExec shutdown after raw hashing')


def partition(plan, records):
    need(plan==[dict(seed=int(k[:2]),case=k.split('-')[1],mode=k.split('-')[2],key=k) for k in KEYS],
         'original matrix drift')
    need([(r['key'],r['state']) for r in records]==list(zip(KEYS[:7],['verified']*6+['timeout'])),
         'prior cohort or timeout changed')
    return plan[7:]


def audit():
    gate=load(OLD/'qualified.json')
    need(sha(OLD/'manifest.json')==gate['manifest']==MANIFEST and gate['development']=='passed'
         and sha(OLD/'source.zip')==ARCHIVE, 'qualification drift')
    for key,h in gate['reports'].items():
        need(sha(OLD.parent/gate['folder']/key/'verification.json')==h,'development drift')
    plan=load(OLD/'plan.json')
    need(plan==load(OLD/'manifest.json')['plan'],'plan drift')
    paths=[p for p in OLD.rglob('*') if p.name!='batch.lock']
    records=[]
    diffs=[]
    for key in KEYS:
        d=OLD/key
        if not d.exists():
            continue
        r=load(d/'result.json')
        need(r['key']==key,'slot mismatch')
        records.append(r)
        if r['state']=='verified':
            need(sha(d/'verification.json')==r['verification_sha256'],'report drift')
            for name,h in load(d/'verification.json')['raw_hashes'].items():
                if sha(EV/name)!=h:
                    diffs.append(reconcile(key,name,(EV/name).read_bytes(),h))
        for folder in (EV/r['raw'], EV/'work'/r['run']):
            paths.extend(folder.rglob('*'))
    need(sorted(x['key'] for x in diffs)==sorted(EXCEPTIONS),'changed reconciliation set')
    remaining=partition(plan,records)
    return dict(remaining=remaining,records=records,diffs=diffs,files=index([p for p in paths if not p.is_dir()],EV),
                plan=sha(OLD/'plan.json'),progress=sha(OLD/'progress.jsonl'),archive=ARCHIVE,manifest=MANIFEST)


def timeout(r):
    from evidence_v2.durable import read
    from collections import Counter
    native=EV/'work'/r['run']
    logs=[p.read_text(errors='replace') for p in sorted(native.glob('supernode*.log'))]
    need(len(logs)==5 and 'WinError 10038' in logs[4] and 'Exit Code: 800' in logs[4],'worker evidence')
    events=read(EV/r['journal'],r['key'],r['attempt'])
    counts=Counter(f"{e['logical']}/{e['event']}" for e in events)
    states=[load(native/f'state/node{i}.json') for i in range(1,6)]
    need(all(s['commit_index']==0 and s['log']==states[0]['log'] for s in states),'prefix mismatch')
    journals=Counter(load(p)['state'] for p in (native/'clients').glob('node*/*.json'))
    ref=load(OLD/'43-smoke-N0/verification.json')['trajectory']['rounds'][0]
    ver=load(EV/r['raw']/'record.json')['verification']
    need(ver['authorized_positions']==1 and ver['final']['checkpoint_sha256']==ref['journal_sha256']
         and ver['rounds'][0]['aggregate']==ref['aggregate'],'round one mismatch')
    workers=[dict(node=i+1,controls=s.count('CONTROL node'),win10038_lines=s.count('WinError 10038'),
                  train_in=s.count('Receiving: train'),train_out=s.count('Sending: train')) for i,s in enumerate(logs)]
    return dict(record=r,events=counts,journals=journals,workers=workers,verification=ver,
                missing_train='node5',cause='HTTP invalid socket; invalidation mechanism unknown')


def verify_snapshot(target,record,root):
    files=record['files']
    need(files and sha(target)==record['archive'],'snapshot drift')
    with ZipFile(target) as z:
        need(len(z.namelist())==len(files) and set(z.namelist())==set(files),'member mismatch')
        for name,h in files.items():
            need(not Path(name).anchor and member(Path(root)/name,root)[0]==name,'nonportable member')
            need(digest(z.read(name))==h,'snapshot payload mismatch')
    validate_index(root,files)


def snapshot(target, paths, root, required=()):
    root=Path(root).resolve(strict=True)
    files=index(paths,root)
    need(bool(files),'empty snapshot')
    for p in required:
        need(member(p,root)[0] in files,'mandatory evidence omitted')
    temp=target.with_suffix('.partial')
    with ZipFile(temp,'x') as z:
        for name in files:
            z.write(member(root/name,root)[1],name)
    record=dict(files=files,archive=sha(temp))
    verify_snapshot(temp,record,root)
    os.link(temp,target)  # atomic publication, never replace a previous seal
    temp.unlink()
    target.chmod(0o444)
    verify_snapshot(target,record,root)
    return record


if __name__=='__main__':
    a=audit()
    failure=timeout(a['records'][-1])
    stamp=utc()
    save(OUT/'original.json',a)
    save(OUT/'timeout.json',failure)
    save(OUT/'reconciliation.json',[dict(x,reconciled_utc=stamp) for x in a['diffs']])
    save(OUT/'plan.json',a['remaining'])
    print(len(a['files']),failure['workers'])
