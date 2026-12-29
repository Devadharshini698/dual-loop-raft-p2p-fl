"""Predeclared secondary MR schedules derived from the existing protocol."""
from pathlib import Path
from zipfile import ZipFile
import difflib
from evidence_v21b.archive import (EV, HOME, OLD, BASE, MANIFEST, ARCHIVE, need, sha, save,
                                  load, digest, index, utc, validate_index)
from .overlay import adapt

ROOT=HOME/'work/mr3'
OUT=HOME/BASE/'mr3a'
PROTOCOL=EV/BASE/'protocol.json'
CLIENTS=[f'node{i}' for i in range(1,6)]
DEV=['MR0-N0','MR2-N2','MR2-N1']


def matrix():
    protocol=load(PROTOCOL)
    need(protocol==load(HOME/BASE/'protocol.json'),'different protocols')
    need([protocol[k] for k in ('clients','minimum','voters','rounds','policy','restart_budget',
         'relay_attempts','deadline_seconds','recovery_seconds')]==[5,5,5,10,'standard',1,1,600,300],'budgets')
    for i in range(9):
        case='MR'+str(i)
        schedule=protocol['schedules'][case]
        for mode in (['N0'] if not i else ['N1','N2']):
            n2=mode=='N2'
            stop=(mode=='N1' and 2<=i<=7) or i==7
            first=min(map(int,schedule)) if schedule else None
            last=first-1 if stop else 10
            yield dict(key=case+'-'+mode,case=case,mode=mode,seed=42,policy='standard',
                       rounds=10,voters=5,clients=5,minimum=5,examples=90,schedule=schedule,
                       direct='native Flower' if not i else 'refuse listed pairs only',
                       relay=n2 and i!=7,injection='bound non-listening loopback port' if first else 'none',
                       recovery='clear schedule on explicit resubmission' if i==8 else 'no resubmission',
                       liveness='safe_noncompletion' if stop else 'completed',
                       progression=[0,2,10] if i==8 and not n2 else [0,last],
                       safety='contiguous authorized five-member checkpoints only',
                       acceptance='exact N0 prefix, correct routes, receipts and evidence'
                       +(', explicit refusal and no advance' if stop else ''))


def tracking():
    sources=[*Path(HOME/'mr3a').glob('*.py'),HOME/'run_mr3a.ps1',HOME/'tests/integration/test_mr3a.py',
             HOME/'pytest_118b.ini',*HOME.glob('evidence_v21b/*.py'),OUT/'matrix.json',OUT/'prior.json',
             *HOME.glob('docs/REVISION_11_8B_MR_*.md')]
    return index(sources,HOME)


def tree():
    files=[*ROOT.glob('*.py'),*(ROOT/'physical_testbed').rglob('*.py'),*(ROOT/'src').rglob('*.py'),
           *(ROOT/'flowerapp').rglob('*.py'),*(ROOT/'src').rglob('*.json'),
           ROOT/'flowerapp/LICENSE',ROOT/'flowerapp/pyproject.toml',ROOT/BASE/'protocol.json']
    return index(files,ROOT)


def build():
    need(sha(OLD/'source.zip')==ARCHIVE and sha(OLD/'manifest.json')==MANIFEST,'parent drift')
    ROOT.mkdir()
    patch=[]
    parent=load(OLD/'manifest.json')['files']
    with ZipFile(OLD/'source.zip') as archive:
        for name,h in parent.items():
            data=archive.read(name)
            need(digest(data)==h,name)
            p=ROOT/name
            need(p.resolve().is_relative_to(ROOT),'path')
            if not (p.suffix=='.py' or name.startswith(('flowerapp/','src/')) or name==(BASE/'protocol.json').as_posix()):
                continue
            current=adapt(name,data)
            if current!=data:
                patch.extend(difflib.unified_diff(data.decode('utf-8-sig').splitlines(),
                             current.decode().splitlines(),'v21/'+name,'mr3/'+name,lineterm=''))
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as out:
                out.write(current)
    with (OUT/'overlay.diff').open('x',encoding='utf8') as out:
        out.write('\n'.join(patch)+'\n')
    save(OUT/'matrix.json',list(matrix()))


def freeze():
    files=tree()
    parent=load(OLD/'manifest.json')
    delta=[k for k,v in files.items() if parent['files'].get(k)!=v]
    need(len(delta)==4 and all(k.startswith('flowerapp/dual_loop_flower/') for k in delta),'unexpected changes')
    with ZipFile(OUT/'source.zip','x',8) as z:
        for k in files:
            z.write(ROOT/k,k)
    save(OUT/'freeze.json',dict(at=utc(),runtime=files,changed=delta,inputs=tracking(),
         parent=ARCHIVE,manifest=MANIFEST,head=parent['head'],environment=parent['environment'],
         source=sha(OUT/'source.zip'),diff=sha(OUT/'overlay.diff'),dev=DEV))


def check():
    f=load(OUT/'freeze.json')
    validate_index(HOME,load(OUT/'prior.json')['evidence'])
    need(f['parent']==sha(OLD/'source.zip')==ARCHIVE and f['manifest']==sha(OLD/'manifest.json')==MANIFEST,'parent')
    with ZipFile(OLD/'source.zip') as original, ZipFile(OUT/'source.zip') as derived:
        need(sorted(derived.namelist())==sorted(f['runtime']),'archive entries')
        for k,h in f['runtime'].items():
            need(digest(derived.read(k))==h==digest(adapt(k,original.read(k))),'source mismatch '+k)
    need(f['inputs']==tracking() and f['runtime']==tree(),'research inputs changed')
    need(f['source']==sha(OUT/'source.zip') and f['diff']==sha(OUT/'overlay.diff'),'source archive drift')
    need(list(matrix())==load(OUT/'matrix.json'),'plan drift')
    return sha(OUT/'freeze.json')
