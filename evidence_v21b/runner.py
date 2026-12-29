"""Explicit, separately gated ordinary Windows PowerShell commands only."""
import json
import os
from pathlib import Path
import sys
import time
import traceback
import uuid
from .archive import (BASE, EV, HOME, OLD, OUT, audit, index, load, need, save,
                      sha, snapshot, utc, validate_index)
from .ledger import NEW, DIAG, finish, pending, records, summary
from .writers import Job
from .review import FIRST, REV, review_first


def inputs():
    files=[*(HOME/'evidence_v21b').glob('*.py'),HOME/'run_v21b.ps1',
           HOME/'tests/integration/test_v21b.py',HOME/'tests/integration/test_v21b_paths.py',HOME/'docs/REVISION_11_8B_CONTINUATION_AMENDMENT.md',
           *(OUT/n for n in ('plan.json','original.json','reconciliation.json','timeout.json'))]
    return index(files,HOME)


def check():
    from evidence_v21.revision import check as check_parent, verify
    check_parent()
    verify()
    a=load(REV/'revision.json')
    review_first()
    need(a['files']==inputs(),'amendment drift')
    original=load(OUT/'original.json')
    need(audit()==original and original['remaining']==load(OUT/'plan.json'),'original cohort drift')
    return original


def setup_reference(root,prefix):
    src=OLD/'43-smoke-N0'
    dest=root/(prefix+'43-smoke-N0')
    dest.mkdir(exist_ok=True)
    for file in ('result.json','verification.json'):
        if not (dest/file).exists():
            with (dest/file).open('xb') as f:
                f.write((src/file).read_bytes())
        need(sha(src/file)==sha(dest/file),'reference copy drift')


def launch(row,d,diagnostic):
    args=[sys.executable,'-u','run_revision11_8b.py',row['case'],row['mode'],str(row['seed'])]
    env=dict(os.environ,EVIDENCE_V2_KEY=row['key'],EVIDENCE_V2_ATTEMPT=row['attempt'],
             EVIDENCE_V2_PATH=str(Path(row['journal']).resolve()))
    job=Job()
    try:
        row['child_exit']=job.run(args,env,d,diagnostic)
        row['writers_closed']=True
        row['launch_through_cleanup_s']=time.time()-row['start']
    finally:
        job.close()
    raw=Path((d/'launcher.log').read_text(errors='replace').splitlines()[0])
    need(raw.parent==BASE and raw.name.startswith(row['case']+'-'),'unexpected raw path')
    row['raw']=raw.as_posix()
    return raw/'record.json'


def seal(row,d):
    files=[p for p in d.rglob('*') if not p.is_dir()]
    required=[d/name for name in ('launcher.log','ownership.jsonl','started.json')]
    if row['state']=='verified':
        report=d/'verification.json'
        need(sha(report)==row['verification_sha256'],'changed verification')
        hashes=load(report)['raw_hashes']
        validate_index(EV,hashes)
        required.extend([report,*(EV/name for name in hashes)])
    if row.get('raw'):
        files.extend(p for p in (EV/row['raw']).rglob('*') if not p.is_dir())
    if row.get('run'):
        run=EV/'work'/row['run']
        need(run.parent==EV/'work' and run.name.startswith('loopback-'),'unexpected native path')
        files.extend(p for p in run.rglob('*') if p.suffix in ('.log','.json','.jsonl','.db','.db-wal'))
        row['runtime_10038']=[p.name for p in run.glob('supernode*.log') if b'WinError 10038' in p.read_bytes()]
    row['snapshot']=snapshot(d/'snapshot.zip',files,EV,required)


def finalize(d,row):
    row['pre_seal_state']=row['state']
    if row.get('writers_closed'):
        try:
            seal(row,d)
        except BaseException:
            row['seal_error']=traceback.format_exc()
            if row['state']=='verified':
                row['state']='failed_verification'
            finish(d,row)
            if 'error' not in row:
                raise
            return  # let the original pending exception propagate
    finish(d,row)


def trial(slot,root,previous,diagnostic):
    from formal118b_plan import frozen, ports
    from run_revision11_8b_batch import validate
    frozen()
    ports()
    d=root/slot['key']
    save(root/(slot['key']+'.reservation.json'),dict(key=slot['key'],previous=previous,utc=utc()))
    d.mkdir()
    row=dict(slot,attempt=uuid.uuid4().hex,start=time.time(),previous=previous,
             revision=sha(REV/'revision.json'),session=os.environ['V21B_CHECKS'],amendment=sha(OUT/'amendment.json'),journal=(d/'events').as_posix(),
             state='infrastructure_failure',diagnostic=diagnostic)
    (d/'events').mkdir()
    save(d/'started.json',row)
    print(utc(),d,flush=True)
    try:
        path=launch(row,d,diagnostic)
        row['state']='failed_verification'
        frozen()
        report=validate(row,path)
        save(d/'verification.json',report)
        row['verification_sha256']=sha(d/'verification.json')
        row['state']='verified'
    except BaseException as exc:
        row['error']=traceback.format_exc()
        if isinstance(exc,KeyboardInterrupt):
            row['state']='interrupted'
        if row['state'] in ('missing_trigger','unexpected_failure'):
            row['state']='inconclusive'
        if 'divergence' in str(exc):
            row['state']='integrity_violation'
        raise
    finally:
        row['total_s']=time.time()-row['start']
        finalize(d,row)


def diagnostic():
    DIAG.mkdir(exist_ok=True)
    dirs=sorted(DIAG.glob('attempt-*'))
    need(dirs==[FIRST],'this correction authorizes only fresh attempt 2')
    review_first()
    root=DIAG/f'attempt-{len(dirs)+1}'
    root.mkdir()
    setup_reference(root,'dev-')
    trial(dict(case='smoke',mode='N2',seed=43,key='dev-43-smoke-N2'),
          root,sha(OUT/'amendment.json'),True)


def run(action,plan):
    review_first()
    need((DIAG/'attempt-2/dev-43-smoke-N2/terminal.json').exists(),'fresh diagnostic required first')
    for folder in DIAG.glob('attempt-*'):
        if folder==FIRST:
            continue
        key='dev-43-smoke-N2'
        probes=records(folder,[dict(key=key)])
        need(len(probes)==1 and probes[0]['state']=='verified' and not probes[0]['runtime_10038'],
             'diagnostic requires review')
    root=NEW.relative_to(EV)
    setup_reference(root,'')
    while True:
        prior=records(root,plan)
        need(action=='resume' or not prior,'use resume')
        left=pending(plan,prior)
        if not left or (NEW/'pause').exists():
            return
        need(audit()==load(OUT/'original.json') and inputs()==load(REV/'revision.json')['files'],'drift')
        if left[0]['seed']==43:
            setup_reference(root,'')
        link=root/prior[-1]['key']/'terminal.json' if prior else OUT/'amendment.json'
        trial(left[0],root,sha(link),False)
        action='resume'


def regression_gate():
    import re
    session=os.environ.get('V21B_CHECKS','')
    need(re.fullmatch('[a-f0-9]{32}',session),'use run_v21b.ps1')
    counts=[]
    for stage in ('focused','standard','strict'):
        data=(OUT/f'{session}-{stage}.txt').read_bytes()
        text=data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8-sig')
        matches=re.findall(r'^(\d+) passed in ',text,re.M)
        need(len(matches)==1 and text.strip().endswith('exit 0'),'invalid '+stage+' evidence')
        counts.append(int(matches[0]))
    need(counts[0]>=40 and counts[1]==counts[2]>=470,'incomplete suites')


def main(action):
    import msvcrt
    if action=='status':
        old=load(OUT/'original.json')
        status=summary(old['records']+records(NEW,old['remaining'],False))
        status['unsealed_or_active']=[]
        for path in NEW.rglob('started.json'):
            if not (path.parent/'terminal.json').exists():
                log=path.parent/'ownership.jsonl'
                lines=log.read_text().splitlines() if log.exists() else []
                status['unsealed_or_active'].append([str(path.parent),lines[-1][:180] if lines else None])
        print(json.dumps(status,indent=2))
        return
    regression_gate()
    original=check()
    NEW.mkdir(exist_ok=True)
    os.chdir(EV)
    sys.path.insert(0,str(EV))
    from formal118b_plan import preflight
    with (OLD/'batch.lock').open('r+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if action=='summary':
            prior=records(NEW,original['remaining'])
            result=summary(original['records']+prior)
            save(NEW/f'summary-{time.time_ns()}.json',result)
            print(json.dumps(result,indent=2))
            return
        preflight()
        if action=='diagnostic':
            diagnostic()
        elif action in ('continue','resume'):
            run(action,original['remaining'])
        else:
            need(action=='verify','unknown action')


if __name__=='__main__':
    main(sys.argv[1])
