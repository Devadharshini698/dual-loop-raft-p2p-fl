"""Bounded MR5 through MR8 extension with one pinned negative outside the suffix."""
import os
import sys
import json
from mr3a.plan import HOME,index
from .audit import A,D,KEY,PIN,PARENT,ATTEMPT,ROOT,prev,load,save,need,sha,audit
from .outputs import summarize

b=prev.b
TAIL=b.DATA/'formal32'
KEYS=[f'MR{i}-N{mode}' for i in range(5,9) for mode in (1,2)]
LOCK=A/'revision.json'


def inputs():
    files=[*HOME.glob('mr32/*.py'),HOME/'tests/integration/test_mr32.py',HOME/'run_mr32.ps1',
           A/'negative.json',prev.TAIL/'progress.jsonl',prev.TAIL/'anchor.json',D/'terminal.json',
           HOME/'docs/REVISION_11_8B_MR32.md']
    return dict(parent=PARENT,terminal=PIN,attempt=ATTEMPT,plan=KEYS,files=index(files,HOME))


def frozen():
    need(prev.frozen()==PARENT and inputs()==load(LOCK),'amendment drift')
    need(prev.KEYS[2:]==KEYS and not any((prev.TAIL/k).exists() or
         (prev.TAIL/(k+'.reserved.json')).exists() for k in KEYS),'duplicate suffix')
    need(load(prev.TAIL/'anchor.json')==dict(amendment=PARENT,terminal=prev.PIN,
         review=prev.QUAL,keys=prev.KEYS),'wrong link')
    return sha(LOCK)


def qualify():
    h=frozen()
    need(prev.qualify()==PARENT,'prior amendment')
    need(json.loads(json.dumps(audit()))==load(A/'negative.json'),'negative audit drift')
    print('MR4-N2 retained as unsuccessful at 9/10. Suffix only',KEYS,h,flush=True)
    return h


def combined():
    entries=b.history(prev.F,list(b.PLANS),False)+b.history(prev.TAIL,prev.KEYS,False)
    need(len(entries)==9 and entries[-1][0]['attempt']==ATTEMPT,'wrong prefix')
    for i,state,report in [(6,'completed',load(prev.A/'reassessment.json')['report']),
                            (8,'unexpected_safe_noncompletion',load(A/'negative.json'))]:
        r,_=entries[i]
        if i==8:
            report.update(completed=len(report['trajectory']['rounds']),first_incomplete=10,
                safety='verified retained prefix',liveness=state,
                observed_schedule=[dict(round=x['logical'],clients=x['blocked'],submission=1)
                                   for x in report['rounds'] if x['blocked']])
        entries[i]=(dict(r,state=state,original_state=r['state']),report)
    entries+=b.history(TAIL,KEYS)
    summarize(TAIL,list(b.PLANS),entries)


def link(h):
    return dict(amendment=h,terminal=PIN,keys=KEYS,review=prev.QUAL)


def suffix(action,h):
    TAIL.mkdir(exist_ok=True)
    anchor=TAIL/'anchor.json'
    if action=='execute':
        need(not b.history(TAIL,KEYS),'no replacement')
        save(anchor,link(h))
    need(load(anchor)==link(h),'wrong anchor')
    start=b.accepted(b.history(TAIL,KEYS))
    need(start<len(KEYS) and (action=='resume' or not start),'no replacement')
    b.inspect=prev.inspect
    from formal118b_plan import ports
    for i in range(start,len(KEYS)):
        if (b.DATA/'pause').exists():
            print('Paused before',KEYS[i])
            return
        need(frozen()==h,'drift')
        ports()
        parent=sha(TAIL/KEYS[i-1]/'terminal.json') if i else prev.BASE
        try:
            b.trial(TAIL,b.PLANS[KEYS[i]],load(prev.F/'MR0-N0/verified.json'),parent)
        finally:
            combined()
    need(b.accepted(b.history(TAIL,KEYS))==8,'incomplete suffix')


def main(action):
    import msvcrt
    os.chdir(ROOT)
    if action=='status':
        prev.main('status')
        print(KEY,load(A/'negative.json')['state'],'9/10')
        for r,_ in b.history(TAIL,KEYS,False):
            print(r['key'],r['state'])
        return
    with (b.DATA/'batch.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if action=='summary':
            need(load(TAIL/'anchor.json')==link(qualify()),'anchor')
            combined()
            return
        b.gate()
        h=qualify()
        b.preflight()
        if action=='verify':
            return
        need(action in ('execute','resume'),'unknown action')
        suffix(action,h)


if __name__=='__main__':
    main(sys.argv[1])
