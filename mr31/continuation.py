"""Original seven remain sealed. Only the predeclared suffix can launch here."""
import json
import os
import sys
from mr3a.plan import HOME,index,utc
from .review import A, F, K, BASE, PIN, QUAL, ROOT, load, save, sha, need, review, inspect, b

TAIL=b.DATA/'formal31'
KEYS=list(b.PLANS)[7:]
LOCK=A/'revision.json'


def inputs():
    files=[*HOME.glob('mr31/*.py'),HOME/'tests/integration/test_mr31.py',HOME/'run_mr31.ps1',
           A/'verifier.diff',A/'reassessment.json',F/'progress.jsonl',F/K/'terminal.json',
           HOME/'docs/REVISION_11_8B_MR31.md']
    return dict(parent=BASE,terminal=PIN,plan=KEYS,files=index(files,HOME))


def frozen():
    need(b.check()==BASE and inputs()==load(LOCK),'amendment drift')
    need(len(KEYS)==10 and KEYS[0]=='MR4-N1' and KEYS[-1]=='MR8-N2','suffix drift')
    need(not any((F/k).exists() or (F/(k+'.reserved.json')).exists() for k in KEYS),'original suffix occupied')
    return sha(LOCK)


def qualify():
    h=frozen()
    need(os.environ['MR_REVIEW']==QUAL,'development review required')
    b.authorize(b.DATA/'development')
    need(len(b.history(F,list(b.PLANS),False))==7,'wrong historical ledger')
    need(json.loads(json.dumps(review()))==load(A/'reassessment.json'),'reassessment changed')
    print('Reassessment verified against sealed evidence',h,flush=True)
    return h


def combined():
    entries=b.history(F,list(b.PLANS),False)
    r,_=entries[6]
    item=load(A/'reassessment.json')
    entries[6]=(dict(r,state='completed'),item['report'])
    entries+=b.history(TAIL,KEYS)
    before=set(TAIL.glob('summary-*'))
    b.summarize(TAIL,list(b.PLANS),entries)
    dest,=set(TAIL.glob('summary-*'))-before
    save(dest/'adjudication.json',dict(original_terminal=PIN,revision=sha(LOCK),
         observed=[dict(key=x['key'],original_state='failed_verification' if x['key']==K else x['state'],
                        interpretation=item['state'] if x['key']==K else x['state'],
                        provisional_timeouts=[(i['logical'],i['client']) for i in v['items']
                                              if 'provisional_timeout_ns' in i] if v else None)
                   for x,v in entries]))
    print('MR3-N2 originally failed verification. Combined summary uses separate late-response reassessment.')


def suffix(action,h):
    TAIL.mkdir(exist_ok=True)
    anchor=TAIL/'anchor.json'
    link=dict(amendment=h,terminal=PIN,review=QUAL,keys=KEYS)
    if action=='execute':
        need(not b.history(TAIL,KEYS),'no replacement')
        save(anchor,link)
    need(load(anchor)==link,'wrong amendment or missing anchor')
    records=b.history(TAIL,KEYS)
    start=b.accepted(records)
    need(start<len(KEYS) and (action=='resume' or start==0),'no replacement')
    b.inspect=inspect
    from formal118b_plan import ports
    for j in range(start,len(KEYS)):
        if (b.DATA/'pause').exists():
            print('Paused before',KEYS[j])
            return
        need(frozen()==h,'revision mismatch')
        ports()
        prev=sha(TAIL/KEYS[j-1]/'terminal.json') if j else BASE
        try:
            b.trial(TAIL,b.PLANS[KEYS[j]],load(F/'MR0-N0'/'verified.json'),prev)
        finally:
            combined()
    need(b.accepted(b.history(TAIL,KEYS))==10,'incomplete suffix')


def main(action):
    import msvcrt
    os.chdir(ROOT)
    if action=='status':
        for r,_ in b.history(F,list(b.PLANS),False)+b.history(TAIL,KEYS,False):
            print(r['key'],r['state'])
        print('MR3-N2 separate reassessment',load(A/'reassessment.json')['state'])
        return
    with (b.DATA/'batch.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if action=='summary':
            frozen()
            b.history(F,list(b.PLANS))
            need(TAIL.exists(),'no continuation yet')
            combined()
            return
        b.gate()
        h=qualify()
        b.preflight()
        if action=='verify':
            return
        need(action in ('execute','resume'),'invalid command')
        suffix(action,h)


if __name__=='__main__':
    main(sys.argv[1])
